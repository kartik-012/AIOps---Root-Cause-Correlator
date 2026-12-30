"""Exercise the built release in an isolated Docker network using disposable TLS PostgreSQL."""

from pathlib import Path
from contextlib import contextmanager
import os
import secrets
import subprocess
import tempfile
import time

IMAGE = "aiops-interview:release"
PG = "pgvector/pgvector:pg16@sha256:ccc6e83d6e35e931dc7c5def2022729d5a6c370318d099181995567ff1fb4d6b"

CHECKS = """
import os
from fastapi.testclient import TestClient
from release import app
from app.runtime import database_status
from app.config import get_settings
from app.dependencies import get_session_factory
from sqlalchemy import text

assert get_settings().protected and database_status()['ready']
with get_session_factory()() as db:
    assert db.scalar(text("SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()"))
    assert not db.scalar(text("SELECT rolsuper FROM pg_roles WHERE rolname=current_user"))
    from app.identity import bootstrap
    import secrets
    pwd = secrets.token_urlsafe(24)
    bootstrap(db,'owner',pwd)
base='https://release.example.org'
origin={'Origin':base}
auth='/api/v1/auth/'
with TestClient(app,base_url=base) as c:
    assert c.get('/ready').json() == {'ready':True}
    assert c.get('/api/v1/operations/database').status_code == 401
    for path in ['/api/v1/incidents', '/graphql', '/metrics']:
        assert c.get(path).status_code == 401, path
    assert c.get('/metrics',headers={'Authorization':'Bearer '+os.environ['API_AUTH_TOKEN']}).status_code==401
    login={'username':'owner','password':pwd}
    assert c.post(auth+'login',json=login).status_code==403
    c.headers.update(origin)
    assert c.post(auth+'login',json={**login,'password':'wrong'}).status_code==401
    result=c.post(auth+'login',json=login)
    assert result.status_code==200
    assert all(flag in result.headers['set-cookie'].lower() for flag in ['httponly','secure','samesite=strict'])
    assert c.get('/api/v1/operations/database').json()['writable']
    assert c.get('/api/v1/incidents',headers={'Origin':'https://other.test'}).status_code==403
    assert c.patch(auth+'users/owner',json={'role':'viewer','active':True}).status_code==409
    with get_session_factory()() as db:
        db.execute(text('''INSERT INTO workspace_users(username,role,password_hash,local_until)
            SELECT 'temporary','viewer',password_hash,now()+interval '7 days'
            FROM workspace_users WHERE username='owner' ''' ))
        db.commit()
    assert c.patch(auth+'users/temporary',json={'role':'admin','active':True}).status_code==409
    with TestClient(app,base_url=base,headers=origin) as other:
        assert other.post(auth+'login',json={'username':'temporary','password':pwd}).status_code==401
    print('Verified interview viewer cannot be promoted or sign into protected release')
    assert c.get('/api/v1/incidents').json() == []
    from datetime import datetime, timezone
    from app.models.db_models import Incident
    from concurrent.futures import ThreadPoolExecutor
    with get_session_factory()() as db:
        assert not db.scalar(text("SELECT has_table_privilege('incident_activity','UPDATE')"))
        assert not db.scalar(text("SELECT has_table_privilege('incident_activity','DELETE')"))
        incident = Incident(timestamp_start=datetime.now(timezone.utc).replace(tzinfo=None),root_cause_type='cpu_spike')
        db.add(incident)
        db.commit()
        route='/api/v1/investigations/'+str(incident.id)
    activity=route+'/activity'
    for role in ['viewer','operator']:
        creds={'username':role,'password':secrets.token_urlsafe(24)}
        assert c.post(auth+'users',json={**creds,'role':role}).status_code==201
        with TestClient(app,base_url=base,headers=origin) as other:
            assert other.post(auth+'login',json=creds).status_code==200
            assert other.get('/api/v1/incidents').status_code==200
            assert other.get(route).json()['team']['version']==0
            claim={'version':0,'kind':'claim'}
            if role=='viewer':
                assert other.post(activity,json=claim).status_code==403
                assert not other.get(route).json()['team']['members']
            else:
                with ThreadPoolExecutor(max_workers=2) as pool:
                    replies=list(pool.map(lambda _:other.post(activity,json=claim).status_code,range(2)))
                assert sorted(replies)==[201,409], replies
                assert other.post(activity,json={'version':1,'kind':'assign','owner':'viewer','note':'handoff'}).status_code==422
                assert other.post(activity,json={'version':1,'kind':'assign','owner':'owner','note':'handoff'}).status_code==201
                monitor={'version':2,'kind':'monitor','note':'test'}
                assert other.post(activity,json=monitor).status_code==403
                assert c.post(activity,json=monitor).status_code==201
                assert c.post(activity,json={'version':3,'kind':'resolve','note':'recovered'}).status_code==201
                assert c.get(route).json()['incident']['timestamp_end']
                assert c.post(activity,json={'version':4,'kind':'reopen','note':'new signal'}).status_code==201
                record=c.get(route).json()
                assert record['incident']['timestamp_end'] is None and record['team']['version']==5
                assert len(record['team']['events'])==5
                print('Verified concurrent handoff, ownership, activity permissions, resolve and reopen')
            assert other.get(auth+'users').status_code==403
            assert other.get('/api/v1/operations/database').status_code==403
            assert other.get(auth+'audit').status_code==403
            assert other.post('/api/v1/runbook/x/approve').status_code==403
            assert other.post('/api/v1/correlation/run').status_code==(200 if role=='operator' else 403)
            with other.websocket_connect('wss://release.example.org/api/v1/ws/incidents',headers={**origin, 'cookie':'__Host-aiops='+other.cookies.get('__Host-aiops')}) as socket:
                socket.send_text('ping')
                assert socket.receive_json()['type']=='ack'
            if role=='viewer':
                gql='mutation { a:proposeRemediation(incidentId:"id",rootCauseType:"pool",targetService:"x"){ planId } }'
                reply=other.post('/graphql',json={'query':gql}).json()
                assert 'Insufficient access' in str(reply),reply
            assert c.patch(auth+'users/'+role,json={'role':role,'active':False}).status_code==200
            assert other.get('/api/v1/incidents').status_code==401
            assert other.post(auth+'login',json=creds).status_code==401
    assert any(row['outcome']=='denied' for row in c.get(auth+'audit').json())
    assert pwd not in c.get(auth+'audit').text
    demo=c.get('/demo')
    assert demo.status_code==200 and "script-src 'self'" in demo.headers["content-security-policy"]
    assert c.get('/docs').status_code==200
    assert c.post(auth+'login',json={'username':'a','password':'invalid-private-value'}).status_code==422
    invalid=c.post(auth+'users',json={'username':'bad','role':'root','password':'private-test-value'})
    assert invalid.status_code==422 and 'private-test-value' not in invalid.text
    assert c.get(auth+'session').json()['user']['drills'] is False
    assert 'password_hash' not in c.get(auth+'users').text
    assert c.get('/metrics').status_code==200
    assert c.get('/api/v1/services').json() == []
    assert c.post('/api/v1/chaos/inject',json={'scenario':'db_pool_exhaustion'}).status_code == 403
    assert c.post('/api/v1/integrations/llm/post-mortem',json={'incident_id':'invalid'}).status_code == 404
    assert c.post('/api/v1/copilot/ask',json={'incident':'INC-4821','question':'Why?'}).status_code == 503
    dossier = c.post('/api/v1/runbook/training/governance/request-dossier').json()
    session = '/api/v1/runbook/governance/' + dossier['session_id']
    assert 'magic_link_token' not in c.get(session).json()
    link = c.post(session + '/send-to-phone', params={'frontend_origin': 'https://other.test'}).json()
    assert link['status'] == 'link_ready'
    assert link['magic_link_url'].startswith('https://release.example.org/demo/?mode=mobile-admin')
    assert c.get('/demo/').status_code == 200
    assert c.post('/graphql',json={'query':'{ __typename }'}).status_code == 200
    import base64, time
    from app.identity import login_limit
    from cryptography.hazmat.primitives.twofactor.totp import TOTP
    from cryptography.hazmat.primitives import hashes
    login_limit._buckets.clear()
    with TestClient(app,base_url=base,headers=origin) as other:
        assert other.post(auth+'login',json=login).status_code==200
        setup=c.post(auth+'mfa/setup',json={'current':pwd}).raise_for_status().json()
        generator=TOTP(base64.b32decode(setup['secret']),6,hashes.SHA1(),30)
        now=int(time.time())
        code=generator.generate(now-30).decode()
        factor={'setup':setup['setup'],'code':code}
        assert other.post(auth+'mfa/confirm',json=factor).status_code==403
        codes=c.post(auth+'mfa/confirm',json=factor).raise_for_status().json()['codes']
        assert len(set(codes))==8
        assert other.get('/metrics').status_code==401
        assert other.post(auth+'login',json=login).json()=={'challenge':'authenticator'}
        assert other.get('/metrics').status_code==401
        def sign(code):
            return other.post(auth+'login',json={**login,'code':code})
        current=generator.generate(now).decode()
        assert sign(code).status_code==401
        assert sign(current).json()['auth_method']=='totp'
        assert other.post(auth+'logout').status_code==200
        assert sign(current).status_code==401
        assert sign(codes[0]).json()['auth_method']=='recovery'
        assert other.post(auth+'logout').status_code==200
        assert sign(codes[0]).status_code==401
        assert setup['secret'] not in c.get(auth+'audit').text and codes[0] not in c.get(auth+'audit').text
        assert c.post(auth+'mfa/disable',json={'current':pwd,'code':codes[1]}).status_code==200
        assert other.post(auth+'login',json=login).status_code==200
        assert other.post(auth+'revoke').status_code==200
        assert c.get('/metrics').status_code==401
        login_limit._buckets.clear()
        assert c.post(auth+'login',json=login).status_code==200
        print("Verified TOTP, setup binding, replay denial, single-use recovery and session revocation")
    assert c.post(auth+'password',json={'current':pwd,'password':secrets.token_urlsafe(24)}).status_code==200
    assert c.get('/api/v1/incidents').status_code==401
print('Verified RBAC, revocation, GraphQL mutation guards, TLS, role, migrations, anonymous denial, UI, GraphQL, empty database, chaos lock and model-off behavior.')
"""


