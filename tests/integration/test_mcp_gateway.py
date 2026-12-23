from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

import pytest
from pydantic import BaseModel
from sqlalchemy import Engine, text

from nirantar.approvals.service import decide
from nirantar.audit.chain import AuditChain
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
from nirantar.db.stores import SqlAuditStore
from nirantar.mcp.gateway import ScopeError, Tool, ToolContext, ToolGateway
from nirantar.mcp.tools import AGENT_SCOPES, TOOLS
from nirantar.payments.providers.mock import MockProvider
from nirantar.policy.engine import TenantPolicyConfig
from nirantar.security.rbac import Principal

pytestmark = pytest.mark.integration
DAY_IST = datetime(2026, 10, 5, 5, 0, tzinfo=UTC)     # 10:30 IST
NIGHT_IST = datetime(2026, 10, 5, 17, 0, tzinfo=UTC)  # 22:30 IST


class Empty(BaseModel):
    note: str = "x"


def _always_tool() -> Tool:
    return Tool("treasury.request_credit_draw", "test tool", Empty, lambda _c, _a: {"provider_ref": "draw_1"},
                "money", approval="always")


@pytest.fixture
def setup(app_engine: Engine) -> dict[str, Any]:
    tenant = new_id("ten")
    mock, sink = MockProvider(), MockCommsSink()
    with tenant_tx(tenant, app_engine) as c:
        create_tenant(c, tenant, "Chai Club")
        connect_provider(c, tenant, "mock", "test", "literal:x", "literal:y")
        cust = create_customer(c, tenant, NewCustomer("e1", "Priya", "+919876543210", None, "te",
                                                      consents={"whatsapp": True, "sms": True}))
        sub = create_subscription(c, tenant, cust, "mock", mock.add_subscription(cust, Money.of("999")),
                                  Money.of("999"))
        debit = schedule_debit(c, tenant, sub, date(2026, 10, 8), DAY_IST)
    clock = FixedClock(DAY_IST)
    tools = {**TOOLS, "treasury.request_credit_draw": _always_tool()}
    scopes = {**AGENT_SCOPES, "treasury_agent": frozenset({"treasury.request_credit_draw"})}
    gw = ToolGateway(app_engine, tools, scopes,
                     {"engine": app_engine, "provider": mock, "comms": sink,
                      "policy_config": lambda _c, _t: TenantPolicyConfig()}, clock=clock)
    return {"gw": gw, "tenant": tenant, "customer": cust, "debit": debit, "sink": sink, "clock": clock}


def test_allowed_message_executes_once_and_is_audited(setup: dict[str, Any], app_engine: Engine) -> None:
    gw, t = setup["gw"], setup["tenant"]
    args = {"customer_id": setup["customer"], "debit_id": setup["debit"],
            "text": "Hi Priya, your ₹999.00 renewal didn't go through. Pay here: https://mock.pay/x"}
    r1 = gw.call(tenant_id=t, agent_id="conversation_agent", tool_name="comms.send_whatsapp", args=args, case_id="c1")
    r2 = gw.call(tenant_id=t, agent_id="conversation_agent", tool_name="comms.send_whatsapp", args=args, case_id="c1")
    assert r1.status == "executed" and r1.output["provider_ref"].startswith("wamid.")
    assert r2.action_id == r1.action_id and len(setup["sink"].messages) == 1  # duplicate agent action deduped
    with tenant_tx(t, app_engine) as c:
        assert AuditChain(SqlAuditStore(c)).verify(t) >= 2
        assert c.execute(text("SELECT count(*) FROM ops.contacts")).scalar_one() == 1


