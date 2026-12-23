"""SMS over India's DLT (ADR-0036): the deployment's registered SMS templates.

config.sms_templates  per registry key + language: the DLT template id and the exact registered text (variables as
                      {#var#}). An SMS is sent only if its text matches the registered pattern — otherwise the
                      operator's DLT scrubber drops it silently, which for a legally required pre-debit notice is
                      worse than failing loudly.

Revision ID: 0037
"""

from __future__ import annotations

from alembic import op

revision = "0037"
down_revision = "0036"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE config.sms_templates (
          template_key     text NOT NULL,             -- registry key, e.g. sms.predebit_notice
          language         text NOT NULL,             -- en | hi | te
          dlt_template_id  text NOT NULL,             -- the 19-digit id the DLT portal issued
          registered_text  text NOT NULL,             -- exactly as registered, variables as {#var#}
          sms_type         text NOT NULL DEFAULT 'transactional' CHECK (sms_type IN ('transactional','service',
                                                                                      'promotional')),
          active           boolean NOT NULL DEFAULT true,
          created_at       timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (template_key, language)
        );
        GRANT SELECT ON config.sms_templates TO nirantar_app;
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS config.sms_templates")
