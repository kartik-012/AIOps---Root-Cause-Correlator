"""One-way application writer handover for a small PostgreSQL workspace.

The secondary's authority row is the commit decision. It must be reachable.
No statement is retried and the old writer is never automatically rejoined.
"""
import logging
import re
from uuid import uuid4

from sqlalchemy import event, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

log = logging.getLogger(__name__)
TABLES = ("services", "service_dependencies", "incidents", "anomalies", "metrics_raw",
          "deployment_events", "incident_activity", "incident_affected_services",
          "runbook_suggestions", "suppressions", "blast_radius_predictions",
          "workspace_users", "workspace_identities", "workspace_sessions", "workspace_recovery",
          "workspace_flows", "workspace_limits", "workspace_events", "workspace_actions",
          "workspace_audit", "kafka_records")
SEQUENCES = ("workspace_events", "workspace_audit", "kafka_records", "metrics_raw")
HEAD = "cc712e0e621f"
MAX_BYTES = 32 * 1024 * 1024
STATE = "SELECT generation::text,promoted FROM writer_guard.authority WHERE singleton"
POSITION = "SELECT generation::text,enabled FROM writer_guard.position WHERE singleton"
SCHEMA = """SELECT version_num, NOT pg_is_in_recovery(),
    to_regclass('public.idx_incidents_signature_hnsw') IS NOT NULL,
    (SELECT array_agg(tablename::text ORDER BY tablename) FROM pg_tables
     WHERE schemaname='public' AND tablename <> 'alembic_version') FROM public.alembic_version"""


def validate(settings):
    if not (settings.protected and settings.MULTI_USER and not settings.RECOVERY_ONLY
            and not settings.DATABASE_STANDBY_HOST and not settings.SEED_TRAINING_DATA):
        raise ValueError("Writer handover requires a protected primary")
    urls = [make_url(x) for x in (settings.DATABASE_URL, settings.WRITER_URL, settings.MIRROR_URL)]
    roles = ["aiops_routed", "aiops_app", "aiops_mirror"]
    document = settings.WITNESS_URL.startswith("firestore://")
    if settings.REJOIN_URL and settings.WITNESS_URL:
        urls.append(make_url(settings.REJOIN_URL))
        roles.append("aiops_rejoin")
        if document:
            from app.services.firestore_witness import document_path
            document_path(settings.WITNESS_URL)
        else:
            urls.append(make_url(settings.WITNESS_URL))
            roles.append("aiops_witness")
    for url, role in zip(urls, roles):
        if (url.drivername != "postgresql" or url.username != role or not url.password
                or not re.fullmatch("[a-zA-Z0-9.-]+", url.host or "")
                or url.query.get("sslmode") != "verify-full"
                or url.query.get("channel_binding") != "require"
                or set(url.query) - {"sslmode", "channel_binding", "sslrootcert"}):
            raise ValueError("Verified direct PostgreSQL writer connections required")
    a,b,c = urls[:3]
    if settings.REJOIN_URL or settings.WITNESS_URL:
        if not (settings.REJOIN_URL and settings.WITNESS_URL):
            raise ValueError("Both repair and witness connections are required")
        restore, witness = map(make_url, (settings.REJOIN_URL, settings.WITNESS_URL))
        hosts = {u.host.lower().rstrip(".") for u in (a,b,witness) if u.host}
        if (len(hosts) != 3 or (restore.host,restore.port,restore.database) != (a.host,a.port,a.database)
                or len({u.password for u in urls}) != len(urls)):
            raise ValueError("Use independent witness and recovery logins")
    if (a.host.lower().rstrip(".") == b.host.lower().rstrip(".")
            or (b.host,b.port,b.database) != (c.host,c.port,c.database)
            or len({a.password,b.password,c.password}) != 3):
        raise ValueError("Use distinct credentials and isolated writer hosts")


def check_schema(conn):
    if tuple(conn.exec_driver_sql(SCHEMA).one()) != (HEAD, True, True, sorted(TABLES)):
        raise SQLAlchemyError("Unexpected writer schema")


def capture(conn):
    # One statement sees all changes of the current transaction, including uncommitted rows.
    expressions = [f"(SELECT coalesce(json_agg(x)::text,'[]') FROM public.{name} x)" for name in TABLES]
    rows = conn.exec_driver_sql("SELECT " + ",".join(expressions)).one()
    if sum(len(row.encode()) for row in rows) > MAX_BYTES:
        raise SQLAlchemyError("Workspace exceeds synchronous mirror capacity")
    return rows


def install(conn, rows, generation):
    replace_rows(conn, rows, generation, "UPDATE writer_guard.authority SET generation=%(generation)s,"
                 "updated_at=now() WHERE singleton AND NOT promoted RETURNING generation")


