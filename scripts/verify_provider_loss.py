"""Run the release against three isolated PostgreSQL servers. No external targets."""
import argparse
from contextlib import ExitStack
from pathlib import Path
import secrets
import subprocess
import tempfile
import time

from check_release import docker, IMAGE, PG

ROOT = Path(__file__).resolve().parents[1]
CERT = """set -e
if [ ! -s /tmp/root.crt ]; then
openssl req -new -x509 -nodes -newkey rsa:2048 -days 1 -subj /CN=$NODE \
-addext subjectAltName=DNS:$NODE -keyout /tmp/server.key -out /tmp/root.crt 2>/dev/null
chown postgres /tmp/server.key && chmod 600 /tmp/server.key
fi
exec docker-entrypoint.sh postgres -c ssl=on -c ssl_cert_file=/tmp/root.crt -c ssl_key_file=/tmp/server.key"""

SETUP = """
import os, subprocess, sys
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from app.identity import bootstrap
from app.services.writer import bootstrap as sync

def sql(name):
    return Path('/deploy',name+'.sql').read_text().replace('%','%%')

for host, profile, roles in [
    ('preferred','primary',['aiops_app','aiops_rejoin','aiops_routed']),
    ('reserve','secondary',['aiops_app','aiops_mirror']),
    ('voter','witness',['aiops_witness'])
]:
    url=os.environ[host.upper()]
    admin=create_engine(url,hide_parameters=True)
    if host=='reserve' and os.environ.get('SIMULATE_SUPABASE')=='1':
        with admin.connect().execution_options(isolation_level='AUTOCOMMIT') as conn:
            conn.exec_driver_sql(Path('/standby.sql').read_text().replace('%','%%'))
        with admin.begin() as conn:
            for role in roles:
                conn.exec_driver_sql('ALTER ROLE '+role+' LOGIN PASSWORD %s',(os.environ[host+role],))
        continue
    with admin.begin() as conn:
        for role in roles:
            conn.exec_driver_sql('CREATE ROLE '+role+' LOGIN PASSWORD %s',(os.environ[host+role],))
        if host=='voter':
            conn.exec_driver_sql(sql('writer-witness'))
            continue
        if host=='preferred':
            conn.exec_driver_sql('GRANT aiops_app TO aiops_routed')
    subprocess.run([sys.executable,'-m','alembic','upgrade','head'],check=True,
                   env={**os.environ,'DATABASE_URL':url})
    with admin.connect().execution_options(isolation_level='AUTOCOMMIT') as conn:
        conn.exec_driver_sql(sql('runtime-grants'))
    if host=='preferred':
        with Session(admin) as db:
            bootstrap(db,'admin',os.environ['TEST_PASSWORD'])
    with admin.begin() as conn:
        conn.exec_driver_sql(sql('writer-guard' if host=='preferred' else 'writer-standby'))
        if host=='preferred':
            conn.exec_driver_sql('UPDATE writer_guard.position SET enabled=true')
        conn.exec_driver_sql(sql('writer-upgrade-'+profile))
sync(create_engine(os.environ['DATABASE_URL'],hide_parameters=True),
     create_engine(os.environ['MIRROR_URL'],hide_parameters=True))
"""

# The synthetic client reaches only the local loopback socket inside its container.
CLIENT = """
import http.client, os, json, sys, time
from http.cookies import SimpleCookie
origin=os.environ['PUBLIC_ORIGIN']
action, writer, *expected=sys.argv[1:]
headers={'Origin':origin,'Content-Type':'application/json'}
def call(path, payload=None, status=200):
    c=http.client.HTTPConnection('127.0.0.1',8001,timeout=30)
    c.request('GET' if payload is None else 'POST',path,
              None if payload is None else json.dumps(payload),headers)
    r=c.getresponse()
    raw=r.read()
    c.close()
    assert r.status==status,(path,r.status,status)
    if path.endswith('/login'):
        cookie=next(iter(SimpleCookie(r.getheader('set-cookie')).values()))
        assert cookie['secure'] and cookie['httponly']
        headers['Cookie']=cookie.key+'='+cookie.value
    if r.status==200: return json.loads(raw)

if action=='blocked':
    call('/ready',status=503)
    sys.exit()
for attempt in range(50):
    try:
        assert call('/ready')=={'ready':True}
        break
    except (OSError,AssertionError):
        if attempt==49: raise
        time.sleep(1)
api='/api/v1/'
call(api+'services',status=401)
call(api+'auth/login',{'username':'admin','password':sys.stdin.read()})
status=call(api+'operations/database')
assert status['writable'] and status['writer']==writer,status.get('writer')
if action=='write':
    saved=call(api+'services',{'name':expected[-1],'revenue_weight':2.0})
    assert saved['name']==expected[-1]
assert sorted(r['name'] for r in call(api+'services'))==sorted(expected)
call(api+'auth/logout',{})
call(api+'services',status=401)
"""

