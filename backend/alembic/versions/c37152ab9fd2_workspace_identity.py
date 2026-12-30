"""Individual accounts, expiring sessions and access history."""
from alembic import op

revision = "c37152ab9fd2"
down_revision = "e8f93a12b405"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE workspace_users (
            username varchar(48) PRIMARY KEY,
            password_hash text NOT NULL,
            role varchar(12) NOT NULL CHECK (role IN ('viewer','operator','admin')),
            active boolean NOT NULL DEFAULT true,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE TABLE workspace_sessions (
            digest char(64) PRIMARY KEY,
            username varchar(48) NOT NULL REFERENCES workspace_users(username) ON DELETE CASCADE,
            created_at timestamptz NOT NULL DEFAULT now(),
            expires_at timestamptz NOT NULL
        );
        CREATE INDEX workspace_session_user ON workspace_sessions(username);
        CREATE INDEX workspace_session_expiry ON workspace_sessions(expires_at);
        CREATE TABLE workspace_audit (
            id bigserial PRIMARY KEY,
            happened_at timestamptz NOT NULL DEFAULT now(),
            actor varchar(48) NOT NULL,
            action varchar(160) NOT NULL,
            subject varchar(100) NOT NULL DEFAULT '',
            outcome varchar(32) NOT NULL
        );
    """)


def downgrade():
    op.execute("DROP TABLE workspace_sessions, workspace_users, workspace_audit")