def test_denied_at_night_but_mandatory_notice_still_goes(setup: dict[str, Any]) -> None:
    gw, t = setup["gw"], setup["tenant"]
    setup["clock"]._at = NIGHT_IST
    r = gw.call(tenant_id=t, agent_id="conversation_agent", tool_name="comms.send_whatsapp", case_id="c2",
                args={"customer_id": setup["customer"], "debit_id": setup["debit"],
                      "text": "Hi, your renewal didn't go through. Pay here: https://mock.pay/x"})
    assert r.status == "denied" and r.decision is not None
    assert "NIR-GOV-CONTACT-WINDOW-001" in {h.policy_id for h in r.decision.hits}
    notice = gw.call(tenant_id=t, agent_id="debit_strategist", tool_name="comms.send_predebit_notice",
                     args={"debit_id": setup["debit"]}, case_id="c2")
    assert notice.status == "executed" and "₹999.00" in notice.output["text"]
    # dry-run checks are compliance events: their decision is persisted on the action row
    dry = gw.call(tenant_id=t, agent_id="conductor", tool_name="policy.check_action", case_id="c2",
                  args={"customer_id": setup["customer"], "action_kind": "send_whatsapp", "purpose": "recovery"})
    with tenant_tx(t, gw.engine) as c:
        pd = c.execute(text("SELECT policy_decision FROM ops.actions WHERE action_id=:a"),
                       {"a": dry.action_id}).scalar_one()
    assert dry.output["outcome"] == "DENY" and pd == "DENY"


def test_hallucinated_amount_is_blocked(setup: dict[str, Any]) -> None:
    r = setup["gw"].call(tenant_id=setup["tenant"], agent_id="conversation_agent", tool_name="comms.send_whatsapp",
                         case_id="c3", args={"customer_id": setup["customer"], "debit_id": setup["debit"],
                                             "text": "Please pay ₹1,999 today to continue your plan."})
    assert r.status == "failed" and "debit is INR 999.00" in (r.error or "")
    assert not setup["sink"].messages


def test_scope_and_schema_enforcement(setup: dict[str, Any]) -> None:
    gw, t = setup["gw"], setup["tenant"]
    with pytest.raises(ScopeError):
        gw.call(tenant_id=t, agent_id="verifier", tool_name="comms.send_whatsapp", args={})
    bad = gw.call(tenant_id=t, agent_id="conversation_agent", tool_name="gateway.create_payment_link",
                  args={"debit_id": setup["debit"], "attempt": 1, "amount_minor": 1})  # extra field ignored
    assert bad.status == "executed" and bad.output["amount_minor"] == 99900       # amount from the debit only
    invalid = gw.call(tenant_id=t, agent_id="conversation_agent", tool_name="gateway.create_payment_link",
                      args={"debit_id": setup["debit"], "attempt": 99})
    assert invalid.status == "invalid"


def test_approval_round_trip(setup: dict[str, Any]) -> None:
    gw, t = setup["gw"], setup["tenant"]
    pending = gw.call(tenant_id=t, agent_id="treasury_agent", tool_name="treasury.request_credit_draw", args={},
                      case_id="c9")
    assert pending.status == "pending_approval" and pending.approval_id
    repeated = gw.call(tenant_id=t, agent_id="treasury_agent", tool_name="treasury.request_credit_draw",
                       args={}, case_id="c9")
    assert repeated.status == "pending_approval" and repeated.approval_id == pending.approval_id
    with tenant_tx(t, gw.engine) as c:
        token = decide(c, Principal(t, "prn_cfo", "user", ("finance_approver",)), pending.approval_id, True,
                       DAY_IST)
    mismatch = gw.call(tenant_id=t, agent_id="treasury_agent", tool_name="treasury.request_credit_draw",
                       args={}, case_id="other", approval_token=token)
    assert mismatch.status == "denied"
    done = gw.call(tenant_id=t, agent_id="treasury_agent", tool_name="treasury.request_credit_draw", args={},
                   case_id="c9", approval_token=token)
    assert done.status == "executed" and done.output["provider_ref"] == "draw_1"


def test_tool_context_is_passed(setup: dict[str, Any]) -> None:
    seen: list[ToolContext] = []
    tool = Tool("x.echo", "", Empty, lambda ctx, _a: (seen.append(ctx) or {}), "read")
    gw = ToolGateway(setup["gw"].engine, {"x.echo": tool}, {"a": frozenset({"x.echo"})}, {}, clock=setup["clock"])
    gw.call(tenant_id=setup["tenant"], agent_id="a", tool_name="x.echo", args={}, case_id="k")
    assert seen[0].agent_id == "a" and seen[0].case_id == "k"


