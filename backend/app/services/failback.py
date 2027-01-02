"""Small-workspace failback. Two data stores and an independent metadata witness.

Only an application transaction with a previously checked version can commit.
No SQL replay. A witness without its newest data copy cannot serve requests.
"""
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from uuid import uuid4

from sqlalchemy import event
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.services.firestore_witness import FirestoreWitness, PendingVote
from app.services.writer import capture, check_schema, replace_rows

P, S, W = "primary", "secondary", "witness"
TABLE = {P: "position", S: "authority", W: "witness"}
READ = {key: f"SELECT epoch,generation::text,{flag} FROM writer_guard.{TABLE[key]} WHERE singleton"
        for key, flag in ((P, "enabled"), (S, "promoted"), (W, "true"))}


@dataclass(frozen=True)
class Version:
    epoch: int
    generation: str | None
    flag: bool

    @property
    def stamp(self):
        return self.epoch, self.generation


def latest(states):
    if len(states) < 2 or (P in states and not states[P].flag):
        raise SQLAlchemyError("Insufficient writer evidence")
    high = max(v.epoch for v in states.values())
    newest = {k: v for k, v in states.items() if v.epoch == high}
    if high == 0:
        if P not in newest or S not in newest or newest[S].flag:
            raise SQLAlchemyError("Both synchronized writers required for upgrade")
        newest.pop(W, None)
    if len({v.generation for v in newest.values()}) != 1:
        raise SQLAlchemyError("Conflicting writer versions")
    for key in (P, S):
        if key in newest and newest[key].generation:
            return key
    raise SQLAlchemyError("Latest data copy unavailable")


def advance(conn, key, stamp, promoted=False, rows=None):
    if key == W and isinstance(conn, PendingVote):
        conn.stage(stamp)
        return
    sql = f"UPDATE writer_guard.{TABLE[key]} SET epoch=%(epoch)s,generation=%(generation)s"
    params = dict(epoch=stamp[0])
    if key == S:
        sql += ",promoted=%(active)s,updated_at=now()"
        params["active"] = promoted
    sql += " WHERE singleton RETURNING generation"
    if rows is None:
        conn.exec_driver_sql(sql, dict(params, generation=stamp[1])).one()
    else:
        conn.exec_driver_sql("SET LOCAL aiops.repair='yes'")
        replace_rows(conn, rows, stamp[1], sql, **params)


