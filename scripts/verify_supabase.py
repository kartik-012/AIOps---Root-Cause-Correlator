"""Check the staged Supabase DDL on temporary, isolated PostgreSQL."""
from check_release import PG, docker
from prepare_supabase import build, ROOT
import secrets
import subprocess
import time


SUPABASE_DEFAULTS = """CREATE SCHEMA extensions;
CREATE ROLE anon;
CREATE ROLE authenticated;
CREATE ROLE service_role BYPASSRLS;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES
    TO anon,authenticated,service_role;"""


def main():
    schema = build()
    node = docker("run", "-d", "--network", "none", "-e", "POSTGRES_PASSWORD",
                  PG, env={"POSTGRES_PASSWORD": secrets.token_hex(32)}).strip()
    try:
        for _ in range(40):
            if 'accepting connections' in docker("exec", node, "sh", "-c",
                    "pg_isready -h 127.0.0.1 -U postgres || true"):
                break
            time.sleep(1)
        else:
            raise RuntimeError("PostgreSQL failed to start")

        def sql(statement):
            return docker("exec", "-i", node, "psql", "-XAtq", "-v", "ON_ERROR_STOP=1",
                          "-U", "postgres", input=statement).strip()

        sql(SUPABASE_DEFAULTS)
        sql(schema)
        check = (ROOT / "deploy/check-empty-standby.sql").read_text(encoding="utf-8")
        assert sql(check) == "blocked|0|21|23|0|0|f"
        assert sql("""SELECT count(*) FROM pg_tables WHERE schemaname='public'
            AND rowsecurity AND NOT has_table_privilege('anon',format('%I.%I',schemaname,tablename),'SELECT')
            AND NOT has_table_privilege('authenticated',format('%I.%I',schemaname,tablename),'SELECT')
            AND NOT has_table_privilege('service_role',format('%I.%I',schemaname,tablename),'SELECT');""") == '22'
        assert sql("SELECT count(*) FROM pg_roles WHERE rolname IN ('aiops_mirror','aiops_app') AND NOT rolcanlogin") == '2'
        assert sql("SET ROLE aiops_app; SELECT count(*) FROM incidents") == '0'
        assert sql("SELECT count(*) FROM pg_policies WHERE schemaname IN ('public','writer_guard')") == '23'
        assert sql("SELECT rowsecurity FROM pg_tables WHERE schemaname='writer_guard' AND tablename='authority'") == 't'
        for role in ('aiops_app', 'aiops_mirror'):
            assert sql(f"SET ROLE {role}; SELECT epoch FROM writer_guard.authority") == '0'
        assert sql("SELECT count(*) FROM pg_trigger WHERE tgname='require_writer'") == '21'
        try:
            sql(schema)
        except subprocess.CalledProcessError:
            assert sql("SELECT epoch FROM writer_guard.authority WHERE NOT promoted") == '0'
        else:
            raise AssertionError("A second install must refuse an occupied destination")
        print("Verified 22 protected tables, no API reads, disabled logins and safe re-run refusal")
    finally:
        docker("rm", "-f", "-v", node)


if __name__ == "__main__":
    main()
