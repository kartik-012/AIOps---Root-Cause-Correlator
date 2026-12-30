-- Execute as the schema owner after migrations in a dedicated application database.
BEGIN;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO aiops_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO aiops_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO aiops_app;
REVOKE INSERT, UPDATE, DELETE ON alembic_version, workspace_identities FROM aiops_app;
REVOKE UPDATE, DELETE ON workspace_audit, incident_activity FROM aiops_app;
REVOKE TRUNCATE, TRIGGER, REFERENCES ON ALL TABLES IN SCHEMA public FROM aiops_app;
COMMIT;
