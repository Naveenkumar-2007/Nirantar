"""Never racing a provider that retries by itself, and never keeping a double payment (ADR-0031).

Razorpay Subscriptions retry a failed charge on the charge day and the next three days, then halt. For a provider-run
subscription Nirantar therefore: refuses payment links while the provider is retrying; records `subscription.halted`
and lets recovery start; and if a customer is charged twice anyway (paid a link AND the provider's retry succeeded),
books the second payment as owed to the customer, opens a case, and lets a finance approver refund it — once.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from nirantar.api.app import create_app
from nirantar.api.deps import Services
from nirantar.billing.service import (
    NewCustomer,
    connect_provider,
    create_customer,
    create_subscription,
    create_tenant,
    schedule_debit,
)
from nirantar.comms.sink import MockCommsSink
from nirantar.core.clock import FixedClock
from nirantar.core.ids import new_id
from nirantar.core.money import Money
from nirantar.db.session import tenant_tx
from nirantar.mcp.gateway import ToolGateway
from nirantar.mcp.tools import AGENT_SCOPES, TOOLS
from nirantar.payments.domain import LinkRequest
from nirantar.payments.ingress import ingest_webhook
from nirantar.payments.processing import process_raw_event
from nirantar.payments.provider_retry import OVERPAYMENTS
from nirantar.payments.providers.mock import MockProvider
from nirantar.security.keys import create_principal, issue_api_key

pytestmark = [pytest.mark.integration]


@pytest.fixture()
def world(app_engine: Engine, owner_engine: Engine) -> Iterator[dict[str, Any]]:
    t, mock, sink = new_id("ten"), MockProvider(webhook_secret="whsec_pr"), MockCommsSink()
    now = datetime.now(UTC)
    with tenant_tx(t, app_engine) as c:
        create_tenant(c, t, "Retry Respecting Co", {"segments": ["subscription"], "synthetic": True})
        connect_provider(c, t, "mock", "test", "literal:unused", "literal:whsec_pr")
        cust = create_customer(c, t, NewCustomer("PR-1", "Farah Khan", "+919000001212", None, "en",
                                                 consents={"whatsapp": True}))
        psub = mock.add_subscription(cust, Money.of("799"))
        sub = create_subscription(c, t, cust, "mock", psub, Money.of("799"))
        debit = schedule_debit(c, t, sub, now.date(), now - timedelta(days=3))
    keys = {r: issue_api_key(app_engine, t, create_principal(app_engine, t, r, "user", [r])).plaintext
            for r in ("finance_approver", "viewer")}
    yield {"tenant": t, "mock": mock, "sink": sink, "customer": cust, "psub": psub, "sub": sub, "debit": debit,
           "now": now, "keys": keys, "api": TestClient(create_app(Services(engine=app_engine, owner_engine=owner_engine,
                                                                         provider=mock)))}


def _deliver(engine: Engine, mock: MockProvider, t: str, kind: str, key: str, entity: dict[str, Any]) -> Any:
    headers, body = mock.webhook_for(kind, key, entity)
    return process_raw_event(engine, mock, t, str(ingest_webhook(engine, mock, t, headers, body).raw_event_id))


def _gw(engine: Engine, w: dict[str, Any], at: datetime) -> ToolGateway:
    return ToolGateway(engine, TOOLS, AGENT_SCOPES, {"engine": engine, "provider": w["mock"], "comms": w["sink"]},
                       clock=FixedClock(at))


def test_payment_evidence_blocks_direct_agent_link_after_retry_window(app_engine: Engine,
                                                                    world: dict[str, Any]) -> None:
    w, t = world, world["tenant"]
    failed = w["mock"].charge(w["psub"], succeed=False, error_reason="insufficient_funds", at=w["now"])
    _deliver(app_engine, w["mock"], t, "payment.failed", "payment", MockProvider.payment_entity(failed))
    with tenant_tx(t, app_engine) as c:
        assert c.execute(text("UPDATE billing.payments SET status='authorized' WHERE debit_id=:d"),
                         {"d": w["debit"]}).rowcount == 1
    gateway = _gw(app_engine, w, w["now"] + timedelta(days=7))
    check = gateway.call(tenant_id=t, agent_id="conductor", tool_name="policy.check_action",
                         args={"customer_id": w["customer"], "action_kind": "send_whatsapp",
                               "purpose": "recovery", "debit_id": w["debit"]})
    assert check.output["outcome"] == "DENY"
    assert "NIR-GOV-PAYMENT-EVIDENCE-001" in check.output["policy_ids"]
    assert check.output["retry_after"] is None
    link = gateway.call(tenant_id=t, agent_id="conversation_agent", tool_name="gateway.create_payment_link",
                        args={"debit_id": w["debit"], "attempt": 1})
    assert link.status == "failed" and "payment evidence" in (link.error or "")
    assert not w["mock"].links and not w["sink"].messages


def test_no_link_while_the_provider_retries_then_halted_unlocks_recovery(app_engine: Engine,
                                                                        world: dict[str, Any]) -> None:
    w, t = world, world["tenant"]
    failed = w["mock"].charge(w["psub"], succeed=False, error_reason="insufficient_funds", at=w["now"])
    _deliver(app_engine, w["mock"], t, "payment.failed", "payment", MockProvider.payment_entity(failed))
    link_args = {"debit_id": w["debit"], "attempt": 1}

    during = _gw(app_engine, w, w["now"] + timedelta(hours=2)).call(
        tenant_id=t, agent_id="conversation_agent", tool_name="gateway.create_payment_link", args=link_args)
    assert during.status == "failed" and "still retrying" in (during.error or "")
    assert w["mock"].links == {}                                                  # nothing the customer could pay
    check = _gw(app_engine, w, w["now"] + timedelta(hours=2)).call(
        tenant_id=t, agent_id="conductor", tool_name="policy.check_action",
        args={"customer_id": w["customer"], "action_kind": "send_whatsapp", "purpose": "recovery",
              "debit_id": w["debit"]})
    assert check.output["outcome"] == "DENY" and "NIR-GOV-PROVIDER-RETRY-001" in check.output["policy_ids"]
    assert check.output["retry_after"] is not None                                # the agent learns when to come back
    denied = _gw(app_engine, w, w["now"] + timedelta(hours=2)).call(
        tenant_id=t, agent_id="conductor", tool_name="policy.check_action",
        args={"customer_id": w["customer"], "action_kind": "voice_call", "purpose": "recovery",
              "debit_id": w["debit"]})
    assert {"NIR-GOV-CONSENT-001", "NIR-GOV-PROVIDER-RETRY-001"} <= set(denied.output["policy_ids"])
    assert denied.output["outcome"] == "DENY" and denied.output["retry_after"] is None

    out = _deliver(app_engine, w["mock"], t, "subscription.halted", "subscription",
                   {"id": w["psub"], "entity": "subscription", "status": "halted"})
    assert out.event_type == "subscription.halted"
    with tenant_tx(t, app_engine) as c:
        assert c.execute(text("SELECT status FROM billing.subscriptions WHERE subscription_id=:s"),
                         {"s": w["sub"]}).scalar_one() == "halted"
        env = c.execute(text("SELECT envelope FROM events.outbox WHERE event_type='subscription.halted' "
                             "ORDER BY created_at DESC LIMIT 1")).scalar_one()
    payload = (env if isinstance(env, dict) else json.loads(env))["payload"]
    assert payload["open_debits"] == [w["debit"]]
    after = _gw(app_engine, w, w["now"] + timedelta(hours=3)).call(
        tenant_id=t, agent_id="conversation_agent", tool_name="gateway.create_payment_link", args=link_args)
    assert after.status == "executed"                                             # the provider gave up: we may act


@pytest.mark.parametrize("initial", ["processed", "pending", "failed"])
def test_a_double_payment_is_booked_as_owed_and_refunded_once(app_engine: Engine, world: dict[str, Any],
                                                           initial, monkeypatch) -> None:
    from dataclasses import replace

    w, t, api = world, world["tenant"], world["api"]
    # the customer pays a recovery link…
    link = w["mock"].create_payment_link(LinkRequest(Money.of("799"), f"{w['debit']}.1", "Milk", None, None, None))
    first = w["mock"].pay_link(link.link_id)
    assert _deliver(app_engine, w["mock"], t, "payment.captured", "payment",
                    MockProvider.payment_entity(first)).event_type == "payment.captured"
    # …and the provider's own retry ALSO succeeds for the same charge
    second = w["mock"].charge(w["psub"], succeed=True, at=datetime.now(UTC))
    second_entity = MockProvider.payment_entity(second)
    out = _deliver(app_engine, w["mock"], t, "payment.captured", "payment", second_entity)
    assert out.event_type == "payment.overpaid"
    _deliver(app_engine, w["mock"], t, "payment.captured", "payment", second_entity)        # replay: no-op

    with tenant_tx(t, app_engine) as c:
        owed = c.execute(text("SELECT coalesce(sum(l.amount_minor), 0) FROM ledger.lines l JOIN ledger.entries e ON "
                              "e.tenant_id=l.tenant_id AND e.entry_id=l.entry_id WHERE l.account_code=:a AND "
                              "l.side='C'"), {"a": OVERPAYMENTS}).scalar_one()
        cases = c.execute(text("SELECT case_id, status FROM ops.cases WHERE kind='overpayment'")).all()
    assert owed == 79_900 and len(cases) == 1 and cases[0].status == "escalated"
    case_id = cases[0].case_id

    listed = api.get("/v1/overpayments", headers={"Authorization": f"Bearer {w['keys']['viewer']}"}).json()["items"]
    assert [x["case_id"] for x in listed] == [case_id]
    assert api.post(f"/v1/overpayments/{case_id}/refund", json={"reason": "duplicate"},
                    headers={"Authorization": f"Bearer {w['keys']['viewer']}"}).status_code == 403
    fin = {"Authorization": f"Bearer {w['keys']['finance_approver']}"}
    create = w["mock"].create_refund

    def respond(pid, amount, key):
        refund = replace(create(pid, amount, key), status=initial)
        w["mock"].refunds[key] = refund
        return refund

    monkeypatch.setattr(w["mock"], "create_refund", respond)
    r = api.post(f"/v1/overpayments/{case_id}/refund", json={"reason": "paid twice"}, headers=fin)
    if initial != "processed":
        assert r.json()["status"] == ("pending" if initial == "pending" else "needs_review")
        with tenant_tx(t, app_engine) as c:
            assert c.scalar(text("SELECT status FROM ops.cases WHERE case_id=:id"), {"id": case_id}) == "escalated"
            assert not c.scalar(text("SELECT 1 FROM ledger.lines WHERE account_code=:a AND side='D'"),
                                {"a": OVERPAYMENTS})
        monkeypatch.setattr(w["mock"], "create_refund", lambda *_: pytest.fail("duplicate refund"))
        if initial == "failed":
            return
        key, refund = next(iter(w["mock"].refunds.items()))
        w["mock"].refunds[key] = replace(refund, status="processed")
        r = api.post(f"/v1/overpayments/{case_id}/refund", json={"reason": "recheck"}, headers=fin)
    assert r.status_code == 200 and r.json()["status"] == "refunded" and r.json()["amount_minor"] == 79_900
    again = api.post(f"/v1/overpayments/{case_id}/refund", json={"reason": "paid twice"}, headers=fin)
    assert again.json()["status"] == "already_refunded"
    assert len(w["mock"].refunds) == 1                                            # the provider refunded exactly once
    with tenant_tx(t, app_engine) as c:
        balance = c.execute(text(
            "SELECT coalesce(sum(CASE WHEN l.side='C' THEN l.amount_minor ELSE -l.amount_minor END), 0) FROM "
            "ledger.lines l WHERE l.account_code=:a"), {"a": OVERPAYMENTS}).scalar_one()
    assert balance == 0                                                           # nothing owed any more


def test_concurrent_captures_clear_the_debit_once(app_engine: Engine, world: dict[str, Any]) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    tenant, mock = world["tenant"], world["mock"]
    links = [mock.create_payment_link(LinkRequest(Money.of("799"), f"{world['debit']}.{i}", "Milk", None, None, None))
             for i in (1, 2)]
    captures = [mock.pay_link(link.link_id) for link in links]
    ready = Barrier(2)

    def deliver(payment: Any) -> str | None:
        ready.wait(timeout=10)
        return _deliver(app_engine, mock, tenant, "payment.captured", "payment",
                        MockProvider.payment_entity(payment)).event_type

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(deliver, captures)) == ["payment.captured", "payment.overpaid"]
    with tenant_tx(tenant, app_engine) as conn:
        cases = conn.execute(text("SELECT count(*) FROM ops.cases WHERE kind='overpayment'")).scalar_one()
        assert cases == 1