@pytest.mark.parametrize("changed", ["args", "agent", "tool", "case"])
def test_explicit_key_is_bound_to_the_original_request(setup: dict[str, Any], changed: str) -> None:
    gw, tenant = setup["gw"], setup["tenant"]
    calls = []
    def handler(ctx: ToolContext, args: BaseModel) -> dict[str, Any]:
        assert isinstance(args, Empty)
        calls.append(args.note)
        return {"ok": True}

    gw.tools["test.write"] = Tool("test.write", "test", Empty, handler, "write")
    gw.tools["test.other"] = Tool("test.other", "test", Empty, handler, "write")
    for agent in ("test_agent", "other_agent"):
        gw.agent_scopes[agent] = frozenset({"test.write", "test.other"})
    request = dict(tenant_id=tenant, agent_id="test_agent", tool_name="test.write",
                   args={"note": "original"}, case_id="case-a", idempotency_key="explicit")
    first = gw.call(**request)
    assert first.status == "executed"
    assert gw.call(**request).action_id == first.action_id
    changes = {"args": {"args": {"note": "different"}}, "agent": {"agent_id": "other_agent"},
               "tool": {"tool_name": "test.other"}, "case": {"case_id": "case-b"}}
    result = gw.call(**{**request, **changes[changed]})
    assert result.status == "invalid"
    assert "different request" in result.error
    assert calls == ["original"]


@pytest.mark.parametrize("status", ["executing", "failed"])
def test_uncertain_non_idempotent_action_requires_reconciliation(setup: dict[str, Any],
                                                                app_engine: Engine, status: str) -> None:
    from datetime import timedelta

    gw, tenant = setup["gw"], setup["tenant"]
    calls = []

    def handler(ctx: ToolContext, args: BaseModel) -> dict[str, Any]:
        calls.append("sent")
        return {"provider_ref": "external-1"}

    gw.tools["test.send"] = Tool("test.send", "test", Empty, handler, "write", idempotent=False)
    gw.agent_scopes["test_agent"] = frozenset({"test.send"})
    request = dict(tenant_id=tenant, agent_id="test_agent", tool_name="test.send",
                   args={}, idempotency_key="uncertain")
    first = gw.call(**request)
    with tenant_tx(tenant, app_engine) as c:
        c.execute(text("UPDATE ops.actions SET status=:s, updated_at=:at WHERE action_id=:a"),
                  {"s": status, "at": DAY_IST - timedelta(hours=1), "a": first.action_id})
    result = gw.call(**request)
    assert result.status == "needs_info"
    assert "reconciled" in result.error
    assert calls == ["sent"]


def test_always_approval_cannot_override_policy_denial(setup: dict[str, Any]) -> None:
    from dataclasses import replace

    gw, tenant = setup["gw"], setup["tenant"]
    gw.tools["comms.send_whatsapp"] = replace(gw.tools["comms.send_whatsapp"], approval="always")
    setup["clock"]._at = NIGHT_IST
    request = dict(tenant_id=tenant, agent_id="conversation_agent", tool_name="comms.send_whatsapp",
                   args={"customer_id": setup["customer"], "debit_id": setup["debit"],
                         "text": "Your renewal is pending."})
    assert gw.preview(**request)["outcome"] == "DENY"
    result = gw.call(**request)
    assert result.status == "denied"
    assert result.approval_id is None
    assert setup["sink"].messages == []


def test_operator_resolution_releases_only_confirmed_unexecuted_action(setup: dict[str, Any],
                                                                       app_engine: Engine) -> None:
    from datetime import timedelta

    from nirantar.ops.action_resolution import ResolutionError, resolve

    gw, tenant = setup["gw"], setup["tenant"]
    tool = _always_tool()
    gw.tools[tool.name] = tool
    result = gw.call(tenant_id=tenant, agent_id="treasury_agent", tool_name=tool.name, args={})
    with tenant_tx(tenant, app_engine) as c:
        c.execute(text("UPDATE ops.actions SET status='executing', updated_at=:n WHERE action_id=:a"),
                  {"n": DAY_IST, "a": result.action_id})
        with pytest.raises(ResolutionError, match="still executing"):
            resolve(c, tenant, result.action_id, actor="user:reviewer", outcome="confirmed_not_executed",
                    evidence_ref="provider-ticket-1", provider_ref=None, now=DAY_IST)
        output = resolve(c, tenant, result.action_id, actor="user:reviewer", outcome="confirmed_not_executed",
                         evidence_ref="provider-ticket-1", provider_ref=None, now=DAY_IST + timedelta(hours=1))
        assert output["status"] == "proposed"
        assert resolve(c, tenant, result.action_id, actor="user:reviewer", outcome="confirmed_not_executed",
                       evidence_ref="provider-ticket-1", provider_ref=None,
                       now=DAY_IST + timedelta(hours=1)) == output
    # Releasing an uncertain action retains the gateway's approval requirement.
    retried = gw.call(tenant_id=tenant, agent_id="treasury_agent", tool_name=tool.name, args={})
    assert retried.status == "pending_approval"


