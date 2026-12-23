"""Shared capture evidence for read-only analysis. Use only with a tenant-scoped connection."""
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import Connection, text

WINDOW = timedelta(days=14)

# Deduplicate before applying reporting windows, so a cutoff cannot hide ambiguous evidence.
INTACT_CAPTURES = """
          SELECT d.tenant_id,d.debit_id,d.amount_minor,
                 min(coalesce(p.capture_observed_at,p.provider_created_at,p.created_at)) AS captured_at
          FROM billing.debits d
          JOIN billing.subscriptions s ON s.tenant_id=d.tenant_id AND s.subscription_id=d.subscription_id
            AND s.customer_id=d.customer_id
          JOIN billing.payments p ON p.tenant_id=d.tenant_id AND p.debit_id=d.debit_id
            AND p.provider_payment_id=d.provider_payment_id AND p.customer_id=d.customer_id
            AND p.provider=s.provider AND p.currency=d.currency AND p.amount_minor=d.amount_minor
          WHERE d.status='succeeded' AND d.currency='INR' AND p.status='captured'
            AND NOT EXISTS (SELECT 1 FROM billing.payments other
                        WHERE other.tenant_id=d.tenant_id AND other.debit_id=d.debit_id
                        AND other.payment_id<>p.payment_id AND other.status IS DISTINCT FROM 'failed')
            AND NOT EXISTS (SELECT 1 FROM billing.payments later
                        WHERE later.tenant_id=d.tenant_id AND later.debit_id=d.debit_id
                        AND later.status='failed' AND coalesce(later.provider_created_at,later.created_at)
                          >= coalesce(p.capture_observed_at,p.provider_created_at,p.created_at))
            AND EXISTS (SELECT 1 FROM billing.payments f WHERE f.tenant_id=d.tenant_id
                        AND f.debit_id=d.debit_id AND f.status='failed' AND f.customer_id=d.customer_id
                        AND f.currency=d.currency AND f.provider=s.provider AND f.amount_minor=d.amount_minor)
            AND EXISTS (SELECT 1 FROM experiments.outcomes o WHERE o.tenant_id=d.tenant_id
                        AND o.debit_id=d.debit_id AND o.customer_id=d.customer_id AND o.verified
                        AND o.outcome='recovered' AND o.value_minor=d.amount_minor)
            AND NOT EXISTS (SELECT 1 FROM billing.disputes x WHERE x.tenant_id=p.tenant_id
                        AND x.provider=p.provider AND x.provider_payment_id=p.provider_payment_id AND x.status!='won')
            AND NOT EXISTS (SELECT 1 FROM billing.refund_observations r WHERE r.tenant_id=p.tenant_id
                        AND r.provider=p.provider AND r.provider_payment_id=p.provider_payment_id
                        AND (r.status='processed' OR (r.status='pending' AND NOT EXISTS (
                          SELECT 1 FROM billing.refund_observations z WHERE z.tenant_id=r.tenant_id
                          AND z.provider=r.provider AND z.refund_id=r.refund_id AND z.status='failed'))))
          GROUP BY d.tenant_id,d.debit_id,d.amount_minor HAVING count(*)=1
"""


def failure_report(conn: Connection, now: datetime, days: int | None = None) -> dict[str, Any]:
    """Cohort by first failure. Count only intact, corroborated INR captures within 14 days."""
    if now.tzinfo is None or (days is not None and not 1 <= days <= 365):
        raise ValueError("invalid reporting window")
    since = now - timedelta(days=days) if days else None
    # Only a static SQL fragment is interpolated. All request inputs are bound.
    statement = f"""
        WITH verified AS ({INTACT_CAPTURES}), failures AS (
            SELECT DISTINCT ON (d.tenant_id,d.debit_id) d.tenant_id,d.debit_id,d.amount_minor,
                coalesce(f.error_code,'UNKNOWN') AS code,
                coalesce(f.provider_created_at,f.created_at) AS failed_at
            FROM billing.debits d
            JOIN billing.subscriptions s ON s.tenant_id=d.tenant_id AND s.subscription_id=d.subscription_id
              AND s.customer_id=d.customer_id
            JOIN billing.payments f ON f.tenant_id=d.tenant_id AND f.debit_id=d.debit_id
              AND f.customer_id=d.customer_id AND f.provider=s.provider AND f.status='failed'
              AND f.amount_minor=d.amount_minor AND f.currency=d.currency
            WHERE d.currency='INR'
            ORDER BY d.tenant_id,d.debit_id,coalesce(f.provider_created_at,f.created_at),f.payment_id
        ), cohort AS (
            SELECT f.*, f.failed_at<=:mature AS mature,
              v.captured_at BETWEEN f.failed_at AND f.failed_at + interval '336 hours' AS won
            FROM failures f LEFT JOIN verified v USING(tenant_id,debit_id)
            WHERE f.failed_at<=:now AND (CAST(:since AS timestamptz) IS NULL OR f.failed_at>=:since)
        )
        SELECT code,count(*) AS failures,sum(amount_minor) AS principal_minor,
          count(*) FILTER (WHERE mature) AS evaluated,
          sum(amount_minor) FILTER (WHERE mature) AS evaluated_minor,
          count(*) FILTER (WHERE mature AND won) AS recovered,
          sum(amount_minor) FILTER (WHERE mature AND won) AS recovered_minor
        FROM cohort GROUP BY code ORDER BY code
    """  # noqa: S608
    rows = conn.execute(text(statement), {"since": since, "now": now, "mature": now - WINDOW}).mappings().all()
    fields = ("failures", "principal_minor", "evaluated", "evaluated_minor", "recovered", "recovered_minor")
    codes = {row["code"]: {k: int(row[k] or 0) for k in fields} for row in rows}
    totals = {k: sum(row[k] for row in codes.values()) for k in fields}
    n = totals["evaluated"]
    return {"generated_at": now.isoformat(), "lookback_days": days, "outcome_days": WINDOW.days,
            "currency": "INR", "unit": "paise", "totals": totals, "by_first_error": codes,
            "awaiting_window": totals["failures"] - n, "rate": totals["recovered"] / n if n else None,
            "basis": "currently intact verified debit captures", "incremental_minor": None,
            "settled_minor": None, "bank_confirmed_minor": None}
