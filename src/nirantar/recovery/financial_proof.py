"""Current evidence alongside the immutable batch outcome. Amounts are INR principal, excluding fees."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Connection, text

_MATCHED_PAYMENTS = text("""
        WITH subjects AS (
          SELECT item_id,tenant_id,subject_id,customer_id FROM ops.recovery_batch_items
          WHERE tenant_id=:t AND batch_id=:batch
          UNION ALL
          SELECT debit_id,tenant_id,debit_id,customer_id FROM billing.debits
          WHERE tenant_id=:t AND debit_id=:debit
        ), latest AS (
          SELECT DISTINCT ON (provider,year,month) provider,report,snapshot_id
          FROM billing.settlement_snapshots WHERE tenant_id=:t
          ORDER BY provider,year,month,created_at DESC,snapshot_id DESC
        ), entries AS (
          SELECT provider,snapshot_id,e FROM latest CROSS JOIN LATERAL jsonb_array_elements(report->'items') e
          WHERE e->>'type'='payment'
        )
        SELECT i.item_id,p.payment_id,p.provider,p.provider_payment_id,p.amount_minor,p.currency,p.status,
          (SELECT jsonb_agg(jsonb_build_object('id',refund_id,'status',status,
                                              'amount',amount_minor,'currency',currency))
           FROM billing.refund_observations f WHERE f.tenant_id=p.tenant_id AND f.provider=p.provider
           AND f.provider_payment_id=p.provider_payment_id) refunds,
          (SELECT array_agg(status) FROM billing.disputes d WHERE d.tenant_id=p.tenant_id
           AND d.provider=p.provider AND d.provider_payment_id=p.provider_payment_id) disputes,
          (SELECT jsonb_agg(jsonb_build_object('entry',e,'snapshot',snapshot_id)) FROM entries s
           WHERE s.provider=p.provider AND e->>'entity_id'=p.provider_payment_id) settlements
        FROM subjects i JOIN billing.debits b ON b.tenant_id=i.tenant_id AND b.debit_id=i.subject_id
        JOIN billing.subscriptions sub ON sub.tenant_id=b.tenant_id AND sub.subscription_id=b.subscription_id
          AND sub.customer_id=b.customer_id AND b.customer_id=i.customer_id
        JOIN billing.payments p ON p.tenant_id=i.tenant_id AND p.debit_id=b.debit_id AND p.provider=sub.provider
          AND p.provider_payment_id=b.provider_payment_id
        WHERE i.tenant_id=:t AND b.status='succeeded' AND b.currency=p.currency
          AND b.amount_minor=p.amount_minor AND p.customer_id=i.customer_id
          AND (CAST(:start AS timestamptz) IS NULL OR
               coalesce(p.capture_observed_at,p.provider_created_at,p.created_at)>=:start)
          AND (CAST(:end AS timestamptz) IS NULL OR
               coalesce(p.capture_observed_at,p.provider_created_at,p.created_at)<:end)
    """)


def debit_evidence(c: Connection, debit: dict[str, Any]) -> dict[str, Any]:
    """Current principal only. This does not attribute the payment to a campaign."""
    proof: dict[str, Any] = {
        "state": "no_verified_capture", "currency": debit["currency"], "provider": None,
        "retained_minor": None, "settled_minor": None, "bank_confirmed_minor": None,
        "payment_id": None, "settlement_snapshot_id": None,
    }
    if debit["status"] != "succeeded":
        return proof
    matches = c.execute(_MATCHED_PAYMENTS, {
        "t": debit["tenant_id"], "debit": debit["debit_id"], "batch": None, "start": None, "end": None,
    }).mappings().all()
    if len(matches) != 1:
        return proof | {"state": "review"}
    payment = matches[0]
    state, retained, snapshot = classify(payment, debit["amount_minor"])
    return proof | {
        "state": state, "provider": payment["provider"], "retained_minor": retained,
        "settled_minor": retained if state == "settled" else None,
        "payment_id": payment["payment_id"], "settlement_snapshot_id": snapshot,
    }


def current_evidence(c: Connection, tenant: str, batch: str, rows: list[dict[str, Any]],
                     start: datetime, end: datetime, costs: list[dict[str, Any]]) -> dict[str, Any]:
    totals = {arm: dict(eligible_minor=0, gross_minor=0, retained_minor=0, settled_minor=0,
                        review_count=0, disputed_count=0, capture_count=0)
              for arm in ("treatment", "holdout")}
    items = {r["item_id"]: r for r in rows if r["kind"] != "mandate"}
    for r in items.values():
        arm = totals[r["arm"]]
        arm["eligible_minor"] += r["amount_minor"]
        arm["gross_minor"] += r["value_minor"]
        r["financial_state"] = "review" if r["value_minor"] else "no_attributed_capture"
    # Only the specific capture that paid this debit can contribute. A later out-of-window
    # payment, a separate holdout or a duplicate settlement snapshot cannot increase value.
    records = c.execute(_MATCHED_PAYMENTS, {
        "t": tenant, "batch": batch, "debit": None, "start": start, "end": end,
    }).mappings()
    candidates: dict[str, list[Any]] = {}
    for record in records:
        candidates.setdefault(record["item_id"], []).append(record)
    for key, r in items.items():
        if not r["value_minor"]:
            continue
        arm = totals[r["arm"]]
        matches = candidates.get(key, [])
        if len(matches) != 1:
            arm["review_count"] += 1
            continue
        p = matches[0]
        state, retained, snapshot = classify(p, r["value_minor"])
        r.update(financial_state=state, retained_minor=retained, settlement_snapshot_id=snapshot,
                 attributed_payment_id=p["payment_id"])
        arm["capture_count"] += 1
        arm["disputed_count"] += int(bool(p["disputes"]))
        arm["review_count"] += int(state == "review")
        arm["retained_minor"] += retained or 0
        if state == "settled":
            arm["settled_minor"] += retained or 0
    op = operations(c, tenant, batch, start, end)
    treatment = totals["treatment"]
    retained = treatment["retained_minor"]
    if costs:
        op.update(cost_receipt=costs[-1]["receipt"], attested_cost_minor=costs[-1]["total_minor"])
        if retained > 0 and not treatment["review_count"]:
            op["cost_per_recovered_rupee"] = costs[-1]["total_minor"] / retained
    op["dispute_rate"] = (treatment["disputed_count"] / treatment["capture_count"]
                          if treatment["capture_count"] else None)
    return {"currency": "INR", "arms": totals, "bank_confirmed_minor": None, "operations": op}


def operations(c: Connection, tenant: str, batch: str, start: datetime, end: datetime) -> dict[str, Any]:
    """Unique WhatsApp recipients and debit-level operational outcomes. Never infer delivery from dispatch."""
    raw = c.execute(text("""
        WITH cohort AS (
          SELECT * FROM ops.recovery_batch_items WHERE tenant_id=:t AND batch_id=:b AND arm='treatment'
        ), contacts AS (
          SELECT i.customer_id, min(m.created_at) FILTER (WHERE m.status IN ('read','delivered')) AS first_delivery
          FROM cohort i JOIN ops.actions a ON a.tenant_id=i.tenant_id AND a.action_id=ANY(i.action_ids)
          LEFT JOIN comms.messages m ON m.tenant_id=i.tenant_id AND m.customer_id=i.customer_id
            AND m.message_id=a.provider_request_id AND m.channel='whatsapp' AND m.direction='outbound'
          WHERE a.tool_name='comms.send_whatsapp' AND a.status IN ('executed','failed')
          GROUP BY i.customer_id
        ), messages AS (
          SELECT count(*) AS attempted, count(first_delivery) AS delivered,
            count(*) FILTER (WHERE EXISTS (SELECT 1 FROM comms.messages m WHERE m.tenant_id=:t
              AND m.customer_id=x.customer_id AND m.channel='whatsapp' AND m.direction='inbound'
              AND m.created_at>=x.first_delivery AND m.created_at<:end)) AS responded,
            count(*) FILTER (WHERE u.consents->>'wrong_number'='true') AS flagged_wrong,
            count(*) FILTER (WHERE u.consents->'opted_out' @> '["whatsapp"]'::jsonb) AS flagged_stop
          FROM contacts x JOIN billing.customers u ON u.tenant_id=:t AND u.customer_id=x.customer_id
        ), attempts AS (
          SELECT count(*) AS retries, count(*) FILTER (WHERE a.status='captured' AND EXISTS (
            SELECT 1 FROM billing.payments p JOIN billing.debits d ON d.tenant_id=p.tenant_id
              AND d.debit_id=p.debit_id AND d.provider_payment_id=p.provider_payment_id
            WHERE p.tenant_id=:t AND p.debit_id=a.debit_id AND p.provider_payment_id=a.provider_payment_id
              AND p.status='captured' AND d.status='succeeded' AND p.amount_minor=d.amount_minor
              AND p.currency=d.currency)) AS retry_captures
          FROM billing.debit_attempts a JOIN cohort i ON i.tenant_id=a.tenant_id AND i.subject_id=a.debit_id
          WHERE a.kind='retry' AND a.charged_at>=:start AND a.charged_at<:end
        ), promises AS (
          SELECT count(*) AS matured, count(*) FILTER (WHERE p.status='kept') AS kept
          FROM ops.promises p JOIN cohort i ON i.tenant_id=p.tenant_id AND i.subject_id=p.debit_id
          WHERE p.created_at>=:start AND p.created_at<:end AND p.status!='superseded'
            AND p.promised_date < (least(now(), :end) AT TIME ZONE 'Asia/Kolkata')::date
        ) SELECT * FROM messages CROSS JOIN attempts CROSS JOIN promises
    """), {"t": tenant, "b": batch, "start": start, "end": end}).mappings().one()
    return {**raw, "contact_success_rate": raw.delivered / raw.attempted if raw.attempted else None,
            "inbound_response_rate": raw.responded / raw.delivered if raw.delivered else None,
            "retry_success_rate": raw.retry_captures / raw.retries if raw.retries else None,
            "promise_conversion": raw.kept / raw.matured if raw.matured else None,
            "current_wrong_number_rate": raw.flagged_wrong / raw.attempted if raw.attempted else None,
            "current_opt_out_rate": raw.flagged_stop / raw.attempted if raw.attempted else None,
            "cost_per_recovered_rupee": None}


def classify(p: Any, gross: int) -> tuple[str, int | None, str | None]:
    review = ("review", None, None)
    if p["currency"] != "INR" or p["amount_minor"] != gross or any(s != "won" for s in p["disputes"] or []):
        return review
    refunds = p["refunds"] or []
    amounts: dict[str, int] = {}
    terminal: dict[str, str] = {}
    for f in refunds:
        key, value, status = f["id"], f["amount"], f["status"]
        if (not key or f["currency"] != "INR" or type(value) is not int or value <= 0
                or amounts.setdefault(key, value) != value or status not in ("pending", "processed", "failed")):
            return review
        if status != "pending" and terminal.setdefault(key, status) != status:
            return review
    if amounts.keys() != terminal.keys():
        return review
    amount = sum(amounts[key] for key, status in terminal.items() if status == "processed")
    if p["status"] == "refunded" and amount == gross:
        return "refunded", 0, None
    if p["status"] == "partially_refunded" and 0 < amount < gross:
        return "partially_refunded", gross - amount, None
    if amount or p["status"] != "captured":
        return review
    settlements = p["settlements"] or []
    if not settlements:
        return "capture_only", gross, None
    if len(settlements) != 1:
        return review
    entry = settlements[0]["entry"]
    if (entry.get("local_payment_id") != p["payment_id"] or entry.get("match") != "matched"
            or entry.get("currency") != "INR" or entry.get("amount") != gross):
        return review
    if entry.get("settled") is False:
        return "pending", gross, settlements[0]["snapshot"]
    if entry.get("settled") is not True or not all(isinstance(entry.get(k), str) and entry[k].strip()
                                                  for k in ("settlement_id", "settlement_utr")):
        return review
    return "settled", gross, settlements[0]["snapshot"]