def test_action_resolution_api_requires_reviewer_and_isolates_tenants(setup: dict[str, Any],
                                                                     app_engine: Engine) -> None:
    from fastapi.testclient import TestClient

    from nirantar.api.app import create_app
    from nirantar.api.deps import Services
    from nirantar.security.keys import create_principal, issue_api_key

    tenant = setup["tenant"]
    client = TestClient(create_app(Services(engine=app_engine)))

    def headers(role: str, target: str = tenant) -> dict[str, str]:
        principal = create_principal(app_engine, target, new_id("test"), "user", [role])
        return {"Authorization": f"Bearer {issue_api_key(app_engine, target, principal).plaintext}"}

    result = setup["gw"].call(tenant_id=tenant, agent_id="treasury_agent",
                             tool_name="treasury.request_credit_draw", args={})
    with tenant_tx(tenant, app_engine) as c:
        c.execute(text("UPDATE ops.actions SET status='failed' WHERE action_id=:a"), {"a": result.action_id})
    url = f"/v1/actions/{result.action_id}/resolve"
    body = {"outcome": "confirmed_executed", "evidence_ref": "provider-ticket-1", "provider_ref": "receipt-1"}
    assert client.post(url, json=body, headers=headers("viewer")).status_code == 403
    other = new_id("ten")
    with tenant_tx(other, app_engine) as c:
        create_tenant(c, other, "Other")
    assert client.post(url, json=body, headers=headers("owner", other)).status_code == 409
    owner = headers("owner")
    assert result.action_id in {a["action_id"] for a in client.get("/v1/actions/uncertain",
                                                                 headers=owner).json()["items"]}
    response = client.post(url, json=body, headers=owner)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "executed"
    assert client.post(url, json=body, headers=owner).json() == response.json()


def test_case_assignment_preserves_workflow_and_detects_conflict(setup: dict[str, Any],
                                                               app_engine: Engine) -> None:
    from nirantar.ops.cases import assign

    tenant = setup["tenant"]
    case_id = new_id("case")
    with tenant_tx(tenant, app_engine) as c:
        c.execute(text("INSERT INTO ops.cases (tenant_id,case_id,kind,subject_id,customer_id,status,summary) "
                       "VALUES (:t,:id,'debit_cycle',:d,:cu,'escalated','{\"reason\":\"needs review\"}')"),
                  {"t": tenant, "id": case_id, "d": setup["debit"], "cu": setup["customer"]})
        assigned = assign(c, tenant, case_id, "operator-1", "user:owner", "Review payment", None)
        assert assigned["assignee"] == "operator-1"
        with pytest.raises(ValueError, match="changed"):
            assign(c, tenant, case_id, "operator-2", "user:owner", "Review", None)
        row = c.execute(text("SELECT status,summary FROM ops.cases WHERE case_id=:id"), {"id": case_id}).one()
        assert row.status == "escalated" and row.summary["reason"] == "needs review"
        assign(c, tenant, case_id, None, "user:owner", "Release ownership", "operator-1")
    with tenant_tx(new_id("ten"), app_engine) as c:
        with pytest.raises(LookupError):
            assign(c, "different", case_id, "operator-2", "user:owner", "Review", None)


def test_recovery_message_rechecks_payment_at_dispatch(setup: dict[str, Any], app_engine: Engine) -> None:
    tenant = setup["tenant"]
    with tenant_tx(tenant, app_engine) as conn:
        conn.execute(text("UPDATE billing.debits SET status='succeeded' WHERE debit_id=:d"), {"d": setup["debit"]})
    result = setup["gw"].call(
        tenant_id=tenant, agent_id="conversation_agent", tool_name="comms.send_whatsapp",
        args={"customer_id": setup["customer"], "debit_id": setup["debit"], "text": "Your renewal is pending."})
    assert result.status == "failed"
    assert "already paid" in result.error
    assert setup["sink"].messages == []
