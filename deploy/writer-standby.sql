-- Dedicated secondary project only. Apply migrations and runtime-grants.sql first.
CREATE SCHEMA writer_guard;
REVOKE ALL ON SCHEMA writer_guard FROM PUBLIC;
CREATE TABLE writer_guard.authority (
    singleton boolean PRIMARY KEY CHECK (singleton),
    generation uuid,
    promoted boolean NOT NULL DEFAULT false,
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (NOT promoted OR generation IS NOT NULL)
);
INSERT INTO writer_guard.authority(singleton) VALUES(true);
GRANT USAGE ON SCHEMA writer_guard TO aiops_app,aiops_mirror;
GRANT SELECT ON writer_guard.authority TO aiops_app,aiops_mirror;
GRANT UPDATE(generation,promoted,updated_at) ON writer_guard.authority TO aiops_mirror;
GRANT USAGE ON SCHEMA public TO aiops_mirror;
GRANT SELECT,INSERT,DELETE ON ALL TABLES IN SCHEMA public TO aiops_mirror;
REVOKE INSERT,DELETE ON public.alembic_version FROM aiops_mirror;
GRANT USAGE,SELECT,UPDATE ON ALL SEQUENCES IN SCHEMA public TO aiops_mirror;
CREATE FUNCTION writer_guard.guard_change() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE active boolean;
BEGIN
    SELECT promoted INTO STRICT active FROM writer_guard.authority WHERE singleton;
    IF (current_user='aiops_app' AND NOT active) OR
       (current_user='aiops_mirror' AND active) THEN
        RAISE EXCEPTION 'Wrong writer for active generation' USING ERRCODE='25006';
    END IF;
    RETURN NULL;
END
$$;
DO $$
DECLARE t record;
BEGIN
    FOR t IN SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename <> 'alembic_version' ORDER BY tablename
    LOOP
        EXECUTE format('CREATE TRIGGER require_writer BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON public.%I FOR EACH STATEMENT EXECUTE FUNCTION writer_guard.guard_change()',t.tablename);
    END LOOP;
END
$$;