class Failback:
    def __init__(self, primary, backup, mirror, rejoin, witness):
        self.engines = {P: primary, S: backup}
        self.control = {P: rejoin, S: mirror, W: witness}
        self.active = "checking"
        for engine in self.engines.values():
            event.listen(engine, "commit", self.commit)

    @contextmanager
    def locked(self, key=None, source=None):
        # Always acquire P, S, W in that order. The caller's data transaction
        # stays locked until its real COMMIT. A lock timeout is not an outage.
        with ExitStack() as stack:
            peers, states = {}, {}
            for site, engine in self.control.items():
                if site == W and isinstance(engine, FirestoreWitness):
                    states[W], revision = engine.read()
                    peers[W] = PendingVote(engine, states[W].stamp, revision)
                    continue
                if site == key:
                    conn = source
                else:
                    try:
                        conn = stack.enter_context(engine.connect())
                    except OperationalError as exc:
                        if getattr(exc.orig, "pgcode", None):
                            raise
                        continue
                states[site] = Version(*conn.exec_driver_sql(READ[site] + " FOR UPDATE").one())
                peers[site] = conn
            yield peers, states
            # Unlike the PostgreSQL transaction, the document read cannot
            # hold a lock. Win the conditional write before committing data.
            # A crash after that point can leave the witness ahead. Fail
            # closed in latest() and require manual recovery in that case.
            if isinstance(peers.get(W), PendingVote):
                peers.pop(W).commit()
            # For PostgreSQL, data goes before metadata. An interrupted last COMMIT is
            # ambiguous. Reconcile on the next transaction, never replay.
            for site in (S, P, W):
                if site in peers and site != key:
                    peers[site].commit()

    def reconcile(self):
        with self.locked() as (peers, states):
            best = latest(states)
            active = P if P in peers else S
            current = states[best]
            switching = (current.epoch == 0 or
                         (S in peers and states[S].flag != (active == S)))
            repair = [site for site in (P,S) if site in peers and states[site].stamp != current.stamp]
            if switching or repair:
                for site in peers.keys() - {W}:
                    check_schema(peers[site])
                stamp = (current.epoch + 1, str(uuid4()))
                rows = capture(peers[best]) if repair else None
                for site in (P,S):
                    if site in peers:
                        advance(peers[site], site, stamp, active == S, rows if site in repair else None)
            else:
                stamp = current.stamp
            if W in peers and states[W].stamp != stamp:
                advance(peers[W], W, stamp)
        self.active = active
        return active, stamp

    def select(self):
        # The conditional document update precedes both data commits. Even
        # two agreeing copies might lag an interrupted update.
        if isinstance(self.control[W], FirestoreWitness):
            return self.reconcile()
        # Two matching data copies are sufficient on the normal PostgreSQL read path.
        try:
            with self.control[P].connect() as first, self.control[S].connect() as second:
                a = Version(*first.exec_driver_sql(READ[P]).one())
                b = Version(*second.exec_driver_sql(READ[S]).one())
                if a.flag and not b.flag and a.epoch > 0 and a.stamp == b.stamp:
                    self.active = P
                    return P, a.stamp
        except OperationalError as exc:
            if getattr(exc.orig, "pgcode", None) and not exc.connection_invalidated:
                raise
        return self.reconcile()

    def commit(self, source):
        try:
            self._commit(source)
        except Exception:
            # An exception from a SQLAlchemy commit listener can otherwise
            # return an open DBAPI transaction to the pool, retaining locks.
            source.invalidate()
            raise

    def _commit(self, source):
        if source.exec_driver_sql("SELECT current_setting('aiops.dirty',true)").scalar() != "yes":
            return
        key = P if source.engine is self.engines[P] else S
        with self.locked(key, source) as (peers, states):
            best = latest(states)
            if (states[key].stamp != source.info.get("writer_stamp")
                    or states[key].stamp != states[best].stamp
                    or (key == S and (P in peers or not states[S].flag))
                    or (key == P and S in peers and states[S].flag)):
                raise SQLAlchemyError("Stale writer transaction")
            check_schema(source)
            stamp = states[key].epoch + 1, str(uuid4())
            rows = capture(source)
            advance(source, key, stamp, key == S)
            if key == P and S in peers:
                check_schema(peers[S])
                advance(peers[S], S, stamp, rows=rows)
            if W in peers:
                advance(peers[W], W, stamp)

    def factory(self):
        writer = self

        class RoutedSession(Session):
            def get_bind(self, *args, **kw):
                tx = self.get_transaction() or self.begin()
                if not hasattr(tx, "_decision"):
                    tx._decision = writer.select()
                return writer.engines[tx._decision[0]]

        @event.listens_for(RoutedSession, "after_begin")
        def guard(session, tx, connection):
            if tx.nested:
                return
            site, stamp = session.get_transaction()._decision
            local = Version(*connection.exec_driver_sql(
                "SET LOCAL aiops.routed='yes';" + READ[site]).one())
            if not local.flag:
                raise SQLAlchemyError("Inactive writer")
            if local.stamp != stamp:
                # Another transaction can finish between get_bind and checkout.
                # No user SQL has run. Confirm the new version on the same site
                # once. Never rebind a transaction or retry a submitted write.
                confirmed = writer.select()
                if confirmed != (site, local.stamp):
                    raise SQLAlchemyError("Writer changed during transaction start")
                session.get_transaction()._decision = confirmed
            connection.info["writer_stamp"] = local.stamp

        factory = sessionmaker(class_=RoutedSession, autoflush=False)
        factory.writer = writer
        return factory
