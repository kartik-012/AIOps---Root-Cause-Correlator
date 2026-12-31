-- Fresh dedicated archive database only, after Alembic and recovery-grants.sql.
-- Provision a separate login aiops_sync without membership in any other role.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
CREATE TABLE recovery.snapshot (
    singleton boolean PRIMARY KEY CHECK(singleton),
    captured_at timestamptz NOT NULL,
    incident_count integer NOT NULL CHECK (incident_count >= 0)
);
GRANT USAGE ON SCHEMA public,recovery TO aiops_sync;
GRANT SELECT, INSERT, DELETE ON public.services,public.service_dependencies,public.incidents,
 public.incident_affected_services,public.anomalies,public.deployment_events,public.incident_activity TO aiops_sync;
GRANT SELECT ON public.alembic_version TO aiops_sync;
GRANT SELECT, INSERT, UPDATE ON recovery.snapshot TO aiops_sync;
GRANT SELECT ON recovery.snapshot TO aiops_recovery;

-- Owner enrolls recovery viewers explicitly. The publisher may only report current eligibility.
CREATE TABLE recovery.eligible (username varchar(48) PRIMARY KEY, issuer varchar(500), subject varchar(255));
GRANT SELECT, INSERT, DELETE ON recovery.eligible TO aiops_sync;
CREATE OR REPLACE VIEW recovery.workspace_users WITH (security_barrier=true) AS
 SELECT u.username, 'viewer'::text AS role,u.active,u.local_until,NULL::text AS totp_secret
 FROM public.workspace_users u
 JOIN public.workspace_identities i USING(username)
 JOIN recovery.eligible e USING(username,issuer,subject)
 WHERE u.active AND u.role='viewer' AND u.local_until IS NULL
 AND EXISTS (SELECT 1 FROM recovery.snapshot WHERE captured_at > now() - interval '24 hours');
