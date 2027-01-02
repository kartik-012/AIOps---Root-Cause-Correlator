"""Encrypted logical backups and non-overwriting restores for the interview PostgreSQL container."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import time

from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".aiops-local"
STORE = LOCAL / "backups"
KEY = LOCAL / "recovery.key"
CONTAINER = "aiops-interview-postgres-1"


def pg(*args, data=None):
    return subprocess.run(["docker", "exec", "-i", CONTAINER, *args],
                          input=data, stdout=subprocess.PIPE, check=True).stdout


def sql(name, query):
    return pg("psql", "-X", "-v", "ON_ERROR_STOP=1", "-U", "migrator",
              "-d", name, "-At", "-c", query).decode().strip()


def fingerprint(name):
    # Only generated public table names are used as identifiers. Never export rows to the report.
    tables = sql(name, """SELECT tablename FROM pg_tables WHERE schemaname='public'
                 AND tablename NOT IN ('workspace_sessions','workspace_flows','workspace_limits','workspace_events','workspace_actions') ORDER BY 1""").splitlines()
    results = {}
    for table in tables:
        if not table.replace("_","").isalnum():
            raise RuntimeError("Unexpected table name")
        rows = pg("psql", "-X", "-U", "migrator", "-d", name, "-At", "-c",
                  f"""SELECT row_to_json(t)::text AS payload FROM public."{table}" t ORDER BY 1""")
        results[table] = [len(rows.splitlines()), hashlib.sha256(rows).hexdigest()]
    return results


def durable(name):
    # Keep versioned case history and retry receipts. Never restore temporary runbook approvals.
    if sql(name,"SELECT to_regclass('public.workspace_actions') IS NOT NULL") != "t":
        return []
    return json.loads(sql(name, """SELECT coalesce(json_agg(t ORDER BY id),'[]'::json)
        FROM workspace_actions t WHERE id LIKE 'case:v1:%' OR id LIKE 'receipt:v1:%'"""))


def backup():
    STORE.mkdir(parents=True, exist_ok=True)
    if not KEY.exists():
        if list(STORE.glob("*.enc")):
            raise RuntimeError("Restore the existing recovery key first.")
        with KEY.open("xb") as output:
            output.write(Fernet.generate_key())
        KEY.chmod(0o600)
    before = fingerprint("aiops")
    records = durable("aiops")
    dump = pg("pg_dump", "-U", "migrator", "-Fc", "--no-owner", "--no-privileges",
              "--exclude-table-data=public.workspace_sessions", "--exclude-table-data=public.workspace_flows", "--exclude-table-data=public.workspace_actions",
              "--exclude-table-data=public.workspace_events","--exclude-table-data=public.workspace_limits", "aiops")
    if before != fingerprint("aiops") or records != durable("aiops"):
        raise RuntimeError("Records changed. Retry during a quiet period.")
    encrypted = Fernet(KEY.read_bytes()).encrypt(json.dumps({"format":2, "tables":before, "records":records}).encode()+b"\n"+dump)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = STORE / (stamp + ".pgdump.enc")
    with path.open("xb") as output:
        output.write(encrypted)
        output.flush()
        os.fsync(output.fileno())
    print("Encrypted backup created", path.name, len(encrypted), "bytes")
    return path


def restore(path, keep):
    started = time.perf_counter()
    payload = Fernet(KEY.read_bytes()).decrypt(path.read_bytes())
    manifest, dump = payload.split(b"\n", 1)
    content = json.loads(manifest)
    expected = content["tables"] if content.get("format")==2 else content
    records = content.get("records", []) if content.get("format")==2 else []
    target = "aiops_restore_" + secrets.token_hex(8)
    pg("createdb", "-U", "migrator", "-T", "template0", target)
    success = False
    try:
        pg("pg_restore", "-U", "migrator", "--single-transaction", "--no-owner",
           "--no-privileges", "-d", target, data=dump)
        if records:
            if any(not row["id"].startswith(("case:v1:", "receipt:v1:")) for row in records):
                raise RuntimeError("Unexpected approval in backup")
            # Pass values on stdin. JSON escapes newlines and the SQL literal uses standard strings.
            escaped = json.dumps(records, ensure_ascii=True).replace("'", "''")
            pg("psql","-X","-q","-v","ON_ERROR_STOP=1","-U","migrator","-d",target,
               data=("SET standard_conforming_strings=on; INSERT INTO workspace_actions "
                     "SELECT * FROM json_populate_recordset(NULL::workspace_actions,'"+escaped+"');").encode())
        if records != durable(target):
            raise RuntimeError("Case history or operation receipts differ")
        if expected != fingerprint(target):
            raise RuntimeError("Restored rows differ from source")
        if "workspace_users" in expected and sql(target,"SELECT count(*) FROM workspace_sessions") != "0":
            raise RuntimeError("Unexpected restored sessions")
        if "workspace_identities" in expected and sql(target,"SELECT count(*) FROM workspace_flows") != "0":
            raise RuntimeError("Unexpected restored sign-in flows")
        if sql(target,"SELECT to_regclass('public.idx_incidents_signature_hnsw') IS NOT NULL") != "t":
            raise RuntimeError("Vector index missing")
        if sql(target,"SELECT '[1,2]'::vector <=> '[1,2]'::vector < 0.00001") != "t":
            raise RuntimeError("Vector operations failed")
        if keep:
            sql(target, "GRANT USAGE ON SCHEMA public TO aiops_app; "
                "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO aiops_app; "
                "GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO aiops_app; "
                "REVOKE INSERT, UPDATE, DELETE ON alembic_version FROM aiops_app; " +
                ("REVOKE INSERT, UPDATE, DELETE ON workspace_identities FROM aiops_app; " if "workspace_identities" in expected else "") +
                ("REVOKE UPDATE, DELETE ON workspace_audit, incident_activity FROM aiops_app" if "incident_activity" in expected else ("REVOKE UPDATE, DELETE ON workspace_audit FROM aiops_app" if "workspace_audit" in expected else "")))
        info = dict(revision=sql(target,"SELECT version_num FROM alembic_version"),
                    tables_verified=len(expected), incidents=expected["incidents"][0],
                    restore_and_check_seconds=round(time.perf_counter()-started, 3),
                    vector_index=True, sessions_restored=0, case_records=len(records),
                    retained_database=target if keep else None)
        success = True
        print(json.dumps(info))
    finally:
        # Only this freshly created scratch database can be removed.
        if not success or not keep:
            pg("dropdb", "-U", "migrator", target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["backup","verify","restore-copy","drill"])
    parser.add_argument("archive", nargs="?", type=Path)
    args = parser.parse_args()
    if args.action in ("verify","restore-copy") and not args.archive:
        parser.error("Provide the encrypted archive path")
    archive = backup() if args.action in ("backup","drill") else args.archive
    if args.action != "backup":
        restore(archive, args.action == "restore-copy")
