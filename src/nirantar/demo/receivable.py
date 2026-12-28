"""Optional demo-only partial invoice produced by the ordinary allocation and ledger paths."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import Engine, text

from nirantar.core.demo import DemoModeViolation, assert_safe, is_demo
from nirantar.core.money import Money
from nirantar.db.session import tenant_tx
from nirantar.payments.domain import PaymentStatus, ProviderPayment
from nirantar.payments.providers.mock import MockProvider
from nirantar.receivables.service import apply_payment, create_invoice


def partial_invoice(engine: Engine, tenant: str) -> str:
    assert_safe()
    if not is_demo():
        raise DemoModeViolation("requires isolated demo mode")
    now = datetime.now(UTC)
    with tenant_tx(tenant, engine) as c:
        if not c.scalar(text("SELECT settings->>'demo'='true' FROM core.tenants WHERE tenant_id=:t"), {"t": tenant}):
            raise DemoModeViolation("requires demo tenant")
        customer: str = c.execute(
            text("SELECT customer_id FROM billing.customers ORDER BY customer_id LIMIT 1")
        ).scalar_one()
        invoice = create_invoice(
            c,
            tenant,
            customer_id=customer,
            number="SIM-50000",
            amount=Money.of("50000"),
            issued_on=now.date() - timedelta(days=32),
            due_on=now.date() - timedelta(days=2),
            description="Sample annual supply contract",
            actor="demo",
            now=now - timedelta(days=32),
        )
        provider = MockProvider()
        payment = ProviderPayment(
            "mock", "pay_sample_partial", Money.of("20000"), PaymentStatus.CAPTURED, "upi", None, None, now
        )
        provider.payments[payment.provider_payment_id] = payment
        apply_payment(c, tenant, provider, invoice, payment, now)
        return invoice
