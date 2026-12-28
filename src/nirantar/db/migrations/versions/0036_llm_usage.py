"""LLM gateway v2 (ADR-0033): every model call a business's AI makes, its tokens and estimated cost; the `ai`
settings namespace (monthly budget, per-minute limit).

ai.llm_calls  one row per provider attempt (a retried call is two rows: both cost money). Inputs and outputs are
              stored as hashes only — never the prompt or the customer's words.

Revision ID: 0036
"""

from __future__ import annotations

from alembic import op

revision = "0036"
down_revision = "0035"
branch_labels = None
depends_on = None

CURRENT = "current_setting('app.tenant_id', true)"
BEFORE = "'channels','strategy','effects','experiments','policy','retention','operations','automation'"


def upgrade() -> None:
    op.execute(f"""
        CREATE TABLE ai.llm_calls (
          tenant_id          text NOT NULL,
          call_id            text NOT NULL,
          task               text NOT NULL,
          provider           text NOT NULL,
          model              text NOT NULL,
          ok                 boolean NOT NULL,
          error              text,
          latency_ms         integer NOT NULL,
          prompt_tokens      integer,
          completion_tokens  integer,
          cost_usd_micro     bigint NOT NULL DEFAULT 0,   -- estimate from the routing price table, 1e-6 USD
          input_sha256       text NOT NULL,
          output_sha256      text,
          guard              jsonb NOT NULL DEFAULT '{{}}'::jsonb,
          created_at         timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (tenant_id, call_id)
        );
        CREATE INDEX llm_calls_recent_idx ON ai.llm_calls (tenant_id, created_at DESC);
        ALTER TABLE ai.llm_calls ENABLE ROW LEVEL SECURITY;
        ALTER TABLE ai.llm_calls FORCE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation ON ai.llm_calls USING (tenant_id = {CURRENT})
          WITH CHECK (tenant_id = {CURRENT});
        GRANT SELECT, INSERT ON ai.llm_calls TO nirantar_app;

        ALTER TABLE config.settings_versions DROP CONSTRAINT settings_versions_namespace_check;
        ALTER TABLE config.settings_versions ADD CONSTRAINT settings_versions_namespace_check
          CHECK (namespace IN ({BEFORE},'ai'));
    """)


def downgrade() -> None:
    op.execute("""
        DROP TABLE IF EXISTS ai.llm_calls;
        DELETE FROM config.settings_versions WHERE namespace = 'ai';
    """)
    op.execute(f"""
        ALTER TABLE config.settings_versions DROP CONSTRAINT settings_versions_namespace_check;
        ALTER TABLE config.settings_versions ADD CONSTRAINT settings_versions_namespace_check
          CHECK (namespace IN ({BEFORE}));
    """)
