-- Install on the preferred writer as schema owner. Existing sessions keep read access.
CREATE SCHEMA IF NOT EXISTS writer_guard;
REVOKE ALL ON SCHEMA writer_guard FROM PUBLIC;
GRANT USAGE ON SCHEMA writer_guard TO aiops_app;
CREATE TABLE IF NOT EXISTS writer_guard.position (
    singleton boolean PRIMARY KEY CHECK (singleton),
    generation uuid NOT NULL,
    enabled boolean NOT NULL DEFAULT false
);
INSERT INTO writer_guard.position(singleton,generation) VALUES(true,gen_random_uuid())
ON CONFLICT DO NOTHING;
GRANT SELECT ON writer_guard.position TO aiops_routed;
GRANT UPDATE(generation) ON writer_guard.position TO aiops_routed;

CREATE OR REPLACE FUNCTION writer_guard.guard_change() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    IF (SELECT enabled FROM writer_guard.position WHERE singleton)
       AND (session_user <> 'aiops_routed' OR current_setting('aiops.guarded',true) IS DISTINCT FROM 'yes') THEN
        RAISE EXCEPTION 'Writer routing is required' USING ERRCODE='25006';
    END IF;
    PERFORM set_config('aiops.dirty','yes',true);
    RETURN NULL;
END
$$;
REVOKE ALL ON FUNCTION writer_guard.guard_change() FROM PUBLIC;
DO $$
DECLARE t record;
BEGIN
    FOR t IN SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename <> 'alembic_version' ORDER BY tablename
    LOOP
        EXECUTE format('CREATE OR REPLACE TRIGGER require_writer BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON public.%I FOR EACH STATEMENT EXECUTE FUNCTION writer_guard.guard_change()',t.tablename);
    END LOOP;
END
$$;
