"""B4: every capability, live, on two businesses. Writes .local/b4-report.json and prints a readable summary.

    uv run python scripts/scenarios/platform_tour.py live       # Part 1 — the Razorpay-test business, via the API
    uv run python scripts/scenarios/platform_tour.py history    # Part 2 — a history-rich business: GenAI + ML
    uv run python scripts/scenarios/platform_tour.py status     # what the live workflows have done since

Part 1 drives the running local stack (API :18080 + services) for "Chai Club Bengaluru" (created in B3): a store
reports a failed UPI checkout (→ CheckoutRecoveryWorkflow), a B2B customer gets three invoices (→ statements), the
kill switch is exercised, the compliance assistant answers with citations (RAG, live LLM), and a partner's AI agent
asks about a subscription over A2A. Real-time rules stay real: nothing is sent at night, checkouts wait 30 minutes.
Part 2 seeds a business through the real recovery pipeline with the live LLM drafting messages, then loads a year of
simulated Razorpay-shaped history into the lakehouse and trains that business's own failure model.
No secret is printed; messages go to the mock channel (NIRANTAR_COMMS=mock on the stack).
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[2]
B3 = ROOT / ".local" / "b3-business.json"
REPORT = ROOT / ".local" / "b4-report.json"
API = os.environ.get("NIRANTAR_API", "http://localhost:18080")


def _report() -> dict[str, Any]:
    return json.loads(REPORT.read_text(encoding="utf-8")) if REPORT.exists() else {}


def _save(rep: dict[str, Any]) -> None:
    """Merge into the report on disk (several parts may run at once; none may erase another's results)."""
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    merged = {**_report(), **rep}
    REPORT.write_text(json.dumps(merged, indent=2, default=str), encoding="utf-8")


def _ok(r: httpx.Response) -> Any:
    if r.status_code >= 400:
        raise SystemExit(f"{r.request.method} {r.request.url.path} → {r.status_code}: {r.text[:300]}")
    return r.json()


def _say(title: str, detail: Any = None) -> None:
    print(f"\n== {title}")
    if detail is not None:
        print(json.dumps(detail, indent=2, ensure_ascii=False, default=str)[:1800])


# ---------------------------------------------------------------- Part 1: the live business
def live() -> None:
    st = json.loads(B3.read_text(encoding="utf-8"))
    keys = st["api_keys"]
    owner = httpx.Client(base_url=API, headers={"Authorization": f"Bearer {keys['owner']}"}, timeout=120)
    store = httpx.Client(base_url=API, headers={"Authorization": f"Bearer {keys['checkout_ingest']}"}, timeout=60)
    rep = _report()
    now = datetime.now(UTC)
    tag = now.strftime("%H%M%S")

    # 1. checkout drop-off: the store reports a UPI payment that failed at the bank
    ref = f"CC-ORD-{tag}"
    cust = {"external_ref": f"shop-{tag}", "name": "Meena Iyer", "phone_e164": "+919000000201", "language": "te",
            "consents": {"whatsapp": True, "promotional": True}}
    steps: list[tuple[str, dict[str, Any]]] = [
        ("initiated", {"amount_rupees": "349", "customer": cust,
                       "items": [{"name": "Masala chai gift box", "qty": 1}]}),
        ("payment_page", {}), ("payment_failed", {"failure_code": "bank_technical_error"})]
    for i, (kind, extra) in enumerate(steps):
        _ok(store.post("/v1/checkout/events", json={"event_id": f"{ref}-{i}", "type": kind, "checkout_ref": ref,
                                                    "at": (now - timedelta(minutes=2 - i)).isoformat(), **extra}))
    dup = _ok(store.post("/v1/checkout/events", json={"event_id": f"{ref}-2", "type": "payment_failed",
                                                      "checkout_ref": ref, "failure_code": "bank_technical_error",
                                                      "at": now.isoformat()}))
    blocked = store.get("/v1/overview").status_code
    sessions = _ok(owner.get("/v1/checkout-sessions"))["items"]
    session = next(s for s in sessions if s["checkout_ref"] == ref)
    rep["checkout"] = {"checkout_ref": ref, "session_id": session["session_id"], "status": session["status"],
                       "duplicate_event_ignored": dup["duplicate"], "store_key_reading_overview": blocked}
    _say("Checkout drop-off reported by the store", rep["checkout"])

    # 2. B2B receivables: three invoices for one business customer → one statement, not three messages
    b2b = _ok(owner.post("/v1/customers", json={"name": "Lakshmi Stores", "phone": "+919000000301",
                                                "language": "en", "whatsapp_consent": True,
                                                "consent_source": "B4 tour: distributor agreement",
                                                "reference": f"b2b-{tag}"}))["customer_id"]
    today = now.date()
    invoices = []
    for n, (rupees, due_in) in enumerate(((20, 3), (30, 3), (15, 6)), start=1):
        invoices.append(_ok(owner.post("/v1/invoices", json={
            "customer_id": b2b, "number": f"INV-{tag}-{n}", "amount_rupees": rupees,
            "issued_on": today.isoformat(), "due_on": (today + timedelta(days=due_in)).isoformat()}))["invoice_id"])
    ageing = _ok(owner.get("/v1/invoices"))["ageing"]
    rep["receivables"] = {"customer_id": b2b, "invoices": invoices, "outstanding_minor": ageing["outstanding_minor"]}
    _say("B2B invoices issued (each booked as a receivable; reminder ladders started)", rep["receivables"])

    # 3. kill switch
    paused = _ok(owner.post("/v1/automation/pause", json={"reason": "B4 tour: checking the kill switch"}))
    resumed = _ok(owner.post("/v1/automation/resume", json={"reason": "B4 tour: check done"}))
    rep["kill_switch"] = {"paused": paused, "resumed": resumed}
    _say("Kill switch: pause then resume (both versioned and audited)", rep["kill_switch"])

    # 4. compliance assistant: retrieval over RBI/NPCI/TRAI/DPDP + the live LLM, citations checked
    answers = []
    for q in ("How long before a UPI AutoPay debit must the customer be notified?",
              "Between what hours may a lender's recovery agent contact a borrower?",
              "Can we send a promotional WhatsApp offer to a customer who only agreed to service messages?"):
        r = owner.post("/v1/assistant/ask", json={"question": q})
        answers.append({"question": q, **(r.json() if r.status_code == 200 else {"error": r.text[:200]})})
    rep["assistant"] = answers
    _say("Compliance assistant (RAG + LLM, cited)", [{k: a.get(k) for k in ("question", "status", "answer",
                                                                            "citations")} for a in answers])

    # 5. A2A: the customer's own AI agent asks about their subscription
    rep["a2a"] = asyncio.run(_a2a(owner, st))
    _say("A2A: a partner agent asked about a subscription", rep["a2a"])

    rep["live_overview"] = _ok(owner.get("/v1/overview"))
    rep["live_at"] = now.isoformat()
    _save(rep)
    print(f"\nreport: {REPORT}")


async def _a2a(owner: httpx.Client, st: dict[str, Any]) -> dict[str, Any]:
    from a2a.client import ClientConfig, create_client
    from a2a.helpers.proto_helpers import new_data_message
    from a2a.types.a2a_pb2 import Role, SendMessageRequest
    from sqlalchemy import text

    from nirantar.core.dotenv import load_dotenv
    from nirantar.db.session import get_engine, tenant_tx

    load_dotenv()
    partner = _ok(owner.post("/v1/a2a/partners", json={"name": "Asha's personal assistant"}))
    with tenant_tx(st["tenant_id"], get_engine()) as c:
        customer_ref = c.execute(text("SELECT external_ref FROM billing.customers WHERE customer_id=:c"),
                                 {"c": st["customer_id"]}).scalar_one()
    hc = httpx.AsyncClient(headers={"Authorization": f"Bearer {partner['key']}"}, timeout=60)
    client = await create_client(API, ClientConfig(streaming=False, httpx_client=hc))
    try:
        task = None
        req = SendMessageRequest(message=new_data_message({"skill": "subscription.status",
                                                           "customer_ref": customer_ref,
                                                           "consent_ref": "B4-tour-consent-001"}, role=Role.ROLE_USER))
        async for ev in client.send_message(req):
            task = ev.task if ev.HasField("task") else task
        from google.protobuf.json_format import MessageToDict

        data = MessageToDict(task.artifacts[0].parts[0].data) if task and task.artifacts else None
        return {"partner": "Asha's personal assistant", "agent_card": partner.get("agent_card"),
                "state": str(task.status.state) if task else None, "answer": data}
    finally:
        await client.close()
        await hc.aclose()


# ---------------------------------------------------------------- Part 2: history, GenAI and ML
def history() -> None:
    from nirantar.core.dotenv import load_dotenv

    load_dotenv()
    from nirantar.billing.service import create_tenant
    from nirantar.core.ids import new_id
    from nirantar.data.lake import Lake
    from nirantar.data.pipeline import run_tenant
    from nirantar.data.simulated import SimulatedMerchantSource
    from nirantar.db.session import get_engine, tenant_tx
    from nirantar.demo.seed import seed
    from nirantar.llm.gateway import LLMGateway
    from nirantar.ml.recursim import SimConfig
    from nirantar.ml.tenant_training import train_m1

    engine, rep, now = get_engine(), _report(), datetime.now(UTC)
    llm = LLMGateway.from_env()
    seeded = seed(engine, n_customers=60, llm=llm)
    calls = [{"provider": r.provider, "model": r.model, "ok": r.ok, "task": getattr(r, "task", None)}
             for r in getattr(llm, "records", [])]
    from sqlalchemy import text

    with tenant_tx(seeded["tenant_id"], engine) as c:
        sources = dict(c.execute(text(
            "SELECT coalesce(e.detail->>'draft_source', 'n/a'), count(*) FROM (SELECT jsonb_array_elements("
            "CASE WHEN jsonb_typeof(summary->'trace') = 'array' THEN summary->'trace' ELSE '[]'::jsonb END) AS "
            "detail FROM ops.cases) e WHERE e.detail ? 'draft_source' GROUP BY 1")).all())
    rep["history_business"] = {"tenant_id": seeded["tenant_id"], "stats": seeded["stats"],
                               "checkouts": seeded.get("checkouts"), "messages_sent": seeded["messages_sent"],
                               "llm_calls": len(calls), "llm_ok": sum(1 for c in calls if c["ok"]),
                               "llm_providers": sorted({c["provider"] for c in calls}),
                               "llm_models": sorted({c["model"] for c in calls if c["ok"]}),
                               "draft_sources": sources}
    _say("History business seeded through the real pipeline (live LLM drafting)", rep["history_business"])
    if os.environ.get("B4_SKIP_ML") == "1":
        _save(rep)
        return

    tenant = new_id("ten")
    with tenant_tx(tenant, engine) as c:
        create_tenant(c, tenant, "Dhoodh Daily (a year of simulated history)", {"segments": ["subscription"],
                                                                                "synthetic": True})
    lake = Lake.from_env()
    source = SimulatedMerchantSource(config=SimConfig(n_customers=400, months=12), end=now)
    pipe = run_tenant(engine, lake, tenant, now=now, trigger="b4-tour", sources=[source],
                      backfill_since=now - timedelta(days=400))
    res = train_m1(engine, lake, tenant, now=now)
    rep["ml"] = {"tenant_id": tenant, "readiness": pipe["health"]["readiness"], "model_status": res.status,
                 "version": res.version, "metrics": res.metrics, "baseline": res.baseline,
                 "gate_failures": res.gate_failures}
    _say("ML: lakehouse backfill → features → this business's own failure model", rep["ml"])
    _save(rep)
    print(f"\nreport: {REPORT}")


def mcp_only() -> None:
    """An external AI app (e.g. Claude Desktop) connects over MCP: OAuth 2.1 + PKCE, the owner approves the scopes,
    then it reads insights and tries actions — every call through the same gateway, attributed in the audit."""
    import base64
    import hashlib
    import secrets
    from urllib.parse import parse_qs, urlparse

    st = json.loads(B3.read_text(encoding="utf-8"))
    owner = httpx.Client(base_url=API, headers={"Authorization": f"Bearer {st['api_keys']['owner']}"}, timeout=60)
    base, redirect = "http://localhost:18100", "http://localhost:4545/callback"
    with httpx.Client(base_url=base, timeout=30) as h:
        meta = h.get("/.well-known/oauth-authorization-server").json()
        reg = h.post(meta["registration_endpoint"], json={
            "client_name": "B4 tour assistant", "redirect_uris": [redirect], "token_endpoint_auth_method": "none",
            "grant_types": ["authorization_code", "refresh_token"], "scope": "nirantar:read nirantar:act"}).json()
        verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        r = h.get(meta["authorization_endpoint"], params={
            "response_type": "code", "client_id": reg["client_id"], "redirect_uri": redirect,
            "scope": "nirantar:read nirantar:act", "code_challenge": challenge, "code_challenge_method": "S256",
            "state": "b4"})
        rid = parse_qs(urlparse(r.headers["location"]).query)["request"][0]
        d = _ok(owner.post(f"/v1/mcp/requests/{rid}/decide", json={"approve": True, "scopes": ["nirantar:read"]}))
        code = parse_qs(urlparse(d["redirect_url"]).query)["code"][0]
        tok = h.post(meta["token_endpoint"], data={"grant_type": "authorization_code", "code": code,
                                                    "redirect_uri": redirect, "client_id": reg["client_id"],
                                                    "code_verifier": verifier}).json()

    async def session() -> dict[str, Any]:
        import httpx2
        from mcp.client.session import ClientSession
        from mcp.client.streamable_http import streamable_http_client

        headers = {"Authorization": f"Bearer {tok['access_token']}"}
        async with (httpx2.AsyncClient(headers=headers, timeout=60) as hc,
                    streamable_http_client(f"{base}/mcp", http_client=hc) as (read, write),
                    ClientSession(read, write) as s):
            await s.initialize()
            tools = sorted(t.name for t in (await s.list_tools()).tools)
            overview = await s.call_tool("insights.overview", {})
            act = await s.call_tool("comms.send_whatsapp", {
                "customer_id": st["customer_id"], "debit_id": st["debit_id"],
                "text": "Hello Asha, a quick note about your Chai Club payment."})
            return {"granted_scope": tok.get("scope"), "tools_visible": len(tools),
                    "overview_status": (overview.structured_content or {}).get("status"),
                    "act_without_scope_refused": act.is_error, "refusal": act.content[0].text[:160]}

    rep = _report()
    rep["mcp"] = asyncio.run(session())
    _save(rep)
    _say("MCP: an external AI app connected (owner granted read only)", rep["mcp"])


def a2a_only() -> None:
    st = json.loads(B3.read_text(encoding="utf-8"))
    owner = httpx.Client(base_url=API, headers={"Authorization": f"Bearer {st['api_keys']['owner']}"}, timeout=120)
    rep = _report()
    rep["a2a"] = asyncio.run(_a2a(owner, st))
    _save(rep)
    _say("A2A: a partner agent asked about a subscription", rep["a2a"])


def status() -> None:
    st = json.loads(B3.read_text(encoding="utf-8"))
    owner = httpx.Client(base_url=API, headers={"Authorization": f"Bearer {st['api_keys']['owner']}"}, timeout=60)
    rep = _report()
    out: dict[str, Any] = {}
    if "checkout" in rep:
        out["checkout"] = _ok(owner.get(f"/v1/checkout-sessions/{rep['checkout']['session_id']}"))
    if "receivables" in rep:
        out["invoices"] = [i for i in _ok(owner.get("/v1/invoices"))["items"]
                           if i["invoice_id"] in rep["receivables"]["invoices"]]
    out["conversations"] = _ok(owner.get("/v1/conversations"))
    _say("Live workflows so far", out)


if __name__ == "__main__":
    commands = {"live": live, "history": history, "status": status, "a2a": a2a_only, "mcp": mcp_only}
    commands[sys.argv[1] if len(sys.argv) > 1 else "live"]()
