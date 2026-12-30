"""Destructive only inside a fresh, private Docker fixture. No external target accepted."""

from contextlib import ExitStack
import json
import secrets
import subprocess
import time

from check_release import docker, isolated_database, IMAGE, PG


def sql(name, query):
    return docker(
        "exec", "-i", name, "psql", "-XAtq", "-v", "ON_ERROR_STOP=1", "-U", "postgres", input=query
    ).strip()


def wait_for(check, label, seconds=60):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.4)
    raise RuntimeError(f"Timed out waiting for {label}")


def cleanup(name):
    subprocess.run(["docker", "rm", "-fv", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def standby(net, primary, follower):
    # A TLS-only replication role. Neither the app nor the standby receives the owner password.
    password = secrets.token_hex(26)
    sql(primary, "CREATE ROLE replicator LOGIN REPLICATION PASSWORD '" + password + "';")
    docker(
        "exec",
        primary,
        "sh",
        "-ec",
        """
        cp -p /tmp/server.key /tmp/root.crt "$PGDATA/"
        echo 'hostssl replication replicator all scram-sha-256' >> "$PGDATA/pg_hba.conf"
    """,
    )
    sql(primary, "SELECT pg_reload_conf()")
    # Trust the disposable fixture CA, then take a consistent physical copy.
    docker(
        "run",
        "-d",
        "--rm",
        "--network",
        net,
        "--network-alias",
        "standby",
        "--name",
        follower,
        "--user",
        "postgres",
        "--entrypoint",
        "sleep",
        PG,
        "infinity",
    )
    docker(
        "exec",
        "-i",
        follower,
        "sh",
        "-ec",
        "cat > /tmp/db.crt",
        input=docker("exec", primary, "cat", "/tmp/root.crt"),
    )
    docker(
        "exec",
        "-e",
        "PGPASSWORD",
        follower,
        "sh",
        "-ec",
        """
        umask 077
        printf 'db:5432:replication:replicator:%s\\n' "$PGPASSWORD" > /tmp/replication.pass
        unset PGPASSWORD
        chmod 700 "$PGDATA"
        pg_basebackup --checkpoint=fast -D "$PGDATA" -X stream -R -w -d \
            'host=db port=5432 user=replicator sslmode=verify-full sslrootcert=/tmp/db.crt passfile=/tmp/replication.pass application_name=partner'
        pg_ctl -D "$PGDATA" -l /tmp/pg.log -o '-c ssl=on -c ssl_cert_file=root.crt -c ssl_key_file=server.key' -w start
    """,
        env={"PGPASSWORD": password},
    )
    assert sql(follower, "SELECT pg_is_in_recovery()") == "t"
    assert sql(follower, "SELECT status FROM pg_stat_wal_receiver") == "streaming"
    sql(
        primary,
        """ALTER SYSTEM SET synchronous_standby_names = 'FIRST 1 (partner)';
        ALTER SYSTEM SET synchronous_commit = 'remote_apply';
        SELECT pg_reload_conf();""",
    )
    wait_for(
        lambda: sql(
            primary,
            """SELECT sync_state FROM pg_stat_replication r JOIN pg_stat_ssl s USING(pid)
               WHERE application_name='partner' AND s.ssl""",
        )
        == "sync",
        "synchronous TLS stream",
    )
    assert sql(primary, "SHOW synchronous_commit") == "remote_apply"


PROBE = """
import os, json, httpx
state=json.loads(os.environ["STATE"])
with httpx.Client(base_url="http://127.0.0.1:8001",trust_env=False,timeout=15,
                  headers={"Origin":"https://release.example.org"}) as c:
    if "cookie" in state:
        c.headers["cookie"]="__Host-aiops="+state["cookie"]
    phase=os.environ["PHASE"]
    if phase=="start":
        response=c.post("/api/v1/auth/login",json={"username":"owner","password":state["password"]})
        response.raise_for_status()
        cookie=response.cookies.get("__Host-aiops")
        c.headers["cookie"]="__Host-aiops="+cookie
        item=c.post("/api/v1/runbook/training/governance/request-dossier").raise_for_status().json()
        print(json.dumps({"cookie":cookie,"path":"/api/v1/runbook/governance/"+item["session_id"]}))
    elif phase=="down":
        assert c.get("/health").status_code==200
        assert c.get("/ready").status_code==503
        assert c.get("/api/v1/incidents").status_code==503
    else:
        assert c.get("/api/v1/operations/database").raise_for_status().json()["writable"]
        assert c.get("/api/v1/auth/session").json()["user"]["username"]=="owner"
        path=state["path"]
        assert c.get(path).raise_for_status().json()["status"]=="SHIELD_ACTIVE_AWAITING_ADMIN"
        c.post(path+"/shadow-dry-run").raise_for_status()
        assert c.get(path).json()["status"]=="SHADOW_DRY_RUN_VERIFIED"
        assert c.post("/api/v1/auth/logout").status_code==200
        assert c.get(path).status_code==401
"""


def main():
    with isolated_database() as (common, primary, url, _), ExitStack() as stack:
        net = primary[:-3]
        follower, app = net + "-standby", net + "-app"
        stack.callback(cleanup, follower)
        standby(net, primary, follower)
        print("Synchronous TLS streaming and remote apply verified", flush=True)
        pwd = secrets.token_urlsafe(28)
        docker(
            *common,
            "-e",
            "PASSWORD",
            IMAGE,
            "python",
            "-c",
            "import os; from app.identity import bootstrap; from app.dependencies import get_session_factory; "
            "bootstrap(get_session_factory()(), 'owner', os.environ['PASSWORD'])",
            env={"DATABASE_URL": url, "PASSWORD": pwd},
        )
        stack.callback(cleanup, app)
        docker(
            *common,
            "-d",
            "--name",
            app,
            "--read-only",
            "--cap-drop=ALL",
            "-e",
            "PUBLIC_ORIGIN=https://release.example.org",
            "-e",
            "SECRET_KEY",
            "--health-interval=3s",
            "-e",
            "REPLICA_MODE=true",
            "-e",
            "DATABASE_STANDBY_HOST=standby",
            IMAGE,
            env={"DATABASE_URL": url, "SECRET_KEY": secrets.token_hex(32)},
        )

        def ready():
            return (
                docker(
                    "exec",
                    app,
                    "python",
                    "-c",
                    "import httpx; print(httpx.get('http://127.0.0.1:8001/ready',timeout=10).status_code)",
                ).strip()
                == "200"
            )

        def probe(phase, state):
            return docker(
                "exec",
                "-i",
                "-e",
                "PHASE=" + phase,
                "-e",
                "STATE",
                app,
                "python",
                "-",
                input=PROBE,
                env={"STATE": json.dumps(state)},
            )

        wait_for(
            lambda: docker("inspect", "-f", "{{.State.Health.Status}}", app).strip() == "healthy",
            "app health",
            100,
        )
        started = docker("inspect", "-f", "{{.State.StartedAt}}", app)
        state = json.loads(probe("start", {"password": pwd}))
        assert sql(follower, "SELECT count(*) FROM workspace_sessions") == "1"
        assert sql(follower, "SELECT count(*) FROM workspace_actions") == "1"
        before = sql(follower, "SELECT count(*) FROM workspace_audit")
        start = time.monotonic()
        docker("kill", primary)
        # --rm deletes this disposable primary. Never promote on a mere loss of connectivity.
        wait_for(
            lambda: primary not in docker("ps", "-a", "--format", "{{.Names}}").splitlines(),
            "primary removal",
        )
        probe("down", state)
        assert sql(follower, "SELECT pg_is_in_recovery()") == "t"
        promoted = time.monotonic()
        assert sql(follower, "SELECT pg_promote(true,20)") == "t"
        wait_for(ready, "writable standby", 40)
        restored = time.monotonic()
        probe("after", state)
        assert docker("inspect", "-f", "{{.State.StartedAt}}", app) == started
        assert int(sql(follower, "SELECT count(*) FROM workspace_audit")) > int(before)
        assert sql(follower, "SELECT count(*) FROM workspace_sessions") == "0"
        assert sql(follower, "SELECT count(*) FROM workspace_actions WHERE version=2") == "1"
        print(
            json.dumps(
                dict(
                    stop_to_ready_seconds=round(restored - start, 3),
                    promotion_to_ready_seconds=round(restored - promoted, 3),
                    app_restarts=0,
                    verified=["read-only standby denied", "session", "approval", "audit", "write", "logout"],
                )
            )
        )


if __name__ == "__main__":
    main()
