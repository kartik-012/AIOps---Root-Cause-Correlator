"""Generate an empty standby schema for an isolated Supabase Free project.

Output contains no passwords, user records, or enabled application logins.
Run only as the dedicated database owner after verifying the target project.
"""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def build():
    def fragment(sql):
        lines = [line.rstrip() for line in sql.splitlines()]
        if [line for line in lines if line in ('BEGIN;', 'COMMIT;')] != ['BEGIN;', 'COMMIT;']:
            raise RuntimeError("Unexpected migration transaction boundaries")
        return '\n'.join(line for line in lines if line not in ('BEGIN;', 'COMMIT;'))

    def deploy(name):
        return (ROOT / "deploy" / name).read_text(encoding="utf-8")

    migrations = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head", "--sql"],
        cwd=ROOT / "backend", text=True, stdout=subprocess.PIPE, check=True,
        env={**os.environ, "DATABASE_URL": "postgresql://postgres@localhost/postgres"},
    ).stdout
    return '\n'.join([
        """BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL search_path = public, extensions;
DO $guard$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_catalog.pg_class WHERE relnamespace='public'::regnamespace)
       OR to_regnamespace('writer_guard') IS NOT NULL
       OR EXISTS (SELECT 1 FROM pg_roles WHERE rolname IN ('aiops_app','aiops_mirror')) THEN
        RAISE EXCEPTION 'Requires an empty dedicated standby';
    END IF;
    IF to_regrole('anon') IS NULL OR to_regrole('authenticated') IS NULL
       OR to_regrole('service_role') IS NULL THEN
        RAISE EXCEPTION 'Expected Supabase API roles';
    END IF;
END
$guard$;
CREATE ROLE aiops_app NOLOGIN;
CREATE ROLE aiops_mirror NOLOGIN;
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions;
GRANT USAGE ON SCHEMA extensions TO aiops_app,aiops_mirror;
REVOKE CREATE ON SCHEMA public FROM PUBLIC, anon, authenticated, service_role;
""",
        fragment(migrations),
        fragment(deploy("runtime-grants.sql")),
        deploy("writer-standby.sql").rstrip(),
        deploy("writer-upgrade-secondary.sql").rstrip(),
        """REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON SCHEMA writer_guard FROM anon, authenticated, service_role;
REVOKE ALL ON writer_guard.authority FROM PUBLIC, anon, authenticated, service_role;
ALTER TABLE writer_guard.authority ENABLE ROW LEVEL SECURITY;
CREATE POLICY writer_metadata ON writer_guard.authority FOR ALL TO aiops_app, aiops_mirror
    USING (singleton) WITH CHECK (singleton);
DO $verify$
DECLARE item record;
BEGIN
    FOR item IN SELECT tablename FROM pg_tables WHERE schemaname='public'
    LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY',item.tablename);
        EXECUTE format('CREATE POLICY internal_only ON public.%I TO aiops_app, aiops_mirror USING (true) WITH CHECK (true)',item.tablename);
    END LOOP;
    IF (SELECT count(*) FROM pg_tables WHERE schemaname='public') <> 22 OR
       NOT EXISTS(SELECT 1 FROM writer_guard.authority WHERE NOT promoted
                  AND epoch=0 AND generation IS NULL) THEN
        RAISE EXCEPTION 'Unexpected standby schema or writer state';
    END IF;
END
$verify$;
COMMIT;""",
    ])


if __name__ == "__main__":
    print(build())
