"""Small-workspace, one-way snapshot publisher. Never promotes a second writer."""
import asyncio
import logging
import time
from contextlib import closing

import psycopg2
from sqlalchemy.engine import make_url

TABLES = ("services", "service_dependencies", "incidents", "incident_affected_services",
          "anomalies", "deployment_events", "incident_activity")
MAX_BYTES = 8 * 1024 * 1024
ELIGIBLE = """SELECT u.username,i.issuer,i.subject FROM public.workspace_users u
    JOIN public.workspace_identities i USING (username)
    WHERE u.active AND u.role='viewer' AND u.local_until IS NULL"""
log = logging.getLogger(__name__)


def validate_target(source, target):
    src, dst = make_url(source), make_url(target)
    if (dst.drivername != "postgresql" or not dst.host or not dst.password
            or dst.host.lower().rstrip(".") == (src.host or "").lower().rstrip(".")
            or dst.username != "aiops_sync" or dst.query.get("sslmode") != "verify-full"
            or dst.query.get("channel_binding") != "require"
            or set(dst.query) - {"sslmode", "channel_binding", "sslrootcert"}):
        raise ValueError("Archive requires a distinct verified PostgreSQL sync login")


def publish(source, target, expected=None):
    validate_target(source, target)
    opts = dict(connect_timeout=8, options="-c statement_timeout=12000 -c lock_timeout=3000")
    # Use one consistent MVCC snapshot. No sessions, tokens, passwords or MFA data.
    with closing(psycopg2.connect(source, **opts)) as src, src, src.cursor() as read:
        src.set_session(isolation_level="REPEATABLE READ", readonly=True)
        if expected is not None:
            from app.services.failback import READ
            site, stamp = expected
            read.execute(READ[site])
            if read.fetchone()[:2] != stamp:
                raise ValueError("Archive source changed")
        read.execute("SELECT transaction_timestamp(), version_num FROM public.alembic_version")
        captured, revision = read.fetchone()
        data = {}
        size = 0
        for table in TABLES + ("eligible",):
            query = ELIGIBLE if table == "eligible" else "SELECT * FROM public." + table
            read.execute("SELECT coalesce(sum(pg_column_size(r)),0),count(*) FROM (" + query + ") r")
            amount, count = read.fetchone()
            if amount + size > MAX_BYTES or count > 20000:
                raise ValueError("Archive exceeds demo capacity")
            read.execute("SELECT coalesce(json_agg(r)::text,'[]') FROM (" + query + ") r")
            data[table] = read.fetchone()[0]
            size += len(data[table].encode())
            if size > MAX_BYTES:
                raise ValueError("Archive exceeds demo capacity")
    with closing(psycopg2.connect(target, **opts)) as dst, dst, dst.cursor() as write:
        write.execute("SELECT pg_advisory_xact_lock(82745230)")
        write.execute("SELECT current_user,version_num FROM public.alembic_version")
        if write.fetchone() != ("aiops_sync", revision):
            raise ValueError("Invalid archive role or schema")
        write.execute("SELECT captured_at FROM recovery.snapshot WHERE singleton")
        previous = write.fetchone()
        if previous and previous[0] >= captured:
            return False
        # Readers see either the entire prior snapshot or the new one, even on error.
        for name in reversed(TABLES):
            write.execute("DELETE FROM public." + name)
        write.execute("DELETE FROM recovery.eligible")
        for name, rows in data.items():
            table = "recovery.eligible" if name == "eligible" else "public." + name
            write.execute(f"INSERT INTO {table} SELECT * FROM json_populate_recordset(NULL::{table},%s)", (rows,))
        write.execute("""INSERT INTO recovery.snapshot
            SELECT true,%s,count(*) FROM public.incidents ON CONFLICT(singleton) DO UPDATE
            SET captured_at=excluded.captured_at, incident_count=excluded.incident_count""", (captured,))
        return True


class Publisher:
    """Coalesce real activity. No idle scheduler and no retry of original writes."""
    def __init__(self, settings):
        self.settings = settings
        self.dirty = False
        self.next_check = 0
        self.task = None

    def request(self, changed=False):
        self.dirty |= changed
        if self.task and not self.task.done():
            return
        if self.dirty or time.monotonic() >= self.next_check:
            self.task = asyncio.create_task(self.refresh())

    async def refresh(self):
        while True:
            await asyncio.sleep(2)
            self.dirty = False
            try:
                source = self.settings.DATABASE_URL
                if getattr(self.settings, "WRITER_URL", None) and isinstance(self.settings.WRITER_URL, str):
                    # The committed standby image is authoritative before and after promotion.
                    source = self.settings.WRITER_URL
                if isinstance(getattr(self.settings, "WITNESS_URL", None), str) and self.settings.WITNESS_URL:
                    from app.dependencies import get_session_factory
                    decision = await asyncio.to_thread(get_session_factory().writer.select)
                    if decision[0] == "primary":
                        source = self.settings.DATABASE_URL
                    await asyncio.to_thread(publish, source, self.settings.ARCHIVE_URL, decision)
                else:
                    await asyncio.to_thread(publish, source, self.settings.ARCHIVE_URL)
                self.next_check = time.monotonic() + 300
            except Exception:
                log.warning("Archive refresh failed. Retaining last committed snapshot.")
                self.next_check = time.monotonic() + 30
            if not self.dirty:
                return