def replace_rows(conn, rows, generation, decision, **values):
    # Each replacement and its version are committed together.
    statements = [f"DELETE FROM public.{name}" for name in reversed(TABLES)]
    params = {}
    for name, data in zip(TABLES, rows, strict=True):
        statements.append(f"INSERT INTO public.{name} OVERRIDING SYSTEM VALUE "
                          f"SELECT * FROM json_populate_recordset(NULL::public.{name},%({name})s)")
        params[name] = data
    for name in SEQUENCES:
        statements.append(f"SELECT setval('public.{name}_id_seq',greatest(1,"
                          f"(SELECT last_value FROM public.{name}_id_seq),"
                          f"(SELECT max(id) FROM public.{name})),true)")
    statements.append(decision)
    params.update(values)
    params["generation"] = generation
    conn.exec_driver_sql(";".join(statements), params).one()


def bootstrap(primary, mirror):
    """Run once after the preferred writer has been fenced. Never overwrite an initialized peer."""
    with primary.begin() as source, mirror.begin() as dest:
        check_schema(source)
        check_schema(dest)
        old, enabled = source.exec_driver_sql(POSITION + " FOR UPDATE").one()
        if not enabled or tuple(dest.exec_driver_sql(STATE + " FOR UPDATE").one()) != (None, False):
            raise SQLAlchemyError("Bootstrap requires fenced source and an empty authority")
        install(dest, capture(source), old)


class Writer:
    def __init__(self, primary, backup, mirror):
        self.primary, self.backup, self.mirror = primary, backup, mirror
        self.active = "checking"
        event.listen(primary, "commit", self.commit)

    def commit(self, source):
        if source.exec_driver_sql("SELECT current_setting('aiops.dirty',true)").scalar() != "yes":
            return
        # Serialize snapshots, then compare the generation under the authority lock.
        old, enabled = source.exec_driver_sql(POSITION + " FOR UPDATE").one()
        if not enabled:
            raise SQLAlchemyError("Source guard disabled")
        new = str(uuid4())
        source.execute(text("UPDATE writer_guard.position SET generation=:g WHERE singleton"), {"g":new})
        check_schema(source)
        rows = capture(source)
        with self.mirror.begin() as dest:
            if tuple(dest.exec_driver_sql(STATE + " FOR UPDATE").one()) != (old, False):
                raise SQLAlchemyError("Former writer fenced")
            check_schema(dest)
            install(dest, rows, new)
        # From here the commit is durable in Sydney. A failed local COMMIT leaves
        # a generation mismatch, so new transactions use the secondary exclusively.

    def route(self):
        with self.mirror.connect() as dest:
            generation, promoted = dest.exec_driver_sql(STATE).one()
        if not generation:
            raise SQLAlchemyError("Uninitialized writer")
        if promoted:
            self.active = "secondary"
            return self.backup
        for attempt in range(2):
            try:
                with self.primary.connect() as source:
                    position, enabled = source.exec_driver_sql(POSITION + " FOR SHARE").one()
                if not enabled:
                    raise SQLAlchemyError("Writer guard missing")
                if position == generation:
                    self.active = "primary"
                    return self.primary
                # A concurrent successful commit may have advanced the authority.
                with self.mirror.connect() as dest:
                    current, promoted = dest.exec_driver_sql(STATE).one()
                if promoted:
                    self.active = "secondary"
                    return self.backup
                if current != generation:
                    generation = current
                    if position == generation:
                        self.active = "primary"
                        return self.primary
                    continue
                break
            except OperationalError as exc:
                # Do not promote because of contention, query failures, or a pool backlog.
                if getattr(exc.orig, "pgcode", None) and not exc.connection_invalidated:
                    raise
                if attempt == 0:
                    continue
                break
        else:
            raise SQLAlchemyError("Writer changed during probe")
        with self.mirror.begin() as dest:
            check_schema(dest)
            current, active = dest.exec_driver_sql(STATE + " FOR UPDATE").one()
            if not active:
                if current != generation:
                    raise SQLAlchemyError("Writer advanced during handover")
                dest.exec_driver_sql("UPDATE writer_guard.authority SET promoted=true,updated_at=now() WHERE singleton")
                log.warning("Writer handover to secondary. Automatic failback disabled.")
        self.active = "secondary"
        return self.backup

    def factory(self):
        writer = self

        class RoutedSession(Session):
            def get_bind(self, *args, **kw):
                transaction = self.get_transaction() or self.begin()
                if not hasattr(transaction, "_workspace_bind"):
                    transaction._workspace_bind = writer.route()
                return transaction._workspace_bind

        @event.listens_for(RoutedSession, "after_begin")
        def guard(session, transaction, connection):
            if connection.engine is writer.primary:
                connection.exec_driver_sql("SET LOCAL aiops.guarded='yes'")
                # Sample again if a concurrent writer moved between the two reads.
                # No write can commit without another authority check under lock.
                with writer.mirror.connect() as dest:
                    for _ in range(3):
                        local = connection.exec_driver_sql(POSITION).one()
                        authority = dest.exec_driver_sql(STATE).one()
                        if authority.promoted or not local.enabled:
                            raise SQLAlchemyError("Preferred writer is fenced")
                        if local[0] == authority[0]:
                            return
                    raise SQLAlchemyError("Writer changed while opening transaction")

        factory = sessionmaker(class_=RoutedSession, autoflush=False)
        factory.writer = writer
        return factory
