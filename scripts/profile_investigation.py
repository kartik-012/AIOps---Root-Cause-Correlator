"""Time individual SQL executions on synthetic cases only. No query text, values or hosts leave Docker."""
import json
from pathlib import Path
from check_release import IMAGE, docker, isolated_database
from scale_test import SEED

PROFILE = """
import json, math, time
from types import SimpleNamespace
from collections import defaultdict
from sqlalchemy import event,text
from app.dependencies import get_session_factory
from app.api.v1.investigation import investigate

with get_session_factory()() as db:
    keys=db.execute(text("SELECT id FROM incidents ORDER BY timestamp_start DESC LIMIT 100")).scalars().all()
    times=defaultdict(list)
    calls=[]
    def before(conn,cursor,statement,params,context,many):
        context.profile_begin=time.perf_counter()
    def after(conn,cursor,statement,params,context,many):
        ms=(time.perf_counter()-context.profile_begin)*1000
        label=next((label for pattern,label in [
            ('<=>','vector search'),('service_dependencies','dependency'),('deployment_events','changes'),
            ('incident_activity','activity'),('workspace_actions','case metadata'),
            ('incident_affected_services','affected services'),('anomalies','signals'),
            ('incidents','incident detail')] if pattern in statement),'other')
        if label=='vector search':
            label+=' resolved' if 'timestamp_end IS NOT NULL' in statement else ' general'
        times[label].append(ms)
    conn=db.connection()
    event.listen(conn,'before_cursor_execute',before)
    event.listen(conn,'after_cursor_execute',after)
    req=SimpleNamespace(state=SimpleNamespace(user={'role':'viewer','username':'tester1'}))
    assert len(keys)==100
    for key in keys:
        data=investigate(key,req,db)
        assert data['incident'].id==key
    report={label:dict(calls=len(values),total_ms=round(sum(values),3),
               p95_ms=round(sorted(values)[math.ceil(.95*len(values))-1],3))
        for label,values in times.items()}
    print(json.dumps(report))
"""


if __name__=="__main__":
    with isolated_database() as (common,db,url,_):
        env={"DATABASE_URL":url}
        docker(*common, IMAGE, "python","-",input=SEED,env=env)
        docker("exec",db,"psql","-U","postgres","-c","ANALYZE")
        results=json.loads(docker(*common,IMAGE,"python","-",input=PROFILE,env=env))
        report=dict(scope="100 synthetic saved cases, one session, sequential SQL execution. "
                    "Excludes authorization, queueing, serialization, client and network overhead outside SQL.",
                    groups=results)
        print(json.dumps(results))
        Path(__file__).resolve().parents[1].joinpath("docs","assurance-sql.json").write_text(
            json.dumps(report,indent=2)+"\n")
