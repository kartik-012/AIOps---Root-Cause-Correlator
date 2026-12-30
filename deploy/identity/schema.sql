CREATE SCHEMA identity_store;
REVOKE ALL ON SCHEMA identity_store FROM PUBLIC;
GRANT USAGE ON SCHEMA identity_store TO aiops_issuer;
CREATE TABLE identity_store.objects (
  kind text NOT NULL,
  id text NOT NULL,
  content jsonb NOT NULL,
  expires timestamptz NOT NULL,
  PRIMARY KEY(kind,id)
);
CREATE INDEX oidc_expiry ON identity_store.objects(expires);
CREATE INDEX oidc_session_uid ON identity_store.objects ((content->>'uid'));
CREATE INDEX oidc_grant ON identity_store.objects ((content->>'grantId'));
CREATE TABLE identity_store.attempts (
  account text PRIMARY KEY, last_step bigint NOT NULL DEFAULT -1,
  since timestamptz NOT NULL DEFAULT now(), hits int NOT NULL DEFAULT 0
);
GRANT SELECT, INSERT, UPDATE, DELETE ON identity_store.objects TO aiops_issuer;
GRANT SELECT, INSERT, UPDATE ON identity_store.attempts TO aiops_issuer;
