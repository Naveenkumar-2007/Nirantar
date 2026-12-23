"""Immutable tenant settlement report snapshots."""
from alembic import op

revision = "0039"
down_revision = "0038"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE billing.settlement_snapshots (
            tenant_id text NOT NULL,
            snapshot_id text NOT NULL,
            provider text NOT NULL,
            year integer NOT NULL,
            month integer NOT NULL CHECK (month BETWEEN 1 AND 12),
            content_hash text NOT NULL,
            report jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (tenant_id, snapshot_id),
            UNIQUE (tenant_id, provider, year, month, content_hash)
        );
        ALTER TABLE billing.settlement_snapshots ENABLE ROW LEVEL SECURITY;
        ALTER TABLE billing.settlement_snapshots FORCE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation ON billing.settlement_snapshots
            USING (tenant_id = current_setting('app.tenant_id', true))
            WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
        GRANT SELECT, INSERT ON billing.settlement_snapshots TO nirantar_app;
    """)


def downgrade() -> None:
    op.execute("DROP TABLE billing.settlement_snapshots")
