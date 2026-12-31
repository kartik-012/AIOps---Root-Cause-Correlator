-- Run once as owner after creating a dedicated ordinary aiops_recovery login.
CREATE SCHEMA recovery;
REVOKE ALL ON SCHEMA recovery FROM PUBLIC;
GRANT USAGE ON SCHEMA recovery, public TO aiops_recovery;
GRANT SELECT ON public.incidents, public.anomalies, public.services, public.service_dependencies,
 public.incident_affected_services, public.incident_activity, public.deployment_events, public.alembic_version TO aiops_recovery;
CREATE VIEW recovery.workspace_users WITH (security_barrier=true) AS
 SELECT username, 'viewer'::text AS role, active, local_until, NULL::text AS totp_secret
 FROM public.workspace_users WHERE active AND role='viewer' AND local_until IS NULL;
CREATE VIEW recovery.workspace_identities WITH (security_barrier=true) AS
 SELECT i.issuer, i.subject, i.username FROM public.workspace_identities i JOIN recovery.workspace_users USING(username);
CREATE TABLE recovery.workspace_sessions (
 digest char(64) PRIMARY KEY, username varchar(48) NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
 expires_at timestamptz NOT NULL, auth_method text NOT NULL CHECK(auth_method='sso')
);
CREATE TABLE recovery.workspace_flows (digest char(64) PRIMARY KEY, expires_at timestamptz NOT NULL);
CREATE TABLE recovery.workspace_audit (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, happened_at timestamptz NOT NULL DEFAULT now(),
 actor varchar(48) NOT NULL, action varchar(160) NOT NULL, subject varchar(100) NOT NULL, outcome varchar(32) NOT NULL
);
GRANT SELECT ON recovery.workspace_users, recovery.workspace_identities TO aiops_recovery;
GRANT SELECT, INSERT, DELETE ON recovery.workspace_flows, recovery.workspace_sessions TO aiops_recovery;
GRANT INSERT ON recovery.workspace_audit TO aiops_recovery;
ALTER ROLE aiops_recovery SET search_path TO recovery, public;
