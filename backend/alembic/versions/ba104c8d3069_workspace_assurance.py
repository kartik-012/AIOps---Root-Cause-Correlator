"""Second factors, pre-provisioned SSO mappings and single-use browser state."""
from alembic import op

revision = "ba104c8d3069"
down_revision = "f49e102ac321"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE workspace_users ADD COLUMN totp_secret text, ADD COLUMN last_step bigint;
        ALTER TABLE workspace_sessions ADD COLUMN auth_method text NOT NULL DEFAULT 'password'
          CHECK(auth_method IN ('password','totp','recovery','sso'));
        CREATE TABLE workspace_recovery (
          username varchar(48) NOT NULL REFERENCES workspace_users ON DELETE CASCADE,
          digest char(64) NOT NULL, PRIMARY KEY(username,digest)
        );
        CREATE TABLE workspace_identities (
          issuer varchar(500) NOT NULL, subject varchar(255) NOT NULL,
          username varchar(48) NOT NULL UNIQUE REFERENCES workspace_users ON DELETE CASCADE,
          PRIMARY KEY(issuer,subject)
        );
        CREATE TABLE workspace_flows (digest char(64) PRIMARY KEY, expires_at timestamptz NOT NULL);
        CREATE INDEX workspace_flow_expiry ON workspace_flows(expires_at);
        CREATE INDEX incidents_recent ON incidents(timestamp_start DESC);
    """)


def downgrade():
    op.execute("""
        DROP INDEX incidents_recent;
        DROP TABLE workspace_flows, workspace_recovery, workspace_identities;
        ALTER TABLE workspace_sessions DROP COLUMN auth_method;
        ALTER TABLE workspace_users DROP COLUMN totp_secret, DROP COLUMN last_step;
    """)
