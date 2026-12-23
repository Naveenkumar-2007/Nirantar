"""Read-only triage for payment claims from calls. Never release holds or credit a debit."""
from __future__ import annotations

from typing import Any

from sqlalchemy import Connection, text


def payment_claims(conn: Connection, tenant: str, limit: int, offset: int) -> dict[str, Any]:
    rows = conn.execute(text("""
        WITH claims AS (
            SELECT c.case_id, c.opened_at, k.call_id, k.customer_id, d.debit_id, d.currency,
                   d.amount_minor, d.provider_payment_id
            FROM ops.cases c
            JOIN comms.calls k ON k.tenant_id=c.tenant_id AND k.call_id=c.summary->>'call_id'
              AND k.customer_id=c.customer_id AND k.outcome='already_paid'
            LEFT JOIN billing.debits d ON d.tenant_id=k.tenant_id AND d.debit_id=k.debit_id
              AND d.customer_id=k.customer_id AND d.debit_id=c.subject_id
            WHERE c.tenant_id=:tenant AND c.kind='collections'
              AND c.summary->'contact_hold'='true'::jsonb
            ORDER BY c.opened_at, c.case_id LIMIT :size OFFSET :offset
        )
        SELECT q.case_id, q.opened_at, q.call_id, q.debit_id, q.currency, q.amount_minor,
               count(p.payment_id) AS candidates, min(p.payment_id) AS candidate_id,
               bool_and(p.customer_id IS NOT DISTINCT FROM q.customer_id
                        AND p.currency=q.currency AND p.amount_minor=q.amount_minor
                        AND p.status='captured' AND p.provider_payment_id=q.provider_payment_id
                        AND q.provider_payment_id IS NOT NULL) AS aligned
        FROM claims q LEFT JOIN billing.payments p
          ON p.tenant_id=:tenant AND p.debit_id=q.debit_id
        GROUP BY q.case_id, q.opened_at, q.call_id, q.debit_id, q.currency, q.amount_minor
        ORDER BY q.opened_at, q.case_id
    """), {"tenant": tenant, "size": limit + 1, "offset": offset}).mappings().all()
    items = []
    for row in rows[:limit]:
        if not row.debit_id:
            action = "review_debit_identity"
        elif not row.candidates:
            action = "locate_payment"
        elif row.candidates > 1:
            action = "review_multiple_payments"
        elif not row.aligned:
            action = "review_payment_mismatch"
        else:
            action = "recheck_provider_capture"
        items.append({"case_id": row.case_id, "call_id": row.call_id, "opened_at": row.opened_at,
                      "debit_id": row.debit_id, "currency": row.currency, "amount_minor": row.amount_minor,
                      "candidate_count": row.candidates, "next_action": action, "contact_hold": True,
                      "payment_id": row.candidate_id if action == "recheck_provider_capture" else None})
    return {"items": items, "next_offset": offset + limit if len(rows) > limit else None}
