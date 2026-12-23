from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import text

from nirantar.billing.service import create_tenant
from nirantar.core.ids import new_id
from nirantar.db.session import tenant_tx
from nirantar.payments.setu_store import put
from scripts.ops.setu_retention import cleanup


@pytest.mark.integration
def test_cleanup_suspended_merchant_is_scoped_and_idempotent(app_engine, owner_engine):
    t, other = new_id("ten"), new_id("ten")
    now = datetime.now(UTC)
    for tenant in (t, other):
        with tenant_tx(tenant, app_engine) as c:
            create_tenant(c, tenant, "Retention", {"synthetic": True})
            for hours in (-1, 1):
                put(c, tenant, "fixture", "https://example.setu.co/v2/", uuid4(), now + timedelta(hours=hours), {})
    with tenant_tx(t, owner_engine) as c:
        c.execute(text("UPDATE core.tenants SET status='suspended' WHERE tenant_id=:t"), {"t": t})
    assert cleanup(app_engine, t) == 1
    assert cleanup(app_engine, t, apply=True) == 1
    assert cleanup(app_engine, t, apply=True) == 0
    assert cleanup(app_engine, other) == 1
    with tenant_tx(t, app_engine) as c:
        assert c.scalar(text("SELECT count(*) FROM billing.setu_bindings")) == 1
        assert c.scalar(text("SELECT count(*) FROM audit.records WHERE action='bank.bindings.expired'")) == 1
