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
    assert c.get("/api/v1/operations/database").json()["writable"]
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
        print(
            docker(
                *common,
                "--read-only",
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
            )
        )


if __name__ == "__main__":
    main()