def discard(*args):
    subprocess.run(['docker',*args],check=True,stdout=subprocess.DEVNULL)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--supabase', action='store_true',
                        help='Install the Supabase standby schema on the disposable reserve')
    options = parser.parse_args()
    with ExitStack() as stack:
        net='aiops-drill-'+secrets.token_hex(6)
        folder=Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        ca=folder/'ca.crt'
        docker('network','create','--internal',net)
        stack.callback(discard,'network','rm',net)
        def start(alias,image,env,args=(),options=()):
            name=net+'-'+alias
            flags=[part for key in env for part in ('-e',key)]
            docker('run','-d','--name',name,'--network',net,'--network-alias',alias,
                   *options,*flags,image,*args,env=env)
            stack.callback(discard,'rm','-f','-v',name)
            return name

        def ready(name):
            for _ in range(45):
                if 'accepting connections' in docker('exec',name,'sh','-c',
                        'pg_isready -h 127.0.0.1 -U postgres || true'):
                    return
                time.sleep(1)
            raise RuntimeError('Local database startup failed')

        private={'TEST_PASSWORD':secrets.token_hex(24)}
        config={'SECRET_KEY':secrets.token_hex(32),'HARDEN_LOGIN':'true',
                'REPLICA_MODE':'true','ALLOW_CHAOS':'false','KAFKA_ENABLED':'false'}
        dbs={}
        def address(host,role,password):
            return (f'postgresql://{role}:{password}@{host}/postgres'
                    '?sslmode=verify-full&sslrootcert=/ca.crt&channel_binding=require')
        for node in ('preferred','reserve','voter'):
            pw=secrets.token_hex(32)
            dbs[node]=start(node,PG,{'NODE':node,'POSTGRES_PASSWORD':pw},('sh','-ec',CERT))
            private[node.upper()]=address(node,'postgres',pw)
        for host,db in dbs.items():
            ready(db)
            crt=folder/(host+'.crt')
            docker('cp',db+':/tmp/root.crt',str(crt))
            with ca.open('ab') as out:
                out.write(crt.read_bytes()+b'\n')
        ca.chmod(0o644)
        private['preferredaiops_app']=secrets.token_hex(32)
        for key,node,role in [
            ('DATABASE_URL','preferred','aiops_routed'),('WRITER_URL','reserve','aiops_app'),
            ('MIRROR_URL','reserve','aiops_mirror'),('REJOIN_URL','preferred','aiops_rejoin'),
            ('WITNESS_URL','voter','aiops_witness')
        ]:
            pw=secrets.token_hex(32)
            private[node+role]=pw
            config[key]=address(node,role,pw)
        cert=['-v',str(ca)+':/ca.crt:ro']
        setup={**config,**private}
        mounts = []
        if options.supabase:
            from verify_supabase import SUPABASE_DEFAULTS, build
            schema = folder / 'standby.sql'
            schema.write_text(SUPABASE_DEFAULTS + '\n' + build(), encoding='utf-8')
            schema.chmod(0o644)
            mounts = ['-v', str(schema) + ':/standby.sql:ro']
            setup['SIMULATE_SUPABASE'] = '1'
        docker('run','--rm','-i','--network',net,*cert,*mounts,'-v',str(ROOT/'deploy')+':/deploy:ro',
               *[part for key in setup for part in ('-e',key)],IMAGE,'python','-',env=setup,input=SETUP)
        def server(alias):
            return start(alias,IMAGE,{**config,'PUBLIC_ORIGIN':'https://'+alias+'.example'},
                         options=[*cert,'--read-only','--tmpfs=/tmp:rw,noexec,nosuid,size=96m',
                                  '--cap-drop=ALL','--memory=512m'])
        first,second=server('east'),server('west')
        records=[]
        def check(app,writer,add=None):
            if add: records.append(add)
            action='blocked' if not writer else 'write' if add else 'read'
            docker('exec','-i',app,'python','-c',CLIENT,action,writer,*records,
                   input=private['TEST_PASSWORD'])
            print(app.split('-')[-1],action,writer or 'no quorum',len(records),flush=True)

        check(first,'primary','before')
        def verify_sites():
            docker('run','--rm','--network',net,*cert,
                   '-v',str(ROOT/'scripts/check_writer_sites.py')+':/work/check.py:ro',
                   *[part for key in config for part in ('-e',key)],
                   '-e','MULTI_USER=true','-e','PYTHONPATH=/app:/opt/packages',
                   '-e','PRIMARY_DOMAIN=local-a','-e','SECONDARY_DOMAIN=local-b',
                   '-e','WITNESS_DOMAIN=local-c',IMAGE,'python','/work/check.py',env=config)
            print('Version, schema and TLS gate passed')
        check(second,'primary')
        verify_sites()
        docker('stop',first,dbs['preferred'])
        check(second,'secondary','during')
        docker('stop',dbs['voter'])
        check(second,'')
        docker('start',dbs['voter'])
        ready(dbs['voter'])
        check(second,'secondary','quorum-restored')
        docker('start',dbs['preferred'])
        ready(dbs['preferred'])
        docker('start',first)
        check(first,'primary','after')
        check(second,'primary')
        verify_sites()
        for name in ('preferred','reserve'):
            rows=docker('exec',dbs[name],'psql','-U','postgres','-Atc',
                        'SELECT name FROM services ORDER BY name').splitlines()
            assert rows==sorted(records)
        print('Both data stores contain all four service registrations')


if __name__=='__main__':
    main()