def docker(*args, env=None, input=None):
    return subprocess.run(
        ["docker", *args],
        env={**os.environ, **(env or {})},
        input=input,
        text=True,
        check=True,
        stdout=subprocess.PIPE,
    ).stdout


@contextmanager
def isolated_database(*, empty=False):
    net = "aiops-check-" + secrets.token_hex(6)
    db = net + "-pg"
    admin, runtime = secrets.token_hex(20), secrets.token_hex(20)
    docker("network", "create", "--internal", net)
    try:
        with tempfile.TemporaryDirectory() as folder:
            cert = Path(folder).resolve() / "ca.crt"
            docker(
                "run",
                "-d",
                "--rm",
                "--network",
                net,
                "--network-alias",
                "db",
                "--name",
                db,
                "-e",
                "POSTGRES_PASSWORD",
                PG,
                "sh",
                "-ec",
                "openssl req -new -x509 -nodes -newkey rsa:2048 -days 1 -subj /CN=db "
                "-addext subjectAltName=DNS:db,DNS:standby -keyout /tmp/server.key -out /tmp/root.crt 2>/dev/null && "
                "chown postgres /tmp/server.key && chmod 600 /tmp/server.key && "
                "exec docker-entrypoint.sh postgres -c ssl=on -c ssl_cert_file=/tmp/root.crt "
                "-c ssl_key_file=/tmp/server.key",
                env={"POSTGRES_PASSWORD": admin},
            )
            for _ in range(60):
                if "accepting connections" in docker(
                    "exec", db, "sh", "-c", "pg_isready -h 127.0.0.1 -U postgres || true"
                ):
                    break
                time.sleep(1)
            else:
                raise RuntimeError("Temporary PostgreSQL failed to become ready")
            docker("cp", db + ":/tmp/root.crt", str(cert))
            cert.chmod(0o644)
            common = [
                "run",
                "--rm",
                "-i",
                "--network",
                net,
                "-v",
                str(cert) + ":/ca.crt:ro",
                "-e",
                "DATABASE_URL",
            ]
            suffix = "@db/postgres?sslmode=verify-full&sslrootcert=/ca.crt"
            if empty:
                docker("exec","-i",db,"psql","-U","postgres","-v","ON_ERROR_STOP=1",
                       input=f"CREATE ROLE aiops_app LOGIN PASSWORD '{runtime}';")
                yield common, db, "postgresql://aiops_app:"+runtime+suffix, "postgresql://postgres:"+admin+suffix
                return
            docker(
                *common,
                IMAGE,
                "alembic",
                "upgrade",
                "head",
                env={"DATABASE_URL": "postgresql://postgres:" + admin + suffix},
            )
            docker(
                "exec",
                "-i",
                db,
                "psql",
                "-U",
                "postgres",
                "-v",
                "ON_ERROR_STOP=1",
                input=f"CREATE ROLE runtime LOGIN PASSWORD '{runtime}';\n"
                "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO runtime;\n"
                "REVOKE INSERT, UPDATE, DELETE ON alembic_version FROM runtime; GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO runtime; REVOKE UPDATE, DELETE ON workspace_audit, incident_activity FROM runtime; REVOKE INSERT, UPDATE, DELETE ON workspace_identities FROM runtime;\n",
            )
            yield common, db, "postgresql://runtime:" + runtime + suffix, "postgresql://postgres:" + admin + suffix
    finally:
        if db in docker("ps", "-a", "--format", "{{.Names}}").splitlines():
            docker("rm", "-f", "-v", db)
        docker("network", "rm", net)


