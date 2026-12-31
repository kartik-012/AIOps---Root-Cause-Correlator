"""Exercise the free-service profile locally. Creates no external resources."""

from pathlib import Path
import base64
import secrets

from check_release import docker, isolated_database, IMAGE

ROOT = Path(__file__).resolve().parents[1]

CHECK = """
import os
from release import app
from fastapi.testclient import TestClient
origin=os.environ["RENDER_EXTERNAL_URL"]
with TestClient(app,base_url=origin,headers={"Origin":origin}) as c:
    assert c.get("/ready").json()=={"ready":True}
    assert c.get("/demo").status_code==200
    assert c.get("/api/v1/incidents").status_code==401
    assert c.post("/api/v1/auth/login",json={"username":"admin","password":os.environ["TEST_PASSWORD"]}).status_code==200
    assert c.get("/api/v1/auth/session").json()["authenticator"]
    assert c.get("/api/v1/incidents").headers["cross-origin-resource-policy"]=="same-origin"
    assert c.post("/api/v1/copilot/ask",content=b"x"*8193).status_code==413
    assert c.post("/api/v1/copilot/ask",json={"incident":"INC-4821","question":"Who owns this incident?"}).json()["citations"]==[]
    assert c.get("/api/v1/operations/database").json()["writable"]
    import time
    for question, title in [("Which deployment caused this?", "Deployment"), ("Why 19 seconds?", "Alert sequence"),
                            ("What was the query time?", "Request trace")]:
        reply=c.post("/api/v1/copilot/ask", json={"incident":"INC-4821","question":question}).json()
        assert reply["provider"]=="semantic" and reply["sources"][reply["citations"][0]-1]["title"]==title,reply
        print(question,reply["mode"])
    path="/api/v1/kafka/"
    status=c.get(path+"status").json()
    assert status["producer_connected"] and status["telemetry_running"] and status["audit_running"]
    if os.environ["RECOVERY"] == "1":
        for _ in range(120):
            status=c.get(path+"status").json()
            if status["history"]["telemetry_skipped"]==1 and status["telemetry_processed"]==1:
                break
            time.sleep(.1)
        assert status["history"]["restored"]==2 and status["history"]["handled"]==2, status
        assert status["history"]["pending"]==0 and status["telemetry_processed"]==1, status
        print("Recovered unpublished telemetry, skipped previously handled record")
    assert c.post(path+"publish-telemetry",json=dict(service_id="payment-service",metric_type="latency",value=14)).json()["status"]=="published"
    for _ in range(100):
        if c.get(path+"status").json()["telemetry_processed"]>status["telemetry_processed"]:
            break
        time.sleep(.1)
    else:
        raise AssertionError("Telemetry never consumed")
    if os.environ["RECOVERY"] == "0":
        # Simulate losing the process after committing an event but before Kafka accepted it.
        from app.kafka.journal import append
        append("service.telemetry",dict(service_id="payment-service",metric_type="latency",value=18))
    if os.environ["RECOVERY"]=="0":
        from app.dependencies import get_session_factory
        from app.identity import audit
        with get_session_factory()() as db:
            for _ in range(8):
                audit(db, "deniedfixture", "login", outcome="denied")
            db.commit()
    else:
        limited=c.post("/api/v1/auth/login",json={"username":"deniedfixture","password":"fixture"})
        assert limited.status_code==429 and limited.headers["retry-after"]=="300"
        print("Per-account throttle persisted across restart")
    print("Peak memory (bytes)",open("/sys/fs/cgroup/memory.peak").read())
    assert c.post("/api/v1/auth/logout").status_code==200
    assert c.get("/api/v1/incidents").status_code==401
print("Verified TLS database setup, admin, MFA availability, anonymous denial, HTTPS origin, UI and logout under 512 MiB")
"""


def main():
    blueprint = ROOT / "deploy/render-free.yaml"
    with isolated_database(empty=True) as (common, _, url, owner):
        password = secrets.token_urlsafe(28)
        docker(
            *common,
            "-v",
            str(ROOT / "scripts/prepare_cloud.py") + ":/work/scripts/prepare_cloud.py:ro",
            "-v",
            str(ROOT / "deploy/runtime-grants.sql") + ":/work/deploy/runtime-grants.sql:ro",
            "-e",
            "OWNER",
            "-e",
            "TEST_PASSWORD",
            IMAGE,
            "python",
            "-",
            env={"OWNER": owner, "DATABASE_URL": url, "TEST_PASSWORD": password},
            input="""import os,sys,pathlib
sys.path.insert(0,"/work/scripts")
import prepare_cloud as init
init.BACKEND=pathlib.Path("/app")
init.prepare(os.environ["OWNER"],os.environ["DATABASE_URL"],os.environ["TEST_PASSWORD"])
try:
    init.prepare(os.environ["OWNER"],os.environ["DATABASE_URL"],os.environ["TEST_PASSWORD"])
except ValueError as e:
    assert "empty databases" in str(e)
else:
    raise AssertionError("Re-initialization must fail")
"""
        )
        for recovery in ("0","1"):
            print(docker(
                *common,
                "-e", "RECOVERY="+recovery,
                "--read-only",
                "--tmpfs=/tmp:rw,noexec,nosuid,size=96m",
                "--memory=512m",
                "--memory-swap=512m",
                "--cap-drop=ALL",
                "-v",
                str(blueprint) + ":/blueprint.yaml:ro",
                "-e",
                "TEST_PASSWORD",
                "-e",
                "SECRET_KEY",
                "-e",
                "MFA_ENCRYPTION_KEY",
                "-e",
                "RENDER_EXTERNAL_URL=https://test.onrender.com",
                IMAGE,
                "python",
                "-",
                env={
                    "DATABASE_URL": url,
                    "TEST_PASSWORD": password,
                    "SECRET_KEY": secrets.token_hex(32),
                    "MFA_ENCRYPTION_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
                },
                input="""import os,yaml
config=yaml.safe_load(open("/blueprint.yaml"))
assert set(config)=={"services"}
service,=config["services"]
assert service["type"]=="web" and service["runtime"]=="docker" and service["plan"]=="free"
assert service["dockerfilePath"]=="./Dockerfile.release" and service["autoDeployTrigger"]=="off"
assert "disk" not in service and service.get("numInstances",1)==1
for var in service["envVars"]:
    if "value" in var:
        os.environ[var["key"]]=var["value"]
    else:
        assert var["key"] in os.environ
""" + CHECK
            ))


if __name__ == "__main__":
    main()
