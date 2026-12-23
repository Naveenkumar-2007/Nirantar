"""Record authenticated event ID collisions without duplicating sensitive payloads."""
from alembic import op

revision = "0042"
down_revision = "0041"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE ingest.webhook_conflicts (
            tenant_id text NOT NULL,
            raw_event_id text NOT NULL,
            original_sha256 text NOT NULL,
            conflicting_sha256 text NOT NULL,
            detected_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (tenant_id, raw_event_id, conflicting_sha256),
            FOREIGN KEY (tenant_id, raw_event_id) REFERENCES ingest.provider_events(tenant_id, raw_event_id),
            CHECK (original_sha256 <> conflicting_sha256)
        );
        CREATE INDEX webhook_conflicts_detected ON ingest.webhook_conflicts(detected_at);
        ALTER TABLE ingest.webhook_conflicts ENABLE ROW LEVEL SECURITY;
        ALTER TABLE ingest.webhook_conflicts FORCE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation ON ingest.webhook_conflicts
            USING (tenant_id=current_setting('app.tenant_id',true))
            WITH CHECK (tenant_id=current_setting('app.tenant_id',true));
        REVOKE ALL ON ingest.webhook_conflicts FROM nirantar_app;
        GRANT SELECT, INSERT ON ingest.webhook_conflicts TO nirantar_app;
    """)


def downgrade() -> None:
    raise RuntimeError("Retain webhook conflict evidence when rolling back application code")
