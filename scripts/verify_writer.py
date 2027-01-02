"""Disposable Docker fixture only. Two PostgreSQL databases and one application router."""
from pathlib import Path
import os
import secrets
import subprocess
import sys
import time

import psycopg2
from sqlalchemy import create_engine, text, event
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root / "backend"))
from app.services.failback import Failback
from app.services.writer import Writer, bootstrap


def drill(url, outage=False):
    pw=secrets.token_hex(24)
    def connection(database,user="postgres"):
        return make_url(url).set(database=database,username=user,
            password=make_url(url).password if user=="postgres" else pw).render_as_string(hide_password=False)
    def file(name):
        return (root/"deploy"/name).read_text()
    with psycopg2.connect(url) as db:
        with db.cursor() as c:
            for user in ["aiops_app","aiops_mirror","aiops_routed","aiops_rejoin","aiops_witness"]:
                c.execute("CREATE ROLE "+user+" LOGIN PASSWORD %s",(pw,))
            c.execute("GRANT aiops_app TO aiops_routed")
    for name in ["preferred","reserve"]:
        db=psycopg2.connect(url)
        db.autocommit=True
        db.cursor().execute("CREATE DATABASE "+name)
        db.close()
        subprocess.run([sys.executable,"-m","alembic","upgrade","head"],cwd=root/"backend",
                       env={**os.environ,"DATABASE_URL":connection(name)},check=True)
        with psycopg2.connect(connection(name)) as db:
            c=db.cursor()
            c.execute(file("runtime-grants.sql"))
            c.execute(file("writer-guard.sql" if name=="preferred" else "writer-standby.sql"))
            if name=="preferred":
                c.execute("UPDATE writer_guard.position SET enabled=true")
            db.commit()
    def engine(name, user="aiops_app"):
        return create_engine(connection(name,user),hide_parameters=True,pool_pre_ping=True,connect_args={"options":"-c lock_timeout=4000"})
    first,second,mirror=engine("preferred","aiops_routed"),engine("reserve"),engine("reserve","aiops_mirror")
    bootstrap(first,mirror)
    insert=text("INSERT INTO workspace_audit(actor,action,outcome) VALUES('demo',:label,'ok')")
    def add(db,label):
        db.execute(insert,{"label":label})
    for bind in (first,second,engine("preferred")):
        try:
            with bind.begin() as db: add(db,'forbidden')
        except SQLAlchemyError: pass
        else: raise AssertionError('unguarded write succeeded')
    router=Writer(first,second,mirror)
    factory=router.factory()
    with factory() as db, db.begin():
        add(db,'before')
    def audit(engine):
        with engine.connect() as c:
            return c.execute(text('SELECT action FROM workspace_audit ORDER BY id')).scalars().all()
    assert audit(first)==audit(second)==['before']
    print("Synchronous write and unguarded writer denials passed")
    with factory() as db:
        add(db,'aborted')
        db.rollback()
    assert audit(first)==audit(second)==['before']
    if not outage:
        if "--failback" in sys.argv:
            return failback_drill(url, engine, audit, add)
    if outage:
        # Keep an existing connection open while denying new primary connections.
        with factory() as stale:
            add(stale,'stale')
            with psycopg2.connect(url) as control:
                control.cursor().execute("ALTER DATABASE preferred ALLOW_CONNECTIONS false")
            first.dispose()
            with factory() as db,db.begin():
                add(db,'after')
            assert router.active=='secondary'
            try: stale.commit()
            except SQLAlchemyError: pass
            else: raise AssertionError("Stale transaction committed")
            with psycopg2.connect(url) as control:
                control.cursor().execute("ALTER DATABASE preferred ALLOW_CONNECTIONS true")
        assert audit(first)==['before'] and audit(second)==['before','after']
        with factory() as db,db.begin(): add(db,'reconnected')
        assert audit(second)==['before','after','reconnected']
        print("Automatic failover on primary disconnect and persisted secondary writes passed")
        return
    with factory() as stale:
        add(stale,'stale')
        def fail_commit(conn):
            raise SQLAlchemyError('Simulated loss after the durable commit decision')
        event.listen(first,'commit',fail_commit)
        try:
            with factory() as pending:
                add(pending,'durable')
                pending.commit()
        except SQLAlchemyError as e:
            assert 'Simulated loss' in str(e)
        else: raise AssertionError('missing commit fault')
        finally: event.remove(first,'commit',fail_commit)
        first.dispose()
        with factory() as db, db.begin():
            add(db,'after')
        assert router.active=='secondary'
        try: stale.commit()
        except SQLAlchemyError: pass
        else: raise AssertionError('stale writer accepted')
    assert audit(second)==['before','durable','after']
    assert audit(first)==['before']
    print("Ambiguous commit, stale transaction fencing and post-handover write passed")
    # Restart the application with a working preferred host. The decision must persist.
    fresh=Writer(engine('preferred','aiops_routed'),second,mirror)
    with fresh.factory()() as db,db.begin(): add(db,'restart')
    assert fresh.active=='secondary' and audit(second)[-1]=='restart'
    print("Durable promotion survived application restart")


