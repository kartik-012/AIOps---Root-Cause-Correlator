"""Initialize a dedicated, empty PostgreSQL database from the operator's machine."""

import os
from pathlib import Path
from getpass import getpass
import subprocess
import sys

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"


def prepare(owner, runtime, admin_password):
    a, b = make_url(owner), make_url(runtime)
    if not all(
        url.drivername == "postgresql"
        and url.host
        and url.database
        and url.password
        and url.query.get("sslmode") == "verify-full"
        and not set(url.query).difference({"sslmode", "sslrootcert", "channel_binding"})
        for url in (a, b)
    ):
        raise ValueError("Require direct PostgreSQL credentials with verified TLS.")
    if (
        (a.host, a.port, a.database) != (b.host, b.port, b.database)
        or b.username != "aiops_app"
        or a.username == b.username
        or a.password == b.password
    ):
        raise ValueError("Use separate owner and aiops_app roles on one dedicated database.")
    if not 15 <= len(admin_password.strip()) <= len(admin_password) <= 128:
        raise ValueError("Use a 15–128 character admin password.")
    app = create_engine(runtime, hide_parameters=True)
    admin = create_engine(owner, hide_parameters=True)
    with app.connect() as db:
        if db.scalar(text("""SELECT rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication
            OR rolbypassrls OR EXISTS (SELECT 1 FROM pg_auth_members WHERE member=r.oid)
            OR EXISTS (SELECT 1 FROM pg_database WHERE datname=current_database() AND datdba=r.oid)
            FROM pg_roles r WHERE rolname=current_user""")) is not False:
            raise ValueError("Runtime must be an ordinary SQL login without inherited memberships.")
    with admin.connect() as db:
        if db.scalar(text("SELECT count(*) FROM pg_tables WHERE schemaname='public'")):
            raise ValueError("Only empty databases are supported. Use the upgrade runbook instead.")
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND,
        env={**os.environ, "DATABASE_URL": owner},
        check=True,
    )
    with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as db:
        db.exec_driver_sql((ROOT / "deploy/runtime-grants.sql").read_text(encoding="utf-8"))
    sys.path.insert(0, str(BACKEND))
    from app.identity import bootstrap
    from sqlalchemy.orm import Session

    with Session(app) as db:
        if db.scalar(text("""SELECT has_schema_privilege('public','CREATE')
            OR has_table_privilege('workspace_audit','DELETE')
            OR has_table_privilege('workspace_identities','INSERT')""")):
            raise ValueError("Review runtime grants before serving traffic.")
        bootstrap(db, "admin", admin_password)


if __name__ == "__main__":
    try:
        prepare(
            getpass("Owner URL (hidden): "),
            getpass("aiops_app URL (hidden): "),
            getpass("New admin password (hidden): "),
        )
    except Exception:
        raise SystemExit(
            "Could not initialize the database. Review TLS, roles and migration status."
        ) from None
    print("Initialized admin. Only the runtime URL belongs on the web service.")
