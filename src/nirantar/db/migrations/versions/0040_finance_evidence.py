"""Append-only bank comparisons and authoritative refund observations."""
from alembic import op

revision = "0040"
down_revision = "0039"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE billing.bank_comparisons (
            tenant_id text NOT NULL, comparison_id text NOT NULL, snapshot_id text NOT NULL,
            actor text NOT NULL, evidence_ref text NOT NULL, request_hash text NOT NULL,
            result jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (tenant_id,comparison_id),
            FOREIGN KEY (tenant_id,snapshot_id) REFERENCES billing.settlement_snapshots,
            UNIQUE (tenant_id,snapshot_id,request_hash)
        );
        CREATE INDEX bank_comparison_history ON billing.bank_comparisons
            (tenant_id,snapshot_id,created_at DESC,comparison_id DESC);
        CREATE TABLE billing.refund_observations (
            tenant_id text NOT NULL, provider text NOT NULL, refund_id text NOT NULL,
            provider_payment_id text NOT NULL, raw_event_id text NOT NULL,
            amount_minor bigint NOT NULL CHECK (amount_minor > 0), currency text NOT NULL,
            status text NOT NULL CHECK (status IN ('pending','processed','failed')),
            observed_at timestamptz NOT NULL,
            PRIMARY KEY (tenant_id,provider,refund_id,status)
        );
        CREATE INDEX refund_payment ON billing.refund_observations (tenant_id,provider,provider_payment_id);
    """)
    for name in ("bank_comparisons", "refund_observations"):
        op.execute(f"""
            ALTER TABLE billing.{name} ENABLE ROW LEVEL SECURITY;
            ALTER TABLE billing.{name} FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_isolation ON billing.{name}
                USING (tenant_id = current_setting('app.tenant_id',true))
                WITH CHECK (tenant_id = current_setting('app.tenant_id',true));
            REVOKE ALL ON billing.{name} FROM nirantar_app;
            GRANT SELECT, INSERT ON billing.{name} TO nirantar_app;
        """)


def downgrade() -> None:
    raise RuntimeError("Preserve financial evidence. Roll back application code without dropping these tables.")