def failback_drill(url,engine,audit,add):
    with psycopg2.connect(url) as db:
        db.cursor().execute((root/'deploy/writer-witness.sql').read_text())
    for dbname,site in [('preferred','primary'),('reserve','secondary')]:
        with psycopg2.connect(make_url(url).set(database=dbname).render_as_string(hide_password=False)) as db:
            db.cursor().execute((root/f'deploy/writer-upgrade-{site}.sql').read_text())
    p,s,m,r,w=(engine(*a) for a in [('preferred','aiops_routed'),('reserve','aiops_app'),
        ('reserve','aiops_mirror'),('preferred','aiops_rejoin'),('postgres','aiops_witness')])
    router=Failback(p,s,m,r,w)
    factory=router.factory()
    # Epoch zero intentionally supports the original mirror until initial reconciliation.
    router.reconcile()
    for bind,table in ((p,"position"),(s,"authority")):
        with bind.connect() as conn:
            assert conn.scalar(text(f"SELECT epoch FROM writer_guard.{table} WHERE singleton")) > 0
    # A repair login cannot conduct a routine write without explicit repair context.
    for bind in (m, r):
        try:
            with bind.begin() as conn:
                add(conn, "repair-as-app")
        except SQLAlchemyError as exc:
            if getattr(exc.orig, "pgcode", None) != "25006":
                raise
        else:
            raise AssertionError("Repair role accepted an ordinary business write")
    print("Both repair logins refused ordinary writes outside the repair context")
    control=make_url(url).set(database='template1').render_as_string(hide_password=False)
    def online(name,enabled):
        with psycopg2.connect(control) as db:
            db.cursor().execute(f"ALTER DATABASE {name} ALLOW_CONNECTIONS {enabled}")
        for bind in (p,s,m,r,w):
            if bind.url.database==name: bind.dispose()
    expected=['before']
    def write(label,site):
        with factory() as db,db.begin():
            add(db,label)
        assert router.active==site
        expected.append(label)
        assert audit(router.engines[site])==expected
    write('synchronized','primary')
    with factory() as starting:
        assert starting.get_bind() is p
        write('concurrent-checkout','primary')
        add(starting,'confirmed-before-sql')
        starting.commit()
        expected.append('confirmed-before-sql')
        assert audit(p)==audit(s)==expected
    print('Concurrent commit before first SQL verified with a fresh decision')
    with factory() as stale:
        add(stale,'stale')
        online('preferred',False)
        write('promoted','secondary')
        try: stale.commit()
        except SQLAlchemyError: pass
        else: raise AssertionError('unfenced primary')
    online('preferred',True)
    write('returned','primary')
    assert audit(p)==audit(s)==expected
    print('Primary outage, secondary write, stale writer rejection and automatic failback passed')
    online('reserve',False)
    write('without-sydney','primary')
    online('postgres',False)
    try: router.select()
    except SQLAlchemyError: pass
    else: raise AssertionError('one voter served traffic')
    online('postgres',True)
    online('preferred',False)
    online('reserve',True)
    try: router.select()
    except SQLAlchemyError: pass
    else: raise AssertionError('stale copy promoted')
    online('preferred',True)
    write('repaired','primary')
    online('postgres',False)
    write('without-witness','primary')
    online('postgres',True)
    assert audit(p)==audit(s)==expected
    print('Reserve and witness isolation, quorum loss and stale-only refusal passed')
    def fault(conn):
        raise SQLAlchemyError('Simulated loss')
    event.listen(p,'commit',fault)
    try:
        with factory() as db,db.begin(): add(db,'interrupted')
    except SQLAlchemyError as e: assert 'Simulated loss' in str(e)
    else: raise AssertionError('missing commit fault')
    finally: event.remove(p,'commit',fault)
    p.dispose()
    expected.append('interrupted')
    write('recovered','primary')
    assert audit(p)==audit(s)==expected
    print('Interrupted final commit restored from newer peer without replay')
    from app.services import casebook
    from uuid import uuid4
    from types import SimpleNamespace
    from app.api.v1 import investigation as api
    from unittest.mock import patch
    from datetime import datetime
    actor = "fixture_operator"
    key = uuid4()
    operation = uuid4()
    request = SimpleNamespace(state=SimpleNamespace(user={"username":actor, "role":"operator"}))
    with factory() as db, db.begin():
        db.execute(text("""INSERT INTO workspace_users(username,role,password_hash)
            VALUES(:u,'operator','disabled')"""),{"u":actor})
        db.add(api.Incident(id=key,timestamp_start=datetime(2026,1,1)))
        db.flush()
        casebook.store(db,key,{"graph":{"origin":"fixture","edges":[]}})
    def post():
        with factory() as db, patch.object(api,"get_settings",return_value=SimpleNamespace(MULTI_USER=True)):
            body = api.Event(kind="note", version=0, operation=operation, note="Observe saturation")
            return api.update_incident(key,body,request,db)
    event.listen(p,'commit',fault)
    try:
        post()
    except SQLAlchemyError as exc:
        assert 'Simulated loss' in str(exc)
    else:
        raise AssertionError("Missing incident commit fault")
    finally:
        event.remove(p,'commit',fault)
    p.dispose()
    online("preferred",False)
    assert post()["version"]==1 and router.active=="secondary"
    online("preferred",True)
    assert post()["version"]==1 and router.active=="primary"
    for bind in (p,s):
        with bind.connect() as conn:
            assert conn.scalar(text("SELECT count(*) FROM incident_activity WHERE incident_id=:id"),{"id":key})==1
            assert conn.scalar(text("SELECT count(*) FROM workspace_audit WHERE subject=:id"),{"id":str(key)})==1
            assert casebook.get(conn,key)["graph"]["origin"]=="fixture"
    print("Case receipt survived interrupted commit, retry on reserve and retry after failback")


def main(outage=False):
    pw=secrets.token_hex(32)
    instance=subprocess.check_output(["docker","run","--rm","-d","-p","127.0.0.1::5432",
          "-e","POSTGRES_PASSWORD","pgvector/pgvector:pg16"],text=True,
          env={**os.environ,"POSTGRES_PASSWORD":pw}).strip()
    try:
        port=int(subprocess.check_output(["docker","port",instance,"5432"],text=True).strip().split(':')[-1])
        for _ in range(35):
            if not subprocess.run(["docker","exec",instance,"pg_isready","-h","127.0.0.1","-U","postgres"],
                                  stdout=subprocess.DEVNULL).returncode:
                break
            time.sleep(1)
        drill(f"postgresql://postgres:{pw}@127.0.0.1:{port}/postgres",outage)
    finally:
        subprocess.run(["docker","stop",instance],stdout=subprocess.DEVNULL)


if __name__=="__main__":
    main()
    if "--failback" not in sys.argv:
        main(True)
