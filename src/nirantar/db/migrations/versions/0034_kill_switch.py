"""The kill switch (NIR-GOV-KILL-SWITCH-001): a versioned `automation` settings namespace per business.

Revision ID: 0034
"""

from __future__ import annotations

from alembic import op

revision = "0034"
down_revision = "0033"
branch_labels = None
depends_on = None

BEFORE = "'channels','strategy','effects','experiments','policy','retention','operations'"


def upgrade() -> None:
    op.execute(f"""
        ALTER TABLE config.settings_versions DROP CONSTRAINT settings_versions_namespace_check;
        ALTER TABLE config.settings_versions ADD CONSTRAINT settings_versions_namespace_check
          CHECK (namespace IN ({BEFORE},'automation'));
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM config.settings_versions WHERE namespace = 'automation';
    """)
    op.execute(f"""
        ALTER TABLE config.settings_versions DROP CONSTRAINT settings_versions_namespace_check;
        ALTER TABLE config.settings_versions ADD CONSTRAINT settings_versions_namespace_check
          CHECK (namespace IN ({BEFORE}));
    """)
