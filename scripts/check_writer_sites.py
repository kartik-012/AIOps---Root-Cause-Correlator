"""Read-only deployment gate. Never bootstraps, promotes or repairs a database."""
from contextlib import ExitStack
from pathlib import Path
import os
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.config import Settings
from app.services.failback import P, S, W, READ, Version
from app.services.writer import validate, check_schema
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url


def check_locations(declared, hosts):
    """Provider declarations are operator assertions. Check for common shared domains too."""
    if len(set(declared)) != 3 or not all(declared):
        raise ValueError("Declare three separate failure domains")
    for suffix in (".neon.tech", ".supabase.co", ".railway.app", ".rlwy.net"):
        if sum(host.lower().rstrip(".").endswith(suffix) for host in hosts) > 1:
            raise ValueError("Voting endpoints share a managed provider")


def check(settings, locations):
    validate(settings)
    urls = [settings.DATABASE_URL, settings.WRITER_URL, settings.WITNESS_URL]
    check_locations(locations, [make_url(url).host for url in urls])
    versions = {}
    with ExitStack() as stack:
        for key, url in zip((P, S, W), urls, strict=True):
            engine = create_engine(url, hide_parameters=True, connect_args={"connect_timeout": 6})
            stack.callback(engine.dispose)
            conn = stack.enter_context(engine.connect())
            conn.exec_driver_sql("SET TRANSACTION READ ONLY")
            conn.exec_driver_sql("SET LOCAL statement_timeout = '10s'")
            if not conn.exec_driver_sql(
                "SELECT NOT pg_is_in_recovery() AND EXISTS ("
                "SELECT 1 FROM pg_stat_ssl WHERE pid=pg_backend_pid() AND ssl)"
            ).scalar_one():
                raise RuntimeError("A voting endpoint lacks TLS or is a replica")
            if key != W:
                check_schema(conn)
            versions[key] = Version(*conn.exec_driver_sql(READ[key]).one())
    if (len({v.stamp for v in versions.values()}) != 1 or versions[P].epoch <= 0
            or not versions[P].generation or not versions[P].flag or versions[S].flag):
        raise RuntimeError("Quiesce writes and check synchronization")
    print("Verified three matching voter versions, preferred authority, TLS and data schemas.")
    print("Provider independence still requires separate account and infrastructure verification.")


if __name__ == "__main__":
    try:
        profile = Settings(_env_file=None)
        locations = [os.environ[k].strip().lower() for k in
                     ("PRIMARY_DOMAIN", "SECONDARY_DOMAIN", "WITNESS_DOMAIN")]
        check(profile, locations)
    except Exception as exc:
        # Never report connection strings, credentials or provider responses.
        raise SystemExit(f"Readiness blocked ({type(exc).__name__}). Review the writer guide.") from None
