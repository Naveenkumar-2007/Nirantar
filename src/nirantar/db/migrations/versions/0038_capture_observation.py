"""Record when a captured payment was first observed, independently of creation."""
from alembic import op

revision = "0038"
down_revision = "0037"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE billing.payments ADD COLUMN capture_observed_at timestamptz")


def downgrade() -> None:
    op.execute("ALTER TABLE billing.payments DROP COLUMN capture_observed_at")
