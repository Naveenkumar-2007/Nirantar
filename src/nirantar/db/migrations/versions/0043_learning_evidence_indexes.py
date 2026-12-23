"""Support tenant-scoped debit proof and latest non-deferred exposure lookups."""
from alembic import op

revision = "0043"
down_revision = "0042"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE INDEX payments_debit_evidence_idx ON billing.payments (tenant_id, debit_id)
            WHERE debit_id IS NOT NULL;
        CREATE INDEX exposures_latest_contact_idx ON experiments.exposures
            (tenant_id, experiment_id, customer_id, exposed_at DESC)
            WHERE arm <> 'deferred';
    """)


def downgrade() -> None:
    op.execute("""
        DROP INDEX experiments.exposures_latest_contact_idx;
        DROP INDEX billing.payments_debit_evidence_idx;
    """)
