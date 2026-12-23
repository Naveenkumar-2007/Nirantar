"""Phase 6: webhook ingress → processing → verifier → ledger, plus reconciliation and failure paths."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import Engine, text

from nirantar.billing.service import (
    NewCustomer,
    connect_provider,
    create_customer,
    create_subscription,
    create_tenant,
    mark_attempting,
    schedule_debit,
)
from nirantar.core.crypto import CryptoError, decrypt
from nirantar.core.ids import new_id
from nirantar.core.money import Money
from nirantar.db.session import tenant_tx
from nirantar.db.stores import SqlLedgerStore
from nirantar.ledger import Ledger
from nirantar.payments.domain import LinkRequest, PaymentStatus, ProviderPayment, ProviderUnavailable
from nirantar.payments.ingress import ingest_webhook
from nirantar.payments.processing import MAX_ATTEMPTS, apply_payment, process_raw_event
from nirantar.payments.providers.mock import MockProvider
from nirantar.payments.reconciliation import reconcile_window
from nirantar.verifier.payments import RECEIVABLE, clearing_account

pytestmark = pytest.mark.integration
NOW = datetime(2026, 9, 28, 10, tzinfo=UTC)


def test_sweep_routes_each_account_and_survives_one_unavailable_provider(app_engine, world):
    from types import SimpleNamespace

    from nirantar.payments.domain import ProviderRejected
    from nirantar.payments.providers.resolver import ProviderResolver
    from nirantar.workflows.platform_activities import PlatformActivities, PlatformDeps

    t, mock = world["tenant"], world["mock"]
    payment = mock.charge(world["provider_sub"], succeed=True)
    h, b = mock.webhook_for("payment.captured", "payment", mock.payment_entity(payment))
    raw = ingest_webhook(app_engine, mock, t, h, b).raw_event_id
    with tenant_tx(t, app_engine) as c:
        connect_provider(c, t, "cashfree", "test", "literal:unconfigured", "literal:unused")
        c.execute(text("UPDATE ingest.provider_events SET received_at=now()-interval '30 minutes' "
                       "WHERE raw_event_id=:r"), {"r": raw})
    with pytest.raises(ProviderRejected):
        process_raw_event(app_engine, SimpleNamespace(name="cashfree"), t, raw)
    resolver = ProviderResolver(app_engine, injected={"mock": mock})
    activity = PlatformActivities(PlatformDeps(app_engine, resolver))
    result = activity.sweep_reconcile_tenant({"tenant_id": t, "stale_minutes": 60})
    assert result["events_reprocessed"] == 1 and result["error"]
    assert _debit_status(app_engine, t, world["debit"]) == "succeeded"


def test_second_read_outage_rolls_back_capture_before_retry(app_engine, world, monkeypatch):
    from nirantar.payments.domain import ProviderUnavailable

    t, mock = world["tenant"], world["mock"]
    p = mock.charge(world["provider_sub"], succeed=True)
    headers, body = mock.webhook_for("payment.captured", "payment", mock.payment_entity(p))
    raw = ingest_webhook(app_engine, mock, t, headers, body)
    original = mock.fetch_payment
    calls = 0

    def flaky(pid):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise ProviderUnavailable("transient")
        return original(pid)

    monkeypatch.setattr(mock, "fetch_payment", flaky)
    assert process_raw_event(app_engine, mock, t, raw.raw_event_id).status == "retry"
    with tenant_tx(t, app_engine) as c:
        assert not c.execute(text("SELECT 1 FROM billing.payments")).first()
    assert process_raw_event(app_engine, mock, t, raw.raw_event_id).status == "processed"
    assert _debit_status(app_engine, t, world["debit"]) == "succeeded"


def test_terminal_dispute_replay_and_conflict(app_engine, world):
    from dataclasses import replace

    from nirantar.payments.domain import ProviderRejected
    from nirantar.payments.processing import apply_dispute

    t, mock = world["tenant"], world["mock"]
    p = mock.charge(world["provider_sub"], succeed=True)
    d = mock.open_dispute(p.provider_payment_id)
    key = d.provider_dispute_id
    with tenant_tx(t, app_engine) as c:
        def apply():
            return apply_dispute(c, t, mock, key, NOW, None, None)

        assert apply().event_type == "dispute.opened"
        mock.disputes[key] = replace(d, status="lost")
        assert apply().event_type == "dispute.updated"
        mock.disputes[key] = d
        assert apply().event_type is None
        for changed in (replace(d, status="won"), replace(d, amount=Money.of("1"))):
            mock.disputes[key] = changed
            with pytest.raises(ProviderRejected):
                apply()
        assert c.scalar(text("SELECT status FROM billing.disputes")) == "lost"


def test_webhook_rejects_wrong_authoritative_id(app_engine, world):
    from dataclasses import replace

    t, mock = world["tenant"], world["mock"]
    p = mock.charge(world["provider_sub"], succeed=True)
    headers, body = mock.webhook_for("payment.captured", "payment", mock.payment_entity(p))
    raw = ingest_webhook(app_engine, mock, t, headers, body)
    mock.payments[p.provider_payment_id] = replace(p, provider_payment_id="different")
    assert process_raw_event(app_engine, mock, t, raw.raw_event_id).status == "dead"
    with tenant_tx(t, app_engine) as c:
        assert not c.execute(text("SELECT 1 FROM billing.payments")).first()


def test_invoice_transition_identity_partial_and_excess(app_engine, world):
    from dataclasses import replace

    from nirantar.payments.domain import ProviderRejected
    from nirantar.receivables.service import allocate, create_invoice
    from nirantar.verifier.payments import verify_capture

    t, mock = world["tenant"], world["mock"]
    with tenant_tx(t, app_engine) as c:
        def invoice(number, customer):
            return create_invoice(c, t, customer_id=customer, number=number, amount=Money.of("100"),
                                  issued_on=NOW.date(), due_on=NOW.date(), description=None, actor="test", now=NOW)

        first = invoice("one", world["customer"])
        other = invoice("other", create_customer(c, t, NewCustomer("other", "Other", None, None, "en")))
        p = ProviderPayment("mock", "pay_one", Money.of("40"), PaymentStatus.CAPTURED, "upi", None, None, NOW)
        mock.payments["pay_one"] = replace(p, provider_payment_id="pay_wrong")
        assert verify_capture(mock, "pay_one", p.amount).reason == "identity_mismatch"
        with pytest.raises(ProviderRejected):
            allocate(c, t, mock, [first], p, NOW)
        mock.payments["pay_one"] = p
        for ids in ([first, first], [first, other], [first, "missing"]):
            with pytest.raises(ProviderRejected):
                allocate(c, t, mock, ids, p, NOW)
        assert not allocate(c, t, mock, [first], replace(p, status=PaymentStatus.AUTHORIZED), NOW)["applied"]
        assert allocate(c, t, mock, [first], p, NOW)["status"] == "partially_paid"
        assert not allocate(c, t, mock, [first], p, NOW)["applied"]
        second = replace(p, provider_payment_id="pay_two", amount=Money.of("70"))
        mock.payments["pay_two"] = second
        result = allocate(c, t, mock, [first], second, NOW)
        assert result["status"] == "paid" and result["overpaid_minor"] == 1000
        assert Ledger(SqlLedgerStore(c)).balance(t, "liability:unallocated_receipts") == Money.of("10")
        from nirantar.ops.watchdog import CHECKS

        check = next(x for x in CHECKS if x.name == "unallocated_invoice_receipts")
        assert check.red(c.scalar(text(check.sql)))


def test_refund_requires_provider_truth_and_deduplicates(app_engine: Engine, world: dict[str, object]) -> None:
    from dataclasses import replace

    provider = world["mock"]
    assert isinstance(provider, MockProvider)
    t = str(world["tenant"])
    payment = provider.charge(str(world["provider_sub"]), succeed=True)
    pid = payment.provider_payment_id
    with tenant_tx(t, app_engine) as c:
        apply_payment(c, t, provider, payment, NOW, None, None)
    refund = provider.create_refund(pid, Money.of("22"), "test-idempotency")

    def receive(name: str, payment_id: str = pid) -> str:
        headers, raw = provider.webhook_for(name, "refund", {"id": refund.refund_id, "payment_id": payment_id,
                                                             "amount": 9999999})
        return str(ingest_webhook(app_engine, provider, t, headers, raw).raw_event_id)

    rid = receive("refund.processed")
    assert process_raw_event(app_engine, provider, t, rid).status == "retry"
    provider.payments[pid] = replace(payment, status=PaymentStatus.PARTIALLY_REFUNDED)
    assert process_raw_event(app_engine, provider, t, rid).event_type == "payment.refund_processed"
    assert process_raw_event(app_engine, provider, t, receive("refund.created")).event_type is None
    assert process_raw_event(app_engine, provider, t, receive("refund.failed", "wrong")).status == "dead"
    with tenant_tx(t, app_engine) as c:
        row = c.execute(text("SELECT amount_minor,status FROM billing.refund_observations")).one()
        assert tuple(row) == (2200, "processed")
        assert c.execute(text("SELECT status FROM billing.payments")).scalar_one() == "partially_refunded"
    with tenant_tx(new_id("ten"), app_engine) as c:
        assert c.execute(text("SELECT count(*) FROM billing.refund_observations")).scalar_one() == 0


@pytest.fixture
def world(app_engine: Engine) -> dict[str, object]:
    mock = MockProvider(webhook_secret="whsec_local")
    tenant = new_id("ten")
    with tenant_tx(tenant, app_engine) as c:
        create_tenant(c, tenant, "Chai Club (D2C subscriptions)")
        connect_provider(c, tenant, "mock", "test", "literal:unused", "literal:whsec_local")
        cust = create_customer(c, tenant, NewCustomer("ext-1", "Priya", "+919876543210", "priya@example.com",
                                                      preferred_language="te"))
        provider_sub = mock.add_subscription(cust, Money.of("999"))
        sub = create_subscription(c, tenant, cust, "mock", provider_sub, Money.of("999"),
                                  next_charge_on=date(2026, 10, 5))
        debit = schedule_debit(c, tenant, sub, date(2026, 10, 5), NOW)
        mark_attempting(c, tenant, debit)
    return {"mock": mock, "tenant": tenant, "customer": cust, "provider_sub": provider_sub, "debit": debit}


def _debit_status(engine: Engine, tenant: str, debit: str) -> str:
    with tenant_tx(tenant, engine) as c:
        return str(c.execute(text("SELECT status FROM billing.debits WHERE debit_id=:d"), {"d": debit}).scalar_one())


def test_pii_is_encrypted_at_rest_and_bound_to_tenant(app_engine: Engine, world: dict[str, object]) -> None:
    tenant = str(world["tenant"])
    with tenant_tx(tenant, app_engine) as c:
        blob = c.execute(text("SELECT phone_enc FROM billing.customers WHERE customer_id=:c"),
                         {"c": world["customer"]}).scalar_one()
    assert b"9876543210" not in bytes(blob)
    assert decrypt(bytes(blob), tenant) == "+919876543210"
    with pytest.raises(CryptoError):
        decrypt(bytes(blob), "ten_someoneelse")


def test_failed_charge_then_recovery_link_settles_ledger(app_engine: Engine, world: dict[str, object]) -> None:
    mock: MockProvider = world["mock"]  # type: ignore[assignment]
    tenant, debit = str(world["tenant"]), str(world["debit"])

    # 1. Mandate debit fails at the provider; webhook arrives.
    failed = mock.charge(str(world["provider_sub"]), succeed=False, error_code="BAD_REQUEST_ERROR", at=NOW)
    headers, body = mock.webhook_for("payment.failed", "payment", MockProvider.payment_entity(failed), at=NOW)
    res = ingest_webhook(app_engine, mock, tenant, headers, body)
    assert res.status_code == 200 and res.raw_event_id
    # duplicate delivery is acknowledged but not stored twice
    assert ingest_webhook(app_engine, mock, tenant, headers, body).duplicate
    out = process_raw_event(app_engine, mock, tenant, res.raw_event_id)
    assert (out.event_type, out.debit_id) == ("payment.failed", debit)
    assert _debit_status(app_engine, tenant, debit) == "failed"
    assert process_raw_event(app_engine, mock, tenant, res.raw_event_id).status == "skipped"  # idempotent

    # 2. Recovery via payment link (reference ties it to the debit), customer pays.
    link = mock.create_payment_link(LinkRequest(Money.of("999"), f"{debit}.1", "Renewal", "Priya", None, None))
    paid = mock.pay_link(link.link_id, at=NOW + timedelta(days=2))
    headers, body = mock.webhook_for("payment.captured", "payment", MockProvider.payment_entity(paid))
    res2 = ingest_webhook(app_engine, mock, tenant, headers, body)
    out2 = process_raw_event(app_engine, mock, tenant, str(res2.raw_event_id))
    assert out2.event_type == "payment.captured" and out2.detail == "settled"
    assert _debit_status(app_engine, tenant, debit) == "succeeded"

    # 3. Ledger: receivable accrued on scheduling, cleared by the verified capture.
    with tenant_tx(tenant, app_engine) as c:
        ledger = Ledger(SqlLedgerStore(c))
        assert ledger.balance(tenant, RECEIVABLE).is_zero
        assert ledger.balance(tenant, clearing_account("mock")) == Money.of("999")
        assert ledger.trial_balance_ok(tenant)
        kinds = c.execute(text("SELECT event_type FROM events.outbox ORDER BY created_at")).scalars().all()
    assert {"subscription.debit_scheduled", "provider.webhook_received", "payment.failed",
            "payment.captured"} <= set(kinds)


def test_concurrent_replays_and_conflicting_signed_payloads(app_engine, world):
    mock, tenant = world["mock"], world["tenant"]
    payment = mock.charge(world["provider_sub"], succeed=True)
    headers, body = mock.webhook_for("payment.captured", "payment", mock.payment_entity(payment))
    other, changed = mock.webhook_for("payment.captured", "payment", {"id": "different"})
    other["x-razorpay-event-id"] = headers["x-razorpay-event-id"]
    with ThreadPoolExecutor(max_workers=8) as pool:
        deliveries = list(pool.map(lambda _: ingest_webhook(app_engine, mock, tenant, headers, body), range(24)))
        assert sum(r.duplicate for r in deliveries) == 23
        raw, = [r.raw_event_id for r in deliveries if r.raw_event_id]
        assert ingest_webhook(app_engine, mock, tenant, headers, changed).status_code == 401
        with tenant_tx(tenant, app_engine) as c:
            assert c.scalar(text("SELECT count(*) FROM ingest.webhook_conflicts")) == 0
        conflicts = [pool.submit(ingest_webhook, app_engine, mock, tenant, other, changed) for _ in range(8)]
        workers = [pool.submit(process_raw_event, app_engine, mock, tenant, raw) for _ in range(8)]
        assert all(f.result().status_code == 409 and not f.result().duplicate for f in conflicts)
        states = [f.result().status for f in workers]
        assert states.count("processed") == 1 and states.count("skipped") == 7
    with tenant_tx(tenant, app_engine) as c:
        assert c.scalar(text("SELECT count(*) FROM billing.payments")) == 1
        assert c.scalar(text("SELECT count(*) FROM events.outbox WHERE event_type='provider.webhook_received'")) == 1
        assert c.scalar(text("SELECT count(*) FROM events.outbox WHERE event_type='payment.captured'")) == 1
        assert c.execute(text("SELECT raw_event_id FROM ingest.webhook_conflicts")).scalar_one() == raw
        assert c.execute(text("SELECT body FROM ingest.provider_events")).scalar_one() == body
        ledger = Ledger(SqlLedgerStore(c))
        assert ledger.balance(tenant, clearing_account("mock")) == Money.of("999")
        assert ledger.trial_balance_ok(tenant)
    with tenant_tx(new_id("ten"), app_engine) as c:
        assert c.scalar(text("SELECT count(*) FROM ingest.webhook_conflicts")) == 0


def test_worker_refuses_damaged_read_before_provider_lookup(app_engine, world, monkeypatch):
    from nirantar.payments import processing

    mock, tenant = world["mock"], world["tenant"]
    payment = mock.charge(world["provider_sub"], succeed=True)
    headers, body = mock.webhook_for("payment.captured", "payment", mock.payment_entity(payment))
    raw = ingest_webhook(app_engine, mock, tenant, headers, body).raw_event_id
    # Simulate a damaged read without mutating the stored signed bytes.
    monkeypatch.setattr(processing, "bytes", lambda value: bytes(value) + b" ", raising=False)
    monkeypatch.setattr(mock, "fetch_payment", lambda _: pytest.fail("unexpected provider lookup"))
    assert process_raw_event(app_engine, mock, tenant, raw).status == "dead"
    with tenant_tx(tenant, app_engine) as c:
        assert c.execute(text("SELECT body FROM ingest.provider_events")).scalar_one() == body
        assert c.scalar(text("SELECT count(*) FROM billing.payments")) == 0


def test_worker_parse_failures_are_bounded_and_private(app_engine, world, monkeypatch):
    mock, tenant = world["mock"], world["tenant"]
    payment = mock.charge(world["provider_sub"], succeed=True)
    headers, body = mock.webhook_for("payment.captured", "payment", mock.payment_entity(payment))
    raw = ingest_webhook(app_engine, mock, tenant, headers, body).raw_event_id

    def unavailable(*args):
        raise ProviderUnavailable("private provider details")

    def invalid(*args):
        raise ValueError("private parser details")

    monkeypatch.setattr(mock, "parse_webhook", unavailable)
    unavailable_response = ingest_webhook(app_engine, mock, tenant, headers, body)
    assert unavailable_response.status_code == 503 and not unavailable_response.duplicate
    assert process_raw_event(app_engine, mock, tenant, raw).status == "retry"
    monkeypatch.setattr(mock, "parse_webhook", invalid)
    assert process_raw_event(app_engine, mock, tenant, raw).status == "dead"
    assert process_raw_event(app_engine, mock, tenant, raw).status == "skipped"
    with tenant_tx(tenant, app_engine) as c:
        assert c.execute(text("SELECT attempts, last_error FROM ingest.provider_events")).one() == (2, "ProviderRejected")
        assert c.scalar(text("SELECT count(*) FROM billing.payments")) == 0


def test_signed_unmapped_payload_keeps_provider_details_out_of_errors(app_engine, world):
    mock, tenant = world["mock"], world["tenant"]
    headers, body = mock.webhook_for("private event details", "payment", {"id": "sample"})
    result = ingest_webhook(app_engine, mock, tenant, headers, body)
    assert result.status_code == 200 and result.raw_event_id
    with tenant_tx(tenant, app_engine) as c:
        assert c.execute(text("SELECT status,last_error FROM ingest.provider_events")).one() == (
            "rejected", "ProviderError")
        assert c.scalar(text("SELECT count(*) FROM events.outbox WHERE event_type='provider.webhook_received'")) == 0


def test_provider_outage_exhausts_attempts_once_under_contention(app_engine, world):
    mock, tenant = world["mock"], world["tenant"]
    payment = mock.charge(world["provider_sub"], succeed=True)
    headers, body = mock.webhook_for("payment.captured", "payment", mock.payment_entity(payment))
    raw = ingest_webhook(app_engine, mock, tenant, headers, body).raw_event_id
    mock.outage = True
    with ThreadPoolExecutor(max_workers=4) as pool:
        states = [r.status for r in pool.map(
            lambda _: process_raw_event(app_engine, mock, tenant, raw), range(MAX_ATTEMPTS + 3))]
    assert states.count("retry") == MAX_ATTEMPTS - 1
    assert states.count("dead") == 1 and states.count("skipped") == 3
    with tenant_tx(tenant, app_engine) as c:
        assert c.scalar(text("SELECT attempts FROM ingest.provider_events")) == MAX_ATTEMPTS
        assert c.scalar(text("SELECT count(*) FROM billing.payments")) == 0


def test_spoofed_webhook_is_rejected_and_not_stored(app_engine: Engine, world: dict[str, object]) -> None:
    mock: MockProvider = world["mock"]  # type: ignore[assignment]
    tenant = str(world["tenant"])
    pay = mock.charge(str(world["provider_sub"]), succeed=True)
    headers, body = mock.webhook_for("payment.captured", "payment", MockProvider.payment_entity(pay))
    headers["X-Razorpay-Signature"] = "0" * 64
    assert ingest_webhook(app_engine, mock, tenant, headers, body).status_code == 401
    assert ingest_webhook(app_engine, mock, "ten_unknowntenant", headers, body).status_code == 404
    with tenant_tx(tenant, app_engine) as c:
        assert c.execute(text("SELECT count(*) FROM ingest.provider_events")).scalar_one() == 0


def test_provider_outage_during_processing_is_retried_not_lost(app_engine: Engine, world: dict[str, object]) -> None:
    mock: MockProvider = world["mock"]  # type: ignore[assignment]
    tenant = str(world["tenant"])
    pay = mock.charge(str(world["provider_sub"]), succeed=True)
    headers, body = mock.webhook_for("payment.captured", "payment", MockProvider.payment_entity(pay))
    res = ingest_webhook(app_engine, mock, tenant, headers, body)
    mock.outage = True
    assert process_raw_event(app_engine, mock, tenant, str(res.raw_event_id)).status == "retry"
    mock.outage = False
    assert process_raw_event(app_engine, mock, tenant, str(res.raw_event_id)).event_type == "payment.captured"
    with tenant_tx(tenant, app_engine) as c:
        assert c.execute(text("SELECT attempts, last_error FROM ingest.provider_events")).one() == (2, None)


def test_out_of_order_regression_becomes_discrepancy(app_engine: Engine, world: dict[str, object]) -> None:
    mock: MockProvider = world["mock"]  # type: ignore[assignment]
    tenant = str(world["tenant"])
    pay = mock.charge(str(world["provider_sub"]), succeed=True)
    with tenant_tx(tenant, app_engine) as c:
        apply_payment(c, tenant, mock, pay, NOW, None, None)
        stale = ProviderPayment(pay.provider, pay.provider_payment_id, pay.amount, PaymentStatus.FAILED,
                                "upi", "X", "stale", pay.created_at, subscription_ref=pay.subscription_ref)
        apply_payment(c, tenant, mock, stale, NOW, None, None)
        status = c.execute(text("SELECT status FROM billing.payments WHERE provider_payment_id=:p"),
                           {"p": pay.provider_payment_id}).scalar_one()
        kinds = c.execute(text("SELECT kind FROM billing.discrepancies")).scalars().all()
    assert status == "captured" and kinds == ["status_regression"]


def test_reconciliation_heals_a_missed_webhook(app_engine: Engine, world: dict[str, object]) -> None:
    mock: MockProvider = world["mock"]  # type: ignore[assignment]
    tenant, debit = str(world["tenant"]), str(world["debit"])
    mock.charge(str(world["provider_sub"]), succeed=True, at=NOW)  # no webhook ever sent
    report = reconcile_window(app_engine, mock, tenant, NOW - timedelta(hours=1), NOW + timedelta(hours=1))
    assert report.scanned == 1 and "payment.captured" in report.events
    assert _debit_status(app_engine, tenant, debit) == "succeeded"
    again = reconcile_window(app_engine, mock, tenant, NOW - timedelta(hours=1), NOW + timedelta(hours=1))
    assert again.changed == 0  # idempotent


def test_deployment_selects_one_payment_mode(app_engine: Engine, world: dict[str, object],
                                            monkeypatch: pytest.MonkeyPatch) -> None:
    from nirantar.payments.providers.resolver import ProviderNotConfigured, ProviderResolver

    tenant = str(world["tenant"])
    test_provider = world["mock"]
    assert isinstance(test_provider, MockProvider)
    resolver = ProviderResolver(app_engine, injected={"mock": test_provider})
    monkeypatch.setenv("NIRANTAR_ENV", "production")
    with pytest.raises(ProviderNotConfigured):
        resolver.for_tenant(tenant, "mock")
    payment = test_provider.charge(str(world["provider_sub"]), succeed=True)
    headers, body = test_provider.webhook_for("payment.captured", "payment", MockProvider.payment_entity(payment))
    assert ingest_webhook(app_engine, test_provider, tenant, headers, body).status_code == 404
    monkeypatch.setenv("NIRANTAR_TEST_MODE_FIXTURE_SECRET", "second-account-secret")
    with tenant_tx(tenant, app_engine) as c:
        connect_provider(c, tenant, "mock", "live", "env:unused", "env:NIRANTAR_TEST_MODE_FIXTURE_SECRET")
    assert ingest_webhook(app_engine, test_provider, tenant, headers, body).status_code == 401
    monkeypatch.setenv("NIRANTAR_ENV", "test")
    assert ingest_webhook(app_engine, test_provider, tenant, headers, body).status_code == 200


def test_settlement_reconciliation_matches_payment_and_keeps_currency_totals(app_engine: Engine,
                                                                            world: dict[str, object]) -> None:
    from nirantar.payments.settlements import report

    mock = world["mock"]
    assert isinstance(mock, MockProvider)
    tenant = str(world["tenant"])
    payment = mock.charge(str(world["provider_sub"]), succeed=True)
    with tenant_tx(tenant, app_engine) as c:
        apply_payment(c, tenant, mock, payment, NOW, None, None)

    class SettlementProvider:
        name = "mock"

        def settlement_report(self, year: int, month: int) -> list[dict[str, object]]:
            return [{"entity_id": payment.provider_payment_id, "type": "payment", "amount": 99900,
                     "currency": "INR", "credit": 97000, "debit": 0, "fee": 2900, "tax": 400,
                     "settled": True, "settlement_id": "setl_1", "notes": "private"},
                    {"entity_id": "refund_1", "payment_id": payment.provider_payment_id, "type": "refund",
                     "amount": 10000, "currency": "INR", "credit": 0, "debit": 10000,
                     "fee": 0, "tax": 0, "settled": True}]

    result = report(app_engine, tenant, SettlementProvider(), 2026, 12)
    assert result["totals_by_currency"]["INR"]["net_minor"] == 87000
    assert result["items"][0]["match"] == "matched"
    assert result["items"][1]["match"] == "reference_matched"
    assert "notes" not in result["items"][0]
    assert result["bank_statement_verified"] is False
    from nirantar.payments.settlements import snapshot

    first = snapshot(app_engine, tenant, SettlementProvider(), 2026, 12)
    second = snapshot(app_engine, tenant, SettlementProvider(), 2026, 12)
    assert first["snapshot_id"] == second["snapshot_id"]
    with tenant_tx(tenant, app_engine) as c:
        saved = c.execute(text("SELECT report FROM billing.settlement_snapshots WHERE snapshot_id=:id"),
                          {"id": first["snapshot_id"]}).scalar_one()
        assert saved["totals_by_currency"] == result["totals_by_currency"]



def test_payment_recheck_scopes_provider_and_does_not_change_capture(app_engine, world):
    from dataclasses import replace

    from fastapi.testclient import TestClient

    from nirantar.api.app import create_app
    from nirantar.api.deps import Services
    from nirantar.payments.providers.resolver import ProviderResolver
    from nirantar.security.keys import create_principal, issue_api_key

    t, mock = world["tenant"], world["mock"]
    other = new_id("ten")
    with tenant_tx(other, app_engine) as c:
        create_tenant(c, other, "Synthetic", {"synthetic": True})
    payment = mock.charge(world["provider_sub"], succeed=True)
    with tenant_tx(t, app_engine) as c:
        apply_payment(c, t, mock, payment, NOW, None, None)
        pid = c.scalar(text("SELECT payment_id FROM billing.payments"))
    resolver = ProviderResolver(app_engine, injected={"mock": mock})
    client = TestClient(create_app(Services(engine=app_engine, provider=resolver)))

    def post(tenant, role, snapshot=None):
        user = create_principal(app_engine, tenant, "finance", "user", [role])
        token = issue_api_key(app_engine, tenant, user).plaintext
        return client.post(f"/v1/finance/payments/{pid}/recheck", headers={"Authorization": f"Bearer {token}"},
                           params={"snapshot_id": snapshot} if snapshot else {})

    assert post(other, "finance_approver").status_code == 404
    assert post(t, "viewer").status_code == 403
    result = post(t, "finance_approver").raise_for_status().json()
    assert result["capture_matches"] and result["evidence_hash"] and not result["settlement_checked"]
    from types import SimpleNamespace

    from nirantar.payments.settlements import snapshot

    entries = []
    source = SimpleNamespace(name="mock", settlement_report=lambda year, month: entries)
    missing = snapshot(app_engine, t, source, 2026, 10)
    absent = post(t, "finance_approver", missing["snapshot_id"]).json()
    assert absent["capture_matches"] and absent["settlement_state"] == "missing" and absent["requires_review"]
    entries.append({"type": "payment", "entity_id": payment.provider_payment_id, "amount": payment.amount.minor,
                    "currency": "INR", "settlement_id": "settled", "settlement_utr": "ref", "settled": True,
                    "credit": payment.amount.minor, "debit": 0, "fee": 0, "tax": 0})
    later = snapshot(app_engine, t, source, 2026, 11)
    linked = post(t, "finance_approver", later["snapshot_id"]).json()
    assert linked["settlement_state"] == "matched" and not linked["bank_credit_verified"]
    assert post(t, "finance_approver", "unknown").status_code == 404
    mock.payments[payment.provider_payment_id] = replace(payment, amount=Money.of("7"))
    assert post(t, "finance_approver").json()["reason"] == "amount_mismatch"
    with tenant_tx(t, app_engine) as c:
        assert c.scalar(text("SELECT amount_minor FROM billing.payments")) == payment.amount.minor


def test_settlement_api_validates_period_and_reports_unsupported_provider(app_engine: Engine,
                                                                         world: dict[str, object]) -> None:
    from fastapi.testclient import TestClient

    from nirantar.api.app import create_app
    from nirantar.api.deps import Services
    from nirantar.security.keys import create_principal, issue_api_key

    tenant = str(world["tenant"])
    principal = create_principal(app_engine, tenant, "finance", "user", ["viewer"])
    headers = {"Authorization": f"Bearer {issue_api_key(app_engine, tenant, principal).plaintext}"}
    client = TestClient(create_app(Services(engine=app_engine, provider=world["mock"])))
    path = "/v1/finance/settlements"
    assert client.get(path, params={"year": 2026, "month": 12}).status_code == 401
    assert client.get(path, params={"year": 2026, "month": 13}, headers=headers).status_code == 422
    assert client.get(path, params={"year": 2026, "month": 12}, headers=headers).status_code == 409
