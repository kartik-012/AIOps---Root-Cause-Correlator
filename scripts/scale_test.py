"""Bounded release workload on an isolated Docker network. No external target option."""

import json
from pathlib import Path
import secrets
import subprocess
import time

from check_release import IMAGE, docker, isolated_database

SEED = """
from sqlalchemy import text
from app.dependencies import get_session_factory
with get_session_factory()() as db:
    db.execute(text('''
    INSERT INTO workspace_users(username,password_hash,role)
    SELECT 'tester'||n,'disabled','viewer' FROM generate_series(1,128) AS n;
    INSERT INTO workspace_sessions(digest,username,expires_at)
    SELECT encode(sha256(convert_to('isolated-test-'||n,'UTF8')),'hex'),'tester'||n,now()+interval '1 hour'
    FROM generate_series(1,128) AS n;
    INSERT INTO services (id,name,revenue_weight,created_at)
    SELECT gen_random_uuid(),'service-'||n,1,now() FROM generate_series(1,100) AS n;
    CREATE TEMP TABLE catalog AS SELECT row_number() OVER (ORDER BY name) AS n,id FROM services;
    INSERT INTO service_dependencies(id,from_service_id,to_service_id)
    SELECT gen_random_uuid(),a.id,b.id FROM catalog a JOIN catalog b ON b.n=(a.n+98)%100+1;
    CREATE TEMP TABLE batch AS SELECT gen_random_uuid() AS id,n,
      now()::timestamp - make_interval(secs=>n*20) AS t FROM generate_series(1,10000) n;
    INSERT INTO incidents(id,timestamp_start,root_cause_service_id,root_cause_type,confidence_at_detection,
          is_multi_root_cause,was_false_positive,tenant_id,environment,anomaly_signature,created_at)
    SELECT b.id,t,s.id,'cpu_spike',0.83,false,false,'test','load',
        ARRAY[1,random(),random(),random(),random(),random(),random()]::vector,t
        FROM batch b JOIN catalog s ON s.n=b.n%100+1;
    INSERT INTO incident_affected_services(id,incident_id,service_id,propagation_order,affected_at)
    SELECT gen_random_uuid(),b.id,s.id,k,t+make_interval(secs=>k*3)
        FROM batch b CROSS JOIN generate_series(0,2) k JOIN catalog s ON true
        WHERE s.n=(b.n+k)%100+1;
    INSERT INTO anomalies(id,incident_id,service_id,metric_type,z_score,severity,detected_at)
    SELECT gen_random_uuid(),incident_id,service_id,'cpu_usage',4.1,'high',affected_at
        FROM incident_affected_services;
    '''))
    db.commit()
"""

