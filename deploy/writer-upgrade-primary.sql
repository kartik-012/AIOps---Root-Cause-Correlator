-- Apply once, after the original guard. Epoch zero supports the old app until first reconciliation.
ALTER TABLE writer_guard.position ADD COLUMN epoch bigint NOT NULL DEFAULT 0 CHECK(epoch>=0);
GRANT USAGE ON SCHEMA writer_guard, public TO aiops_rejoin;
GRANT SELECT, INSERT, DELETE ON ALL TABLES IN SCHEMA public TO aiops_rejoin;
REVOKE INSERT, DELETE ON public.alembic_version FROM aiops_rejoin;
GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO aiops_rejoin;
GRANT SELECT ON writer_guard.position TO aiops_rejoin;
GRANT UPDATE(epoch,generation) ON writer_guard.position TO aiops_routed,aiops_rejoin;

CREATE OR REPLACE FUNCTION writer_guard.guard_change() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE state record;
BEGIN
    SELECT * INTO STRICT state FROM writer_guard.position WHERE singleton;
    IF session_user='aiops_rejoin' AND current_setting('aiops.repair',true)='yes' THEN
        RETURN NULL;
    END IF;
    IF state.epoch=0 AND current_setting('aiops.routed',true) IS DISTINCT FROM 'yes' THEN
        IF NOT state.enabled OR (session_user='aiops_routed' AND current_setting('aiops.guarded',true)='yes') THEN
            PERFORM set_config('aiops.dirty','yes',true);
            RETURN NULL;
        END IF;
    ELSIF session_user='aiops_routed' AND state.enabled AND
          current_setting('aiops.routed',true)='yes' THEN
        PERFORM set_config('aiops.dirty','yes',true);
        RETURN NULL;
    END IF;
    RAISE EXCEPTION 'Inactive writer' USING ERRCODE='25006';
END
$$;
REVOKE ALL ON FUNCTION writer_guard.guard_change() FROM PUBLIC;
