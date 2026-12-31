-- Apply once, after the original guard. Epoch zero supports the old app until first reconciliation.
ALTER TABLE writer_guard.authority ADD COLUMN epoch bigint NOT NULL DEFAULT 0 CHECK(epoch>=0);

GRANT UPDATE(epoch,generation,promoted,updated_at) ON writer_guard.authority TO aiops_app,aiops_mirror;

CREATE OR REPLACE FUNCTION writer_guard.guard_change() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE state record;
BEGIN
    SELECT * INTO STRICT state FROM writer_guard.authority WHERE singleton;
    IF session_user='aiops_mirror' AND current_setting('aiops.repair',true)='yes' THEN
        RETURN NULL;
    END IF;
    IF state.epoch=0 AND current_setting('aiops.routed',true) IS DISTINCT FROM 'yes' THEN
        IF (session_user='aiops_mirror' AND NOT state.promoted) OR
           (session_user='aiops_app' AND state.promoted) THEN
            RETURN NULL;
        END IF;
    ELSIF session_user='aiops_app' AND state.promoted AND
          current_setting('aiops.routed',true)='yes' THEN
        PERFORM set_config('aiops.dirty','yes',true);
        RETURN NULL;
    END IF;
    RAISE EXCEPTION 'Inactive writer' USING ERRCODE='25006';
END
$$;
REVOKE ALL ON FUNCTION writer_guard.guard_change() FROM PUBLIC;
