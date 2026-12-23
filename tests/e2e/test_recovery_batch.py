"""Recovery Command Centre end to end (P8.5, ADR-0021) — the brief's bar on a real pipeline:

declined debits arrive as signed provider webhooks → the queue ranks them → the operator previews every message and
its compliance decision → launches a batch with a randomised holdout → RecoveryBatchWorkflow sends payment links
through the MCP gateway (consent enforced: no-consent customers are refused) → customers pay → the proof report
shows verified money recovered, treatment vs holdout, every action, and an intact audit chain. Plus: the stop
button, and a person replying from the inbox through the same gateway.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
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
from nirantar.core.ids import new_id
from nirantar.core.money import Money
from nirantar.db.session import tenant_tx
from nirantar.mcp.gateway import ToolGateway
from nirantar.mcp.tools import AGENT_SCOPES, TOOLS
from nirantar.payments.ingress import ingest_webhook
from nirantar.payments.processing import process_raw_event
from nirantar.payments.providers.mock import MockProvider
from nirantar.recovery import batch
from nirantar.security.keys import create_principal, issue_api_key
from nirantar.workflows.recovery import RecoveryBatchWorkflow, batch_workflow_id
from nirantar.workflows.recovery_activities import RecoveryActivities, RecoveryDeps
from tests.replay.capture import capture

pytestmark = pytest.mark.integration
QUEUE = "recovery-batch-test"
N, NO_CONSENT = 40, 4


def _midday_zone() -> str:
    """An IANA zone where it is around noon now, so contact windows are open (Etc/GMT signs are inverted)."""
    offset = 12 - datetime.now(UTC).hour
    offset = offset - 24 if offset > 14 else offset + 24 if offset < -12 else offset
    return "Etc/GMT" if offset == 0 else f"Etc/GMT{'-' if offset > 0 else '+'}{abs(offset)}"


def _deliver(engine: Engine, mock: MockProvider, tenant: str, kind: str, payment: Any) -> None:
    headers, body = mock.webhook_for(kind, "payment", MockProvider.payment_entity(payment))
    res = ingest_webhook(engine, mock, tenant, headers, body)
    process_raw_event(engine, mock, tenant, str(res.raw_event_id))


@pytest.fixture()
def merchant(app_engine: Engine, owner_engine: Engine) -> Iterator[dict[str, Any]]:
    """40 subscribers whose ₹499 debit was declined today (real webhook pipeline); 4 never gave WhatsApp consent."""
    tenant, mock, sink, zone = new_id("ten"), MockProvider(webhook_secret="whsec_rb"), MockCommsSink(), _midday_zone()
    subs: dict[str, str] = {}
    with tenant_tx(tenant, app_engine) as c:
        create_tenant(c, tenant, "Recovery merchant (synthetic)", {"segments": ["subscription"], "synthetic": True})
        connect_provider(c, tenant, "mock", "test", "literal:unused", "literal:whsec_rb")
        for i in range(N):
            cust = create_customer(c, tenant, NewCustomer(f"rb{i}", f"Cust {i}", f"+9190001{i:05d}", None,
                                                          ("en", "hi", "te")[i % 3],
                                                          consents={"whatsapp": i >= NO_CONSENT, "sms": True}))
            c.execute(text("UPDATE billing.customers SET timezone=:z WHERE customer_id=:c"), {"z": zone, "c": cust})
            psub = mock.add_subscription(cust, Money.of("499"))
            sub = create_subscription(c, tenant, cust, "mock", psub, Money.of("499"))
            schedule_debit(c, tenant, sub, datetime.now(UTC).date(), datetime.now(UTC) - timedelta(days=3))
            subs[cust] = psub
    for psub in subs.values():
        _deliver(app_engine, mock, tenant, "payment.failed",
                 mock.charge(psub, succeed=False, error_code="BAD_REQUEST_ERROR"))
    # the provider has run out of its own retries for these (subscription.halted): recovery is now Nirantar's job —
    # while it is still retrying, a batch link would risk a double charge and is refused (ADR-0031)
    with tenant_tx(tenant, app_engine) as c:
        c.execute(text("UPDATE billing.subscriptions SET status='halted'"))
    pid = create_principal(app_engine, tenant, "ops-owner", "user", ["owner"])
    key = issue_api_key(app_engine, tenant, pid).plaintext
    yield {"tenant": tenant, "mock": mock, "sink": sink, "subs": subs, "key": key,
           "no_consent": set(list(subs)[:NO_CONSENT])}


def _app(app_engine: Engine, owner_engine: Engine, m: dict[str, Any], **extra: Any) -> Any:
    gw = ToolGateway(app_engine, TOOLS, AGENT_SCOPES, {"engine": app_engine, "provider": m["mock"],
                                                       "comms": m["sink"]})
    return create_app(Services(engine=app_engine, owner_engine=owner_engine,
                               extra={"recovery_gateway": gw, "operator_gateway": gw, "task_queue": QUEUE, **extra}))


@pytest.mark.asyncio
async def test_batch_recovers_verified_money_against_a_holdout(app_engine: Engine, owner_engine: Engine,
                                                               merchant: dict[str, Any],
                                                               record_property: Callable[[str, int], None]) -> None:
    from temporalio.testing import WorkflowEnvironment
    from temporalio.worker import Worker

    m, t = merchant, merchant["tenant"]
    env = await WorkflowEnvironment.start_time_skipping()
    try:
        app = _app(app_engine, owner_engine, m, temporal=env.client)
        h = {"Authorization": f"Bearer {m['key']}"}
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as api:
            # ---- the queue: every declined debit, ranked, honest about having no recovery history yet
            q = (await api.get("/v1/recovery/queue", headers=h)).json()
            failed = [x for x in q["items"] if x["kind"] == "failed_debit"]
            assert len(failed) == N and {x["state"] for x in failed} == {"stalled"}
            assert all(x["probability"] is None and x["action"] == "payment_link_whatsapp" for x in failed)
            ids = [x["item_id"] for x in failed]

            # ---- dry run: the exact message, and the Guardian refuses the customers without WhatsApp consent
            plan = (await api.post("/v1/recovery/plan", json={"item_ids": ids}, headers=h)).json()
            assert plan["counts"]["ALLOW"] == N - NO_CONSENT and plan["counts"]["DENY"] == NO_CONSENT
            assert all("₹499.00" in p["message"] and "{link}" in p["message"] for p in plan["items"])
            assert m["sink"].messages == []                                            # a preview sends nothing

            # ---- launch: 25% randomised holdout, 3-day measurement window
            async with Worker(env.client, task_queue=QUEUE, workflows=[RecoveryBatchWorkflow],
                              activities=RecoveryActivities(RecoveryDeps(app_engine, m["mock"], m["sink"])).all(),
                              activity_executor=ThreadPoolExecutor(8)):
                r = await api.post("/v1/recovery/batches", headers=h, json={
                    "item_ids": ids, "name": "Declined today", "holdout_pct": 25, "window_days": 3})
                assert r.status_code == 200, r.text
                launched = r.json()
                bid = launched["batch_id"]
                assert launched["arms"]["holdout"] > 0 and launched["arms"]["treatment"] > 0
                again = await api.post("/v1/recovery/plan", json={"item_ids": ids[:1]}, headers=h)
                assert again.status_code == 422                                       # one batch per item

                handle = env.client.get_workflow_handle(batch_workflow_id(t, bid))
                for _ in range(100):
                    if (await handle.query(RecoveryBatchWorkflow.status))["done"] == launched["arms"]["treatment"]:
                        break
                    await env.sleep(timedelta(seconds=5))
                with tenant_tx(t, app_engine) as c:
                    items = {r.customer_id: r for r in c.execute(text(
                        "SELECT customer_id, arm, state FROM ops.recovery_batch_items WHERE batch_id=:b"), {"b": bid})}
                treated = {cu for cu, r in items.items() if r.arm == "treatment"}
                holdout = {cu for cu, r in items.items() if r.arm == "holdout"}
                sent_to = {msg.to_ref for msg in m["sink"].messages}
                assert sent_to == {cu for cu in treated if cu not in m["no_consent"]}  # never holdout, never no-consent
                assert all(items[cu].state == "denied" for cu in treated & m["no_consent"])
                assert all("₹499.00" in msg.text and "https://mock.pay/" in msg.text for msg in m["sink"].messages)

                # ---- customers respond: half the messaged customers pay their link; one holdout pays by itself
                links = {lk.url: lk.link_id for lk in m["mock"].links.values()}
                payers = sorted(sent_to)[::2]
                for msg in m["sink"].messages:
                    if msg.to_ref in payers:
                        url = next(u for u in links if u in msg.text)
                        _deliver(app_engine, m["mock"], t, "payment.captured", m["mock"].pay_link(links[url]))
                self_payer = sorted(holdout)[0]
                _deliver(app_engine, m["mock"], t, "payment.captured",
                         m["mock"].charge(m["subs"][self_payer], succeed=True))

                live = (await api.get(f"/v1/recovery/batches/{bid}", headers=h)).json()
                assert live["batch"]["status"] == "running"
                assert live["recovered"]["treatment"]["value_minor"] == 49_900 * len(payers)

                await env.sleep(timedelta(days=3, hours=1))
                result = await handle.result()
                await capture(handle, "RecoveryBatchWorkflow")
            assert result["status"] == "completed"

            # ---- the proof
            report = (await api.get(f"/v1/recovery/batches/{bid}", headers=h)).json()
            assert report["batch"]["status"] == "completed" and report["audit"]["valid"]
            assert report["recovered"]["treatment"] == {"customers": len(treated), "recovered": len(payers),
                                                        "value_minor": 49_900 * len(payers)}
            assert report["recovered"]["holdout"]["recovered"] == 1
            assert set(report["statistics"]["arms"]) == {"treatment", "holdout"}
            sends = [a for a in report["actions"] if a["tool_name"] == "comms.send_whatsapp"]
            assert len([a for a in sends if a["status"] == "executed"]) == len(sent_to)
            assert all(a["policy_decision"] == "DENY" for a in sends if a["status"] == "denied")
            record_property("dispatches", len(sent_to))
            for arm in ("treatment", "holdout"):
                money = report["financial_evidence"]["arms"][arm]
                assert money["retained_minor"] == report["recovered"][arm]["value_minor"]
                assert money["settled_minor"] == 0 and money["review_count"] == 0
                for field in ("customers", "recovered"):
                    record_property(f"{arm}_{field}", report["recovered"][arm][field])
                for field in ("eligible_minor", "retained_minor", "settled_minor"):
                    record_property(f"{arm}_{field}", money[field])
            assert report["financial_evidence"]["bank_confirmed_minor"] is None
            with tenant_tx(t, app_engine) as c:
                outcomes = c.execute(text(
                    "SELECT count(*), sum(value_minor) FROM experiments.outcomes WHERE experiment_id=:e AND verified"),
                    {"e": report["batch"]["experiment_id"]}).one()
            assert outcomes[0] == len(payers) + 1 and outcomes[1] == 49_900 * (len(payers) + 1)
            listed = (await api.get("/v1/recovery/batches", headers=h)).json()["items"]
            assert listed[0]["batch_id"] == bid and listed[0]["status"] == "completed"
            costs = f"/v1/recovery/batches/{bid}/costs"
            payload = {"channel_minor": 100, "operator_minor": 200, "inference_minor": 50,
                       "evidence_sha256": "a" * 64}
            assert report["financial_evidence"]["operations"]["cost_per_recovered_rupee"] is None
            viewer = create_principal(app_engine, t, "reader", "user", ["viewer"])
            vh = {"Authorization": "Bearer " + issue_api_key(app_engine, t, viewer).plaintext}
            assert (await api.post(costs, headers=vh, json=payload)).status_code == 403
            assert (await api.post(costs, headers=h, json=dict(payload, operator_minor=-1))).status_code == 422
            first = (await api.post(costs, headers=h, json=payload)).json()
            assert first["total_minor"] == 350
            assert (await api.post(costs, headers=h, json=payload)).json() == first
            corrected = dict(payload, inference_minor=100, evidence_sha256="b" * 64)
            assert (await api.post(costs, headers=h, json=corrected)).status_code == 409
            corrected["replaces"] = first["receipt"]
            assert (await api.post(costs, headers=h, json=corrected)).json()["total_minor"] == 400
            assert (await api.post(costs, headers=h, json=payload)).json()["current"] is False
            saved = (await api.get(f"/v1/recovery/batches/{bid}", headers=h)).json()
            assert saved["audit"]["valid"] and saved["audit"]["records"] == report["audit"]["records"] + 2
            op = saved["financial_evidence"]["operations"]
            assert op["cost_per_recovered_rupee"] == pytest.approx(400 / (49_900 * len(payers)))
    finally:
        await env.shutdown()


def test_retired_prediction_cannot_trigger_notice(app_engine: Engine, merchant: dict[str, Any]) -> None:
    import numpy as np

    from nirantar.features.definitions import CATEGORICAL, FEATURE_SET_ID, NUMERIC
    from nirantar.ml.models.m1_tenant import MODEL_NAME
    from nirantar.ml.router import ModelRouter
    from nirantar.ml.tenant_training import registry_name

    class ControlledEstimator:
        def predict_proba(self, _: Any) -> Any:
            return np.array([[0.1, 0.9]])

    m, t, now = merchant, merchant["tenant"], datetime.now(UTC)
    with tenant_tx(t, app_engine) as c:
        customer = next(x for x in m["subs"] if x not in m["no_consent"])
        debit, sub = c.execute(text("UPDATE billing.debits SET status='scheduled' WHERE customer_id=:cu "
                                    "RETURNING debit_id,subscription_id"), {"cu": customer}).one()
        c.execute(text(
            "INSERT INTO ai.model_versions (tenant_id,model_name,version,registry_name,stage,feature_set,"
            "algorithm,data_source,metrics,baseline,gates,training,trained_at,stage_changed_at) "
            "VALUES (:t,:m,'1',:r,'champion',:fs,'gbm','synthetic','{}','{}','{}','{}',:n,:n)"),
            {"t": t, "m": MODEL_NAME, "r": registry_name(t), "fs": FEATURE_SET_ID, "n": now})
        router = ModelRouter(loader=lambda *_: ControlledEstimator())
        decision = router.score(c, t, subject_id=debit, entity_id=sub, now=now,
                                features=dict.fromkeys(NUMERIC + CATEGORICAL, 0))
        assert decision.served_by == "champion"
        assert not batch.queue.current_notice(c, t, debit, decision.prediction_id, now - timedelta(seconds=1))
        assert not batch.queue.current_notice(c, t, debit, "wrong_prediction", now)
        assert not batch.queue.current_notice(c, new_id("ten"), debit, decision.prediction_id, now)
        item = next(i for i in batch.queue.build(c, now)["items"] if i["subject_id"] == debit)
        assert item["prediction_id"] == decision.prediction_id
        # Simulate a mode change only inside this test transaction. No provider call.
        snapshot = c.begin_nested()
        connect_provider(c, t, "mock", "live", "env:unused", "env:unused")
        assert not batch.queue.current_notice(c, t, debit, decision.prediction_id, now)
        snapshot.rollback()
        c.execute(text("UPDATE ai.model_versions SET registry_name='different_merchant' WHERE tenant_id=:t"), {"t": t})
        assert not batch.queue.current_notice(c, t, debit, decision.prediction_id, now)
        c.execute(text("UPDATE ai.model_versions SET registry_name=:r WHERE tenant_id=:t"),
                  {"t": t, "r": registry_name(t)})
    run = batch.launch(app_engine, t, [item["item_id"]], name="rollback", holdout_bp=0,
                       window_days=1, actor="user:test", now=now)
    with tenant_tx(t, app_engine) as c:
        c.execute(text("UPDATE ai.model_versions SET stage='retired' WHERE tenant_id=:t"), {"t": t})
        assert all(i["subject_id"] != debit for i in batch.queue.build(c, now)["items"])
    gw = ToolGateway(app_engine, TOOLS, AGENT_SCOPES, {"engine": app_engine, "provider": m["mock"],
                                                       "comms": m["sink"]})
    result = batch.execute_item(app_engine, gw, t, run["batch_id"], item["item_id"], now)
    assert result["state"] == "skipped" and "risk decision" in result["why"]
    assert not m["sink"].messages
    with tenant_tx(t, app_engine) as c:
        features = dict.fromkeys(NUMERIC + CATEGORICAL, 0.0)
        features["smoothed_fail_rate"] = 0.6
        later = now + timedelta(seconds=1)
        prior = router.score(c, t, subject_id=debit, entity_id=sub, now=later, features=features)
        assert prior.served_by == "prior"
        assert batch.queue.current_notice(c, t, debit, prior.prediction_id, later)
        features["smoothed_fail_rate"] = 0.05
        latest = later + timedelta(seconds=1)
        router.score(c, t, subject_id=debit, entity_id=sub, now=latest, features=features)
        assert not batch.queue.current_notice(c, t, debit, prior.prediction_id, latest)
        assert all(i["subject_id"] != debit for i in batch.queue.build(c, latest)["items"])


def test_stale_failed_status_cannot_trigger_contact(app_engine: Engine, merchant: dict[str, Any]) -> None:
    m, t, now = merchant, merchant["tenant"], datetime.now(UTC)
    with tenant_tx(t, app_engine) as c:
        chosen = [x for x in batch.queue.build(c, now)["items"]
                  if x["kind"] == "failed_debit" and x["customer_id"] not in m["no_consent"]][:3]
    ids = [x["item_id"] for x in chosen]
    out = batch.launch(app_engine, t, ids, name="stale status", holdout_bp=0, window_days=2, actor="user:test", now=now)
    gw = ToolGateway(app_engine, TOOLS, AGENT_SCOPES, {"engine": app_engine, "provider": m["mock"],
                                                       "comms": m["sink"]})
    with tenant_tx(t, app_engine) as c:
        for item, status in zip(chosen, ("authorized", "captured", "refunded"), strict=True):
            assert c.execute(text("UPDATE billing.payments SET status=:s WHERE debit_id=:d"),
                             {"s": status, "d": item["subject_id"]}).rowcount == 1
        assert set(ids).isdisjoint(x["item_id"] for x in batch.queue.build(c, now)["items"])
    for item_id in ids:
        result = batch.execute_item(app_engine, gw, t, out["batch_id"], item_id, now)
        assert result["state"] == "skipped" and "no longer eligible" in result["why"]
    assert not m["sink"].messages
    with tenant_tx(t, app_engine) as c:
        assert c.scalar(text("SELECT count(*) FROM ops.actions WHERE agent_id=:a"), {"a": batch.AGENT}) == 0


def test_stop_button_skips_remaining_items(app_engine: Engine, merchant: dict[str, Any]) -> None:
    m, t, now = merchant, merchant["tenant"], datetime.now(UTC)
    with tenant_tx(t, app_engine) as c:
        ids = [x["item_id"] for x in batch.queue.build(c, now)["items"] if x["customer_id"] not in m["no_consent"]][:10]
    out = batch.launch(app_engine, t, ids, name="stop me", holdout_bp=0, window_days=2, actor="user:test", now=now)
    gw = ToolGateway(app_engine, TOOLS, AGENT_SCOPES, {"engine": app_engine, "provider": m["mock"],
                                                       "comms": m["sink"]})
    first, *rest = batch.treatment_items(app_engine, t, out["batch_id"])
    assert batch.execute_item(app_engine, gw, t, out["batch_id"], first, now)["state"] == "executed"
    stopped = batch.stop(app_engine, t, out["batch_id"], "user:test", now)
    assert stopped["skipped"] == len(rest)
    assert batch.execute_item(app_engine, gw, t, out["batch_id"], rest[0], now)["state"] == "stopped"
    assert len(m["sink"].messages) == 1                                         # nothing sent after the stop
    report = batch.measure_and_close(app_engine, t, out["batch_id"], now)
    assert report["batch"]["status"] == "stopped" and report["states"]["stopped"] == len(rest)
    with pytest.raises(batch.BatchError):
        batch.stop(app_engine, t, out["batch_id"], "user:test", now)


@pytest.mark.asyncio
async def test_operator_reply_goes_through_the_gateway(app_engine: Engine, owner_engine: Engine,
                                                       merchant: dict[str, Any]) -> None:
    m = merchant
    cust = sorted(set(m["subs"]) - m["no_consent"])[0]
    app = _app(app_engine, owner_engine, m)
    h = {"Authorization": f"Bearer {m['key']}"}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as api:
        ok = await api.post(f"/v1/conversations/{cust}/reply", headers=h,
                            json={"text": "Hi, your ₹499.00 payment can be done any time this week. Thank you!"})
        assert ok.status_code == 200, ok.text
        wrong = await api.post(f"/v1/conversations/{cust}/reply", headers=h,
                               json={"text": "Please pay ₹4,990.00 today."})
        assert wrong.status_code == 409 and "not an amount this customer owes" in wrong.text
        rude = await api.post(f"/v1/conversations/{cust}/reply", headers=h,
                              json={"text": "Pay now or we will send recovery agents to your home and inform your family."})
        assert rude.status_code == 409                                       # conduct rules apply to people too
    assert [msg.to_ref for msg in m["sink"].messages] == [cust]
    with tenant_tx(m["tenant"], app_engine) as c:
        row = c.execute(text("SELECT agent_id, params->>'operator' AS op, status FROM ops.actions WHERE "
                             "tool_name='comms.operator_reply' AND status='executed'")).one()
    assert row.agent_id == "human_operator" and row.op.startswith("user:")


def test_batch_proof_respects_window_and_freezes_on_close(app_engine: Engine, merchant: dict[str, Any]) -> None:
    tenant, mock = merchant["tenant"], merchant["mock"]
    now = datetime.now(UTC)
    with tenant_tx(tenant, app_engine) as c:
        items = batch.queue.build(c, now)["items"][:2]
    launched = batch.launch(app_engine, tenant, [i["item_id"] for i in items], name="cutoff",
                            holdout_bp=0, window_days=1, actor="user:test", now=now)
    bid = launched["batch_id"]
    end = now + timedelta(days=1)
    gateway = ToolGateway(app_engine, TOOLS, AGENT_SCOPES, {"engine": app_engine, "provider": mock,
                                                       "comms": merchant["sink"]})
    assert batch.execute_item(app_engine, gateway, tenant, bid, items[0]["item_id"], end)["state"] == "stopped"
    assert merchant["sink"].messages == []
    for item, paid_at in zip(items, [end - timedelta(seconds=1), end], strict=True):
        payment = mock.charge(merchant["subs"][item["customer_id"]], succeed=True)
        _deliver(app_engine, mock, tenant, "payment.captured", payment)
        with tenant_tx(tenant, app_engine) as c:
            c.execute(text("UPDATE billing.payments SET capture_observed_at=:ts WHERE debit_id=:d AND status='captured'"),
                      {"ts": paid_at, "d": item["subject_id"]})
    report = batch.measure_and_close(app_engine, tenant, bid, end)
    import csv
    import io

    with tenant_tx(tenant, app_engine) as c:
        exported = list(csv.DictReader(io.StringIO(batch.export_csv(c, tenant, bid))))
    assert sum(int(row["recovered_minor"]) for row in exported) == 49_900
    assert len([row for row in exported if row["payment_status"] == "captured"]) == 2
    assert report["recovered"]["treatment"] == {"customers": 2, "recovered": 1, "value_minor": 49_900}
    money = report["financial_evidence"]["arms"]["treatment"]
    assert money["eligible_minor"] == 99_800
    assert money["retained_minor"] == 49_900 and money["settled_minor"] == 0
    assert report["financial_evidence"]["bank_confirmed_minor"] is None
    for item in report["items"]:
        captured = [p for p in item["payment_evidence"] if p["status"] == "captured"]
        assert len(captured) == 1
        assert captured[0]["amount_minor"] == 49_900
        assert captured[0]["currency"] == "INR"
        assert captured[0]["provider_payment_id"]
        assert captured[0]["raw_event_id"]
        assert captured[0]["first_observed_at"]
    with tenant_tx(tenant, app_engine) as c:
        c.execute(text("UPDATE billing.payments SET capture_observed_at=:ts WHERE debit_id=:d AND status='captured'"),
                  {"ts": end - timedelta(seconds=5), "d": items[1]["subject_id"]})
        assert batch.proof(c, tenant, bid)["recovered"] == report["recovered"]
        from nirantar.api.queries import debit_detail, overview
        from nirantar.experiments import service as experiments

        # A second experiment observing the same debit must not double the merchant's total.
        other = experiments.create_experiment(c, tenant, "overlap", {"treatment": 10000}, holdout_bp=0)
        experiments.record_outcome(c, tenant, other, items[0]["customer_id"], items[0]["subject_id"],
                                   "recovered", 49_900, True, end)
        assert overview(c, end)["recovered"] == {"count": 1, "amount_minor": 49_900}
        from nirantar.mcp.copilot_reads import t_recovery_trend

        trend = t_recovery_trend(c, tenant, end, {})["verified_recovered_by_day"]
        assert len(trend) == 1 and trend[0]["recovered"] == 1 and trend[0]["recovered_minor"] == 49_900
        captured_id = next(i["attributed_payment_id"] for i in report["items"] if i["recovered"])
        debit_id = items[0]["subject_id"]
        detail = debit_detail(c, debit_id)
        assert detail and detail["financial_evidence"]["state"] == "capture_only"

    from nirantar.payments.settlements import snapshot

    reference = next(p["provider_payment_id"] for i in report["items"] if i["recovered"]
                     for p in i["payment_evidence"] if p["status"] == "captured")

    class StatementFixture:
        name = "mock"

        def settlement_report(self, year: int, month: int) -> list[dict[str, Any]]:
            return [dict(type="payment", entity_id=reference, amount=49_900, currency="INR",
                         settlement_id="controlled", settlement_utr="controlled-utr", settled=True,
                         debit=0, credit=49_800, fee=100, tax=0)]

    statement = snapshot(app_engine, tenant, StatementFixture(), end.year, end.month)
    with tenant_tx(tenant, app_engine) as c:
        detail = debit_detail(c, debit_id)
        assert detail
        proof = detail["financial_evidence"]
        assert proof["settlement_snapshot_id"] == statement["snapshot_id"]
        assert proof["state"] == "settled" and proof["settled_minor"] == 49_900
        assert proof["bank_confirmed_minor"] is None
        assert batch.proof(c, tenant, bid)["financial_evidence"]["arms"]["treatment"]["settled_minor"] == 49_900
        c.execute(text("UPDATE billing.payments SET status='refunded' WHERE payment_id=:id"), {"id": captured_id})
        detail = debit_detail(c, debit_id)
        assert detail and detail["financial_evidence"]["state"] == "review"
        assert detail["financial_evidence"]["settled_minor"] is None
        revised = batch.proof(c, tenant, bid)
        assert revised["recovered"] == report["recovered"]
        assert revised["financial_evidence"]["arms"]["treatment"]["retained_minor"] == 0
        assert revised["financial_evidence"]["arms"]["treatment"]["review_count"] == 1
        assert overview(c, end)["recovered"] == {"count": 0, "amount_minor": 0}
        assert not t_recovery_trend(c, tenant, end, {})["verified_recovered_by_day"]


def test_stop_during_link_creation_suppresses_message(app_engine: Engine, merchant: dict[str, Any],
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    tenant = merchant["tenant"]
    now = datetime.now(UTC)
    with tenant_tx(tenant, app_engine) as conn:
        item_id = batch.queue.build(conn, now)["items"][0]["item_id"]
    campaign = batch.launch(app_engine, tenant, [item_id], name="stop during dispatch",
                            holdout_bp=0, window_days=1, actor="user:test", now=now)
    batch_id = campaign["batch_id"]
    mock = merchant["mock"]
    create_link = mock.create_payment_link

    def create_then_stop(request: Any) -> Any:
        link = create_link(request)
        batch.stop(app_engine, tenant, batch_id, "user:test", now)
        return link

    monkeypatch.setattr(mock, "create_payment_link", create_then_stop)
    gateway = ToolGateway(app_engine, TOOLS, AGENT_SCOPES, {"engine": app_engine, "provider": mock,
                                                          "comms": merchant["sink"]})
    result = batch.execute_item(app_engine, gateway, tenant, batch_id, item_id, now)
    assert result == {"state": "stopped", "why": "batch stopped or expired"}
    assert merchant["sink"].messages == []


def test_promise_during_link_creation_pauses_batch(app_engine: Engine, merchant: dict[str, Any],
                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    tenant, mock, now = merchant["tenant"], merchant["mock"], datetime.now(UTC)
    with tenant_tx(tenant, app_engine) as c:
        item = next(x for x in batch.queue.build(c, now)["items"] if x["customer_id"] not in merchant["no_consent"])
    campaign = batch.launch(app_engine, tenant, [item["item_id"]], name="promise during dispatch",
                            holdout_bp=0, window_days=1, actor="user:test", now=now)
    create_link = mock.create_payment_link

    def promise(request: Any) -> Any:
        link = create_link(request)
        with tenant_tx(tenant, app_engine) as c:
            c.execute(text("INSERT INTO ops.promises (tenant_id,promise_id,debit_id,customer_id,source,status,created_at)"
                           " VALUES (:t,'promise',:d,:c,'operator','open',:n)"),
                      {"t": tenant, "d": item["subject_id"], "c": item["customer_id"], "n": now})
        return link

    monkeypatch.setattr(mock, "create_payment_link", promise)
    gateway = ToolGateway(app_engine, TOOLS, AGENT_SCOPES, {"engine": app_engine, "provider": mock,
                                                           "comms": merchant["sink"]})
    result = batch.execute_item(app_engine, gateway, tenant, campaign["batch_id"], item["item_id"], now)
    assert result["state"] == "skipped" and "promise" in result["why"]
    assert merchant["sink"].messages == []
