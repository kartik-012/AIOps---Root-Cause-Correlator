"""Append-only team activity with optimistic versions per incident."""

from alembic import op

revision = "f49e102ac321"
down_revision = "c37152ab9fd2"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE incident_activity (
            incident_id uuid NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
            version integer NOT NULL CHECK (version > 0),
            actor varchar(48) NOT NULL,
            kind varchar(12) NOT NULL CHECK(kind IN ('claim','assign','note','monitor','resolve','reopen')),
            phase varchar(16) NOT NULL CHECK(phase IN ('open','investigating','monitoring','resolved')),
            owner_name varchar(48),
            note varchar(1000) NOT NULL DEFAULT '',
            occurred_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (incident_id,version)
        )
    """)


def downgrade():
    op.drop_table("incident_activity")
