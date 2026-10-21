"""The kill switch (NIR-GOV-KILL-SWITCH-001): one call stops every agent's outreach and money movement for a business,
is recorded and audited, needs agents:operate, and resuming restores normal policy."""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from nirantar.api.app import create_app
from nirantar.api.deps import Services
from nirantar.billing.service import connect_provider, create_tenant
from nirantar.checkout import service as checkouts
from nirantar.comms.sink import MockCommsSink
from nirantar.core.clock import FixedClock
from nirantar.core.ids import new_id
from nirantar.core.money import Money
from nirantar.db.session import tenant_tx
from nirantar.mcp.gateway import KILL_SWITCH, ToolGateway
from nirantar.mcp.tools import AGENT_SCOPES, TOOLS
from nirantar.payments.providers.mock import MockProvider
from nirantar.security.keys import create_principal, issue_api_key


def test_pause_blocks_agents_until_resumed(app_engine: Engine, owner_engine: Engine) -> None:
    t, mock, sink = new_id("ten"), MockProvider(webhook_secret="whsec_ks"), MockCommsSink()
    at_10_ist = datetime.combine(datetime.now(UTC).date() + timedelta(days=1), time(4, 30), tzinfo=UTC)
    with tenant_tx(t, app_engine) as c:
        create_tenant(c, t, "Pause Test Co", {"segments": ["ecommerce"], "synthetic": True})
        connect_provider(c, t, "mock", "test", "literal:unused", "literal:whsec_ks")
        session = checkouts.record_event(c, t, checkouts.CheckoutEvent(
            "e1", "initiated", "ORD-KS-1", at_10_ist - timedelta(hours=1), amount=Money.of("999"),
            customer=checkouts.CheckoutCustomer("KS-1", "Anil", "+919000008888",
                                                consents={"whatsapp": True, "promotional": True})),
            at_10_ist)["session_id"]
    keys = {r: issue_api_key(app_engine, t, create_principal(app_engine, t, r, "user", [r])).plaintext
            for r in ("owner", "viewer")}
    api = TestClient(create_app(Services(engine=app_engine, owner_engine=owner_engine)))
    h = {r: {"Authorization": f"Bearer {k}"} for r, k in keys.items()}
    gw = ToolGateway(app_engine, TOOLS, AGENT_SCOPES, {"engine": app_engine, "provider": mock, "comms": sink},
                     clock=FixedClock(at_10_ist))
    args = {"session_id": session, "step": "nudge"}

    assert api.get("/v1/automation", headers=h["viewer"]).json()["paused"] is False
    assert api.post("/v1/automation/pause", headers=h["viewer"], json={"reason": "nope"}).status_code == 403
    r = api.post("/v1/automation/pause", headers=h["owner"], json={"reason": "wrong template went live"})
    assert r.status_code == 200 and r.json()["paused"] is True and r.json()["version"] == 1

    blocked = gw.call(tenant_id=t, agent_id="checkout_agent", tool_name="billing.send_checkout_recovery", args=args)
    assert blocked.status == "denied" and blocked.decision is not None
    assert [x.policy_id for x in blocked.decision.hits] == [KILL_SWITCH]
    assert "wrong template went live" in blocked.decision.hits[0].message and sink.messages == []
    preview = gw.preview(tenant_id=t, agent_id="checkout_agent", tool_name="billing.send_checkout_recovery", args=args)
    assert preview["outcome"] == "DENY" and preview["policy_ids"] == [KILL_SWITCH]

    assert api.post("/v1/automation/resume", headers=h["owner"], json={"reason": "fixed"}).json()["paused"] is False
    ok = gw.call(tenant_id=t, agent_id="checkout_agent", tool_name="billing.send_checkout_recovery", args=args)
    assert ok.status == "executed" and len(sink.messages) == 1

    with tenant_tx(t, app_engine) as c:
        audited = c.execute(text("SELECT action FROM audit.records WHERE action LIKE 'automation.%' ORDER BY seq")
                            ).scalars().all()
    assert audited == ["automation.paused", "automation.resumed"]
