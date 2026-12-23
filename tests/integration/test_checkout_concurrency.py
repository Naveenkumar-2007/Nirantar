from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from nirantar.billing.service import create_tenant
from nirantar.checkout.service import CheckoutCustomer, CheckoutError, CheckoutEvent, record_event
from nirantar.core.ids import new_id
from nirantar.core.money import Money
from nirantar.db.session import tenant_tx


def test_concurrent_carts_share_one_customer_and_do_not_reuse_event_ids(app_engine):
    tenant = new_id("ten")
    with tenant_tx(tenant, app_engine) as c:
        create_tenant(c, tenant, "Synthetic concurrency check", {"synthetic": True})
    start = Barrier(4)
    now = datetime.now(UTC)

    def submit(i):
        with tenant_tx(tenant, app_engine) as c:
            start.wait(timeout=10)
            ev = CheckoutEvent(f"ev{i}", "initiated", f"cart{i}", now, Money.of("50"),
                               customer=CheckoutCustomer("same", "Synthetic"))
            return record_event(c, tenant, ev, now)

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(submit, [1, 1, 2, 3]))
    assert sum(r["duplicate"] for r in results) == 1
    with tenant_tx(tenant, app_engine) as c:
        assert c.execute(text("SELECT count(*) FROM billing.customers")).scalar_one() == 1
        assert c.execute(text("SELECT count(*) FROM billing.checkout_sessions")).scalar_one() == 3
        with pytest.raises(CheckoutError):
            record_event(c, tenant, CheckoutEvent("ev1", "initiated", "cart2", now, Money.of("50")), now)
        with pytest.raises(CheckoutError, match="conflicting"):
            record_event(c, tenant, CheckoutEvent("ev1", "paid", "cart1", now, Money.of("50")), now)


def test_outbox_collision_rolls_back_checkout_and_retry_is_safe(app_engine, monkeypatch):
    from nirantar.checkout import service

    tenant, now = new_id("ten"), datetime.now(UTC)
    original = service.make_event
    first = CheckoutEvent("start", "initiated", "cart", now, Money.of("50"),
                          customer=CheckoutCustomer("existing", "Shopper", consents={"whatsapp": False}))
    failure = CheckoutEvent("failed", "payment_failed", "cart", now, failure_code="bank_technical_error")
    with tenant_tx(tenant, app_engine) as c:
        create_tenant(c, tenant, "Checkout rollback", {"synthetic": True})
        record_event(c, tenant, first, now)
        event_id = c.execute(text("SELECT event_id FROM events.outbox WHERE event_type='checkout.updated'")).scalar_one()

    def collision(**kwargs):
        return original(**kwargs).model_copy(update={"event_id": event_id})

    with monkeypatch.context() as patch:
        patch.setattr(service, "make_event", collision)
        with pytest.raises(IntegrityError), tenant_tx(tenant, app_engine) as c:
            record_event(c, tenant, failure, now)
    with tenant_tx(tenant, app_engine) as c:
        assert c.execute(text("SELECT attempts FROM billing.checkout_sessions")).scalar_one() == 0
        assert c.execute(text("SELECT count(*) FROM ops.checkout_events")).scalar_one() == 1
        assert not record_event(c, tenant, failure, now)["duplicate"]
        assert record_event(c, tenant, failure, now)["duplicate"]
        assert c.execute(text("SELECT attempts FROM billing.checkout_sessions")).scalar_one() == 1
        assert c.execute(text("SELECT count(*) FROM events.outbox WHERE event_type='checkout.updated'")).scalar_one() == 2
        other = CheckoutEvent("next", "initiated", "other", now, Money.of("50"),
                              customer=CheckoutCustomer("existing", "Shopper", consents={"whatsapp": True}))
        record_event(c, tenant, other, now)
        assert c.execute(text("SELECT consents FROM billing.customers")).scalar_one()["whatsapp"] is False


def test_checkout_verification_precedes_payment_write(app_engine):
    from dataclasses import replace
    from types import SimpleNamespace

    from nirantar.checkout.service import apply_provider_payment
    from nirantar.payments.domain import PaymentStatus, ProviderPayment, ProviderUnavailable

    tenant, now = new_id("ten"), datetime.now(UTC)
    p = ProviderPayment("mock", "pay1", Money.of("50"), PaymentStatus.CAPTURED, "upi", None, None, now)
    provider = SimpleNamespace(name="mock", fetch_payment=lambda _: replace(p, status=PaymentStatus.REFUNDED))
    with tenant_tx(tenant, app_engine) as c:
        create_tenant(c, tenant, "Checkout verification", {"synthetic": True})
        ev = CheckoutEvent("ev", "initiated", "cart", now, p.amount, customer=CheckoutCustomer("ref", "Test"))
        sid = record_event(c, tenant, ev, now)["session_id"]
        assert not apply_provider_payment(c, tenant, provider, sid, "original", p, now)["applied"]
        assert not apply_provider_payment(c, tenant, provider, sid, "original", replace(p, amount=Money.of("1")),
                                          now)["applied"]

        def offline(_):
            raise ProviderUnavailable("offline")

        provider.fetch_payment = offline
        with pytest.raises(ProviderUnavailable):
            apply_provider_payment(c, tenant, provider, sid, "original", p, now)
        assert c.scalar(text("SELECT count(*) FROM billing.payments")) == 0
        provider.fetch_payment = lambda _: p
        assert apply_provider_payment(c, tenant, provider, sid, "original", p, now)["applied"]
        failed = replace(p, status=PaymentStatus.FAILED)
        assert not apply_provider_payment(c, tenant, provider, sid, "original", failed, now)["applied"]
        assert c.scalar(text("SELECT status FROM billing.payments")) == "captured"
