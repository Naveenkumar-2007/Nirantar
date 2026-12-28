import pytest
from sqlalchemy import text

from nirantar.core.demo import DemoModeViolation
from nirantar.db.session import tenant_tx
from nirantar.demo.receivable import partial_invoice
from nirantar.demo.seed import seed


@pytest.mark.integration
def test_partial_invoice_only_in_demo(app_engine, monkeypatch):
    monkeypatch.delenv("NIRANTAR_DEMO", raising=False)
    with pytest.raises(DemoModeViolation):
        partial_invoice(app_engine, "invalid")
    monkeypatch.setenv("NIRANTAR_DEMO", "1")
    tenant = seed(app_engine, 3)["tenant_id"]
    invoice = partial_invoice(app_engine, tenant)
    with tenant_tx(tenant, app_engine) as c:
        row = c.execute(
            text("SELECT amount_minor, paid_minor FROM billing.invoices WHERE invoice_id=:id"), {"id": invoice}
        ).one()
        assert row.amount_minor == 5_000_000
        assert row.paid_minor == 2_000_000
        assert row.amount_minor - row.paid_minor == 3_000_000
        c.execute(text("UPDATE core.tenants SET settings='{}' WHERE tenant_id=:t"), {"t": tenant})
    with pytest.raises(DemoModeViolation):
        partial_invoice(app_engine, tenant)