def main():
    import base64

    with isolated_database() as (common, db, url, migrator):
        extra = Path(__file__).with_name("identity_checks.py").read_text(encoding="utf-8")
        print(
            docker(
                *common,
                "--read-only",
                "-e",
                "API_AUTH_TOKEN",
                "-e",
                "SECRET_KEY",
                "-e",
                "MFA_ENCRYPTION_KEY",
                "-e",
                "PUBLIC_ORIGIN=https://release.example.org",
                IMAGE,
                "python",
                "-",
                env={
                    "DATABASE_URL": url,
                    "API_AUTH_TOKEN": secrets.token_hex(32),
                    "SECRET_KEY": secrets.token_hex(32),
                    "MFA_ENCRYPTION_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
                },
                input=CHECKS,
            )
        )
        docker(
            "exec",
            "-i",
            db,
            "psql",
            "-U",
            "postgres",
            "-v",
            "ON_ERROR_STOP=1",
            input="CREATE ROLE aiops_app;\n"
            + (Path(__file__).resolve().parents[1] / "deploy" / "runtime-grants.sql").read_text(),
        )
        docker(
            *common,
            "-e",
            "OIDC_ISSUER=https://login.example.org",
            IMAGE,
            "python",
            "-m",
            "app.provision",
            "owner",
            "user-17",
            env={"DATABASE_URL": migrator},
        )
        print(
            docker(
                *common,
                "--read-only",
                "-e",
                "SECRET_KEY",
                "-e",
                "OIDC_CLIENT_SECRET",
                "-e",
                "PUBLIC_ORIGIN=https://release.example.org",
                "-e",
                "AUTH_MODE=sso",
                "-e",
                "OIDC_ISSUER=https://login.example.org",
                "-e",
                "OIDC_CLIENT_ID=workspace",
                IMAGE,
                "python",
                "-",
                env={
                    "DATABASE_URL": url,
                    "SECRET_KEY": secrets.token_hex(32),
                    "OIDC_CLIENT_SECRET": secrets.token_hex(32),
                },
                input=extra,
            )
        )


if __name__ == "__main__":
    main()
