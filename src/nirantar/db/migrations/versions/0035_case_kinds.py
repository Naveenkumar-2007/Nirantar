"""Case kinds for checkout escalations (ADR-0028) and double-payment refunds (ADR-0031).

Revision ID: 0035
"""

from __future__ import annotations

from alembic import op

revision = "0035"
down_revision = "0034"
branch_labels = None
depends_on = None

BEFORE = "'debit_cycle','collections','dispute','revival','mandate'"


def upgrade() -> None:
    op.execute(f"""
        ALTER TABLE ops.cases DROP CONSTRAINT cases_kind_check;
        ALTER TABLE ops.cases ADD CONSTRAINT cases_kind_check CHECK (kind IN ({BEFORE},'checkout','overpayment'));
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM ops.cases WHERE kind IN ('checkout','overpayment');
    """)
    op.execute(f"""
        ALTER TABLE ops.cases DROP CONSTRAINT cases_kind_check;
        ALTER TABLE ops.cases ADD CONSTRAINT cases_kind_check CHECK (kind IN ({BEFORE}));
    """)