WORKLOAD = """
import asyncio, math, time, json
from collections import Counter
import httpx

async def main():
    async with httpx.AsyncClient(base_url='http://workspace:8001/api/v1/',trust_env=False,timeout=15,
            limits=httpx.Limits(max_connections=128,max_keepalive_connections=128,keepalive_expiry=2.0)) as client:
        def headers(i):
            return {'Cookie':'__Host-aiops=isolated-test-'+str(1+i%128)}
        ids=[i['incident_id'] for i in (await client.get('incidents?limit=500',headers=headers(0))).raise_for_status().json()]
        assert len(ids)==500
        async def stage(workers,count):
            samples=[]
            server=[]
            outside=[]
            timings={}
            status=Counter()
            failed_routes=Counter()
            routes=Counter()
            async def worker(i):
                for n in range(i,count,workers):
                    key=ids[(n*73+n//10)%len(ids)]
                    route=['investigations/'+key,'incidents?limit=20','services','auth/session','correlation/incidents/'+key][n%5]
                    begin=time.perf_counter()
                    try:
                        resp=await client.get(route,headers=headers(i))
                        returned=(time.perf_counter()-begin)*1000
                        raw=resp.headers.get('x-process-time-ms')
                        if raw:
                            server.append(float(raw))
                            outside.append(max(0,returned-float(raw)))
                        code=str(resp.status_code)
                        if code=='200':
                            data=resp.json()
                            if not (data['incident']['id']==key and len(data['incident']['anomalies'])==3 and
                                    data['assessment']['checks'] and not data['team']['members'] if n%5==0 else
                                    len(data)==20 if n%5==1 else len(data)==100 if n%5==2 else
                                    data['user']['username']=='tester'+str(i+1) if n%5==3 else data['id']==key):
                                code='invalid'
                    except Exception as ex:
                        code=type(ex).__name__
                    samples.append((time.perf_counter()-begin)*1000)
                    category=route.split('/')[0].split('?')[0]
                    timings.setdefault(category,[]).append(samples[-1])
                    status[code]+=1
                    if code!='200':
                        failed_routes[route.split('/')[0].split('?')[0]]+=1
                    routes[route.split('/')[0].split('?')[0]]+=1
            start=time.perf_counter()
            await asyncio.gather(*(worker(i) for i in range(workers)))
            elapsed=time.perf_counter()-start
            samples.sort()
            by_route={name:dict(requests=len(times),**{
                'p'+str(p)+'_ms':round(sorted(times)[math.ceil(p*len(times)/100)-1],2) for p in (50,95,99)
            }) for name,times in timings.items()}
            def distribution(times):
                ordered=sorted(times)
                if not times:
                    return None
                return dict(samples=len(times),**{'p'+str(p)+'_ms':round(ordered[math.ceil(p*len(times)/100)-1],2)
                                                 for p in (50,95,99)})
            return dict(inside_handler=distribution(server),outside_handler=distribution(outside),
                by_route=by_route,concurrency=workers,requests=count,seconds=round(elapsed,2),requests_per_second=round(count/elapsed,2),
                outcomes=dict(status),errors=count-status['200'],failed_routes=dict(failed_routes),routes=dict(routes),
                **{'p'+str(p)+'_ms':round(samples[math.ceil(p*count/100)-1],2) for p in (50,95,99)})
        await stage(8,100)
        for workers,count in [(8,1000),(32,3000),(64,4000),(128,4000)]:
            print(json.dumps(await stage(workers,count)),flush=True)
asyncio.run(main())
"""


def main():
    from datetime import datetime, timezone

    with isolated_database() as (common, db, url, _):
        net = db[:-3]
        env = {"DATABASE_URL": url, "SECRET_KEY": secrets.token_hex(32)}
        docker(*common, IMAGE, "python", "-", input=SEED, env=env)
        docker("exec", db, "psql", "-U", "postgres", "-c", "ANALYZE")
        name = net + "-api"
        try:
            docker(
                *common,
                "-d",
                "--name",
                name,
                "--network-alias",
                "workspace",
                "--read-only",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "-e",
                "SECRET_KEY",
                "-e",
                "PUBLIC_ORIGIN=https://release.example.org",
                IMAGE,
                env=env
            )
            for _ in range(40):
                if "ready" in docker(
                    "exec",
                    name,
                    "python",
                    "-c",
                    "import urllib.request as u\ntry: print(u.urlopen('http://127.0.0.1:8001/ready').read())\nexcept OSError: pass",
                ):
                    break
                time.sleep(1)
            else:
                raise RuntimeError("Server failed readiness")
            raw = docker("run", "--rm", "-i", "--network", net, IMAGE, "python", "-", input=WORKLOAD)
            rows = [json.loads(line) for line in raw.splitlines()]
            print(raw)
            report = dict(
                timestamp=datetime.now(timezone.utc).isoformat(),
                incidents=10000,
                anomalies=30000,
                services=100,
                users=128,
                warmup=100,
                stages=rows,
                scope="Disposable Docker network, one release worker, internal HTTP, TLS PostgreSQL, seeded viewer sessions, synthetic read traffic",
            )
            path = Path(__file__).resolve().parents[1] / "docs" / "scale-results.json"
            path.parent.mkdir(exist_ok=True,parents=True)
            path.write_text(json.dumps(report, indent=2) + "\n")
            if len(rows) != 4 or any(r["errors"] for r in rows):
                raise SystemExit("Scale test failed")
        finally:
            subprocess.run(["docker", "rm", "-f", name], check=False)


if __name__ == "__main__":
    main()
