from sqlalchemy import text

from nirantar.core.ids import new_id
from nirantar.db.session import tenant_tx


def test_settlement_snapshot_hidden_from_other_tenant(app_engine):
    tenant = new_id("ten")
    other = new_id("ten")
    with tenant_tx(tenant, app_engine) as conn:
        conn.execute(text("INSERT INTO billing.settlement_snapshots "
                          "(tenant_id,snapshot_id,provider,year,month,content_hash,report) "
                          "VALUES (:t,'test-snapshot','test',2026,12,'hash','{}')"), {"t": tenant})
    with tenant_tx(other, app_engine) as conn:
        assert conn.execute(text("SELECT 1 FROM billing.settlement_snapshots "
                                 "WHERE snapshot_id='test-snapshot'")).first() is None
