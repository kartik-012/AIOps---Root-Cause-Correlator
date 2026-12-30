"""Shared remediation state and transient events for application replicas."""

from alembic import op

revision = "cc712e0e621f"
down_revision = "ba104c8d3069"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
    CREATE TABLE workspace_actions (
      id text PRIMARY KEY, payload jsonb NOT NULL, version bigint NOT NULL DEFAULT 1,
      expires_at timestamptz NOT NULL DEFAULT now()+interval '24 hours'
    );
    CREATE INDEX workspace_actions_expiry ON workspace_actions(expires_at);
    CREATE TABLE workspace_events (
      id bigserial PRIMARY KEY, source text NOT NULL, payload jsonb NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE INDEX workspace_events_age ON workspace_events(created_at);
    CREATE TABLE workspace_limits (
      bucket text PRIMARY KEY, hits integer NOT NULL, expires_at timestamptz NOT NULL
    );
    CREATE INDEX workspace_limits_expiry ON workspace_limits(expires_at);
    ALTER TABLE workspace_users ADD COLUMN local_until timestamptz;
    """)


def downgrade():
    op.execute("""
    UPDATE workspace_users SET active=false WHERE local_until IS NOT NULL;
    ALTER TABLE workspace_users DROP COLUMN local_until;
    DROP TABLE workspace_actions,workspace_events,workspace_limits;
    """)
