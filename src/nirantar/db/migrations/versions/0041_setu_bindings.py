"""Short-lived encrypted Setu consent and session bindings."""
from alembic import op

revision = "0041"
down_revision = "0040"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE billing.setu_bindings (
            tenant_id text NOT NULL REFERENCES core.tenants(tenant_id),
            binding_hash text NOT NULL,
            consent_hash text NOT NULL,
            kind text NOT NULL CHECK (kind IN ('consent','session')),
            ciphertext bytea NOT NULL,
            expires_at timestamptz NOT NULL,
            PRIMARY KEY (tenant_id, binding_hash)
        );
        CREATE INDEX setu_expiry ON billing.setu_bindings(tenant_id,expires_at);
        CREATE INDEX setu_revocation ON billing.setu_bindings(tenant_id,consent_hash);
        ALTER TABLE billing.setu_bindings ENABLE ROW LEVEL SECURITY;
        ALTER TABLE billing.setu_bindings FORCE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation ON billing.setu_bindings
          USING (tenant_id=current_setting('app.tenant_id',true))
          WITH CHECK (tenant_id=current_setting('app.tenant_id',true));
        REVOKE ALL ON billing.setu_bindings FROM nirantar_app;
        GRANT SELECT, INSERT, DELETE ON billing.setu_bindings TO nirantar_app;
    """)


def downgrade() -> None:
    raise RuntimeError("Preserve consent controls. Roll back application code without dropping bindings.")
