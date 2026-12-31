-- Execute as the schema owner after migrations in a dedicated application database.
BEGIN;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO aiops_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO aiops_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO aiops_app;
REVOKE INSERT, UPDATE, DELETE ON alembic_version, workspace_identities FROM aiops_app;
REVOKE UPDATE, DELETE ON workspace_audit, incident_activity FROM aiops_app;
REVOKE TRUNCATE, TRIGGER, REFERENCES ON ALL TABLES IN SCHEMA public FROM aiops_app;
CREATE TABLE IF NOT EXISTS public.kafka_records (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    topic text NOT NULL,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz,
    handled_at timestamptz,
    CONSTRAINT kafka_payload_limit CHECK (octet_length(payload::text) <= 65536)
);
GRANT SELECT, INSERT, DELETE ON public.kafka_records TO aiops_app;
GRANT UPDATE (published_at, handled_at) ON public.kafka_records TO aiops_app;
GRANT USAGE ON SEQUENCE public.kafka_records_id_seq TO aiops_app;
CREATE INDEX IF NOT EXISTS workspace_login_denials ON workspace_audit(actor,happened_at)
 WHERE outcome='denied' AND action IN ('login','mfa.verify');
COMMIT;
