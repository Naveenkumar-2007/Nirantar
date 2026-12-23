"""Offline timing associations. No contact, charging, policy changes or causal uplift claims."""
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder
from sqlalchemy import Connection, text

from nirantar.db.session import get_engine, tenant_tx
from nirantar.ml.metrics import classification_report

# Count any inbound activity (including STOP), never treat it as a positive engagement or consent.
# Exclude overlapping sends so a single inbound event cannot label two outbound observations.
REPLIES = """
    WITH sends AS (
      SELECT customer_id, created_at, updated_at, kind, status,
        lead(created_at) OVER (PARTITION BY customer_id ORDER BY created_at, message_id) AS following_at,
        lag(created_at) OVER (PARTITION BY customer_id ORDER BY created_at, message_id) AS previous_at
      FROM comms.messages WHERE tenant_id=:tenant AND direction='outbound' AND channel='whatsapp'
        AND customer_id IS NOT NULL AND created_at<=:now
    )
    SELECT s.created_at AS sent, greatest(s.updated_at, s.created_at + interval '24 hours', r.first_known) AS known,
      s.kind AS category, r.first_known IS NOT NULL AS outcome
    FROM sends s CROSS JOIN LATERAL (
      SELECT min(greatest(m.updated_at,m.created_at)) AS first_known
      FROM comms.messages m WHERE m.tenant_id=:tenant AND m.customer_id=s.customer_id
        AND m.direction='inbound' AND m.channel='whatsapp' AND m.status='received'
        AND m.created_at>s.created_at AND m.created_at<=s.created_at + interval '24 hours'
    ) r WHERE s.status IN ('read','delivered') AND s.updated_at<=:now
      AND (r.first_known IS NULL OR r.first_known<=:now)
      AND s.created_at + interval '24 hours' <= :now
      AND (following_at IS NULL OR following_at > s.created_at + interval '24 hours')
      AND (previous_at IS NULL OR previous_at < s.created_at - interval '24 hours')
"""

RETRIES = """
    SELECT a.charged_at AS sent, greatest(a.updated_at, p.updated_at, p.created_at, p.capture_observed_at) AS known,
      a.attempt::text AS category, a.status='captured' AS outcome
    FROM billing.debit_attempts a
    JOIN billing.debits d ON d.tenant_id=a.tenant_id AND d.debit_id=a.debit_id
    JOIN billing.subscriptions s ON s.tenant_id=d.tenant_id AND s.subscription_id=d.subscription_id
      AND s.customer_id=d.customer_id
    JOIN billing.payments p ON p.tenant_id=a.tenant_id AND p.debit_id=a.debit_id AND p.provider=s.provider
      AND p.provider_payment_id=a.provider_payment_id AND p.customer_id=d.customer_id
      AND d.amount_minor=p.amount_minor AND d.currency=p.currency
    WHERE a.tenant_id=:tenant AND a.kind='retry' AND a.charged_at IS NOT NULL
      AND NOT EXISTS (SELECT 1 FROM billing.debit_attempts other
          WHERE other.tenant_id=a.tenant_id AND other.debit_id=a.debit_id
            AND other.provider_payment_id=a.provider_payment_id AND other.attempt<>a.attempt)
      AND a.charged_at<=:now AND a.updated_at<=:now AND p.created_at<=:now AND p.updated_at<=:now
      AND ((a.status='failed' AND p.status='failed' AND p.capture_observed_at IS NULL)
        OR (a.status='captured' AND p.status='captured' AND d.status='succeeded'
          AND d.provider_payment_id=p.provider_payment_id AND p.capture_observed_at BETWEEN a.charged_at AND :now))
"""


def evaluate(df: pd.DataFrame) -> dict[str, Any]:
    """Fit only on outcomes already observed at the start of the later test period."""
    if df.empty:
        return {"status": "not_ready", "reason": "no eligible observations"}
    df = df.sort_values("sent")
    if df.isna().any().any() or (df.known < df.sent).any():
        return {"status": "not_ready", "reason": "inconsistent observations"}
    cutoff = df.sent.iloc[len(df) * 4 // 5]
    train, test = df[df.known < cutoff], df[df.sent >= cutoff]
    sizes = {"train": len(train), "test": len(test), "overlap": len(df) - len(train) - len(test)}
    if (len(train) < 100 or len(test) < 30
            or any(f.outcome.nunique() != 2 or f.outcome.value_counts().min() < 5 for f in (train, test))):
        return {**sizes, "status": "not_ready", "reason": "insufficient distinct outcomes or history"}

    def features(frame: pd.DataFrame) -> pd.DataFrame:
        local = frame.sent.dt.tz_convert("Asia/Kolkata")
        return frame[["category"]].assign(hour=local.dt.hour, weekday=local.dt.weekday)

    def predict(columns: list[str]) -> np.ndarray:
        model = make_pipeline(OneHotEncoder(handle_unknown="ignore", min_frequency=5),
                              LogisticRegression(max_iter=500))
        model.fit(features(train)[columns], train.outcome.astype(int))
        return np.asarray(model.predict_proba(features(test)[columns])[:, 1])

    y = test.outcome.to_numpy(int)
    scores = predict(["category", "hour", "weekday"])
    category = predict(["category"])
    category_brier = float(np.mean((y - category) ** 2))
    return {**sizes, "status": "evaluated", "cutoff": cutoff.isoformat(), "algorithm": "timing_logit_v1",
            "category_only_brier": category_brier,
            "timing_brier_improvement": category_brier - float(np.mean((y - scores) ** 2)),
            "model": classification_report(y, scores), "prior_brier": float(np.mean((y - train.outcome.mean()) ** 2))}


def report(conn: Connection, tenant: str, now: datetime) -> dict[str, Any]:
    if now.tzinfo is None:
        raise ValueError("timezone required")
    queries = {"whatsapp_any_reply_24h": REPLIES, "corroborated_retry_capture": RETRIES}
    return {key: evaluate(pd.DataFrame(conn.execute(text(sql), {"tenant": tenant, "now": now}).mappings().all()))
            for key, sql in queries.items()}


def main() -> int:
    from nirantar.ml.tenant_training import _data_source

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", required=True)
    tenant = parser.parse_args().tenant
    engine = get_engine()
    source = _data_source(engine, tenant)
    with tenant_tx(tenant, engine) as conn:
        result = report(conn, tenant, datetime.now(UTC))
    print(json.dumps({"mode": "offline_only", "source": source, **result}, allow_nan=False))
    return 0 if all(r["status"] == "evaluated" for r in result.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
