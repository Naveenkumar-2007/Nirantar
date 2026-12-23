"""Offline capture timing after first failure. No causal, settlement or contact decisions."""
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

from nirantar.data import gold
from nirantar.data.lake import Lake
from nirantar.ml.metrics import classification_report

DAYS = (1, 7, 30)
COLUMNS = ("tenant_id", "cycle_id", "first_attempt_at", "first_attempt_failed", "as_of",
           "paid_at", "paid", "method", "failure_category")


def evaluate(rows: pd.DataFrame, tenant: str, now: datetime) -> dict[str, Any]:
    """Estimate a coherent cumulative distribution using four disjoint outcome classes."""
    def unavailable(reason: str) -> dict[str, Any]:
        return {"status": "not_ready", "reason": reason}

    if rows.empty:
        return unavailable("no charge outcomes")
    if not set(COLUMNS).issubset(rows) or rows[["tenant_id", "cycle_id", "as_of", "paid"]].isna().any().any():
        return unavailable("missing metadata")
    if not rows.tenant_id.eq(tenant).all() or rows.cycle_id.duplicated().any():
        return unavailable("mixed tenants or duplicate cycles")
    if now.tzinfo is None or any(not isinstance(rows[k].dtype, pd.DatetimeTZDtype)
                                for k in ("as_of", "first_attempt_at", "paid_at")):
        return unavailable("timezone required")
    if not rows.paid.eq(rows.paid_at.notna()).all() or (rows.as_of > now).any():
        return unavailable("invalid observation or capture")
    failed = rows[rows.first_attempt_failed.eq(True)].sort_values("first_attempt_at")
    first = failed.first_attempt_at
    if (first.isna().any() or (first > failed.as_of).any() or (failed.paid_at < first).any()
            or (failed.paid_at > failed.as_of).any()):
        return unavailable("inconsistent charge chronology")
    horizon = pd.Timedelta(days=DAYS[-1])
    # Even early successes require the full follow-up to avoid favouring fast payments.
    mature = failed[first + horizon <= failed.as_of]
    if mature.empty:
        return unavailable("no mature failures")
    cutoff = mature.first_attempt_at.iloc[len(mature) * 4 // 5]
    train = mature[mature.first_attempt_at + horizon < cutoff]
    test = mature[mature.first_attempt_at >= cutoff]
    if len(train) < 100 or len(test) < 30:
        return unavailable("need 100 mature training cycles and 30 later test cycles after embargo")

    def features(frame: pd.DataFrame) -> pd.DataFrame:
        local = frame.first_attempt_at.dt.tz_convert("Asia/Kolkata")
        return frame[["failure_category", "method"]].astype("string").fillna("unknown").assign(
            weekday=local.dt.weekday, hour=local.dt.hour)

    def labels(frame: pd.DataFrame) -> np.ndarray:
        elapsed = (frame.paid_at - frame.first_attempt_at).dt.total_seconds().fillna(np.inf)
        return np.searchsorted(np.array(DAYS) * 86400, elapsed.to_numpy(), side="left")

    y, observed = labels(train), labels(test)
    if min(np.bincount(y, minlength=4)) < 5 or observed.min() != 0 or observed.max() != 3:
        return unavailable("insufficient outcome coverage for timing evaluation")
    model = make_pipeline(OneHotEncoder(handle_unknown="ignore", min_frequency=5),
                          LogisticRegression(max_iter=500))
    model.fit(features(train), y)
    cumulative = model.predict_proba(features(test)).cumsum(axis=1)
    metrics = {}
    for index, days in enumerate(DAYS):
        actual = (observed <= index).astype(int)
        predicted = cumulative[:, index]
        baseline = np.full(len(test), np.mean(y <= index))
        metrics[str(days)] = {"model": classification_report(actual, predicted),
                              "mean_prediction": float(predicted.mean()),
                              "prior_brier": float(np.mean((baseline - actual) ** 2))}
    return {"status": "evaluated", "algorithm": "capture_time_logit_v1", "cutoff": cutoff.isoformat(),
            "train": len(train), "test": len(test), "immature": len(failed) - len(mature),
            "embargoed": len(mature) - len(train) - len(test), "days": metrics}


def report(lake: Lake, tenant: str, now: datetime) -> dict[str, Any]:
    snapshot = lake.snapshot_info(gold.TABLE)
    rows = lake.read(gold.TABLE, tenant, columns=COLUMNS)
    if snapshot != lake.snapshot_info(gold.TABLE):
        return {"status": "not_ready", "reason": "charge snapshot changed during evaluation"}
    return {**evaluate(rows, tenant, now), "snapshot": snapshot, "mode": "offline_only"}


def main() -> int:
    from nirantar.db.session import get_engine
    from nirantar.ml.tenant_training import _data_source

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", required=True)
    tenant = parser.parse_args().tenant
    source = _data_source(get_engine(), tenant)
    result = report(Lake.from_env(), tenant, datetime.now(UTC))
    print(json.dumps({**result, "source": source}, allow_nan=False))
    return 0 if result["status"] == "evaluated" else 1


if __name__ == "__main__":
    raise SystemExit(main())
