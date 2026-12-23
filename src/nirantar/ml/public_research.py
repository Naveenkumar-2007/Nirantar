"""Reproducible, offline public-data benchmarks. No tenant model registration or scoring."""
from __future__ import annotations

import argparse
import io
import json
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from nirantar.data.public_sources import PULSE, QUARTERS, RAW, SNAPSHOT, fetch, manifest
from nirantar.ml.metrics import classification_report

OUT = Path("data/processed/public_research")
Report = dict[str, Any]


def benchmark(train: pd.DataFrame, test: pd.DataFrame, features: list[str], categorical: bool) -> Report:
    if "label" in features or any(f.label.nunique() != 2 for f in (train, test)):
        raise ValueError("invalid benchmark features or label coverage")
    transform = OneHotEncoder(handle_unknown="ignore", min_frequency=10) if categorical else StandardScaler()
    model = make_pipeline(transform, LogisticRegression(max_iter=500))
    model.fit(train[features], train.label)
    p = model.predict_proba(test[features])[:, 1]
    y = test.label.to_numpy(int)
    prior = float(train.label.mean())
    metrics = classification_report(y, p)
    baseline = float(np.mean((y - prior) ** 2))
    return {"features": features, "train_rows": len(train), "test_rows": len(test),
            "test_positive": int(y.sum()), "training_prevalence": prior, "baseline_brier": baseline,
            "metrics": metrics, "beats_prior_brier": bool(metrics["brier"] < baseline)}


def sessions() -> Report:
    frame = pd.read_csv(RAW / "uci-468.zip")
    # Only attributes known on arrival. No PageValues, exit rates, durations or other outcome proxies.
    features = ["OperatingSystems", "Browser", "Region", "TrafficType", "VisitorType", "Weekend"]
    months = ["Feb", "Mar", "May", "June", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    if (set(frame.Month) != set(months) or frame[features].isna().any().any()
            or not frame.Revenue.isin([True, False]).all()):
        raise ValueError("unexpected UCI session schema")
    data = frame[features].astype(str).assign(label=frame.Revenue.astype(int))
    holdout = frame.Month.isin(["Nov", "Dec"])
    return {"source": "https://doi.org/10.24432/C5F88Q", "rows": len(frame), "test_months": ["Nov", "Dec"],
            "purchase_sessions": int(frame.Revenue.sum()), "target": "session purchase, not checkout abandonment",
            **benchmark(data[~holdout], data[holdout], features, True)}


def repeat_sample(orders: pd.DataFrame, cutoff: pd.Timestamp) -> pd.DataFrame:
    """All features come from the preceding 180 days. All labels come from the following 90 days."""
    history = orders[(orders.date >= cutoff - pd.Timedelta(days=180)) & (orders.date < cutoff)]
    future = orders[(orders.date >= cutoff) & (orders.date < cutoff + pd.Timedelta(days=90))]
    grouped = history.groupby("customer")
    return pd.DataFrame({"recency_days": (cutoff - grouped.date.max()).dt.days,
                         "log_orders": np.log1p(grouped.size()), "log_units": np.log1p(grouped.units.sum()),
                         "log_spend": np.log1p(grouped.spend.sum())}).assign(
        label=lambda f: f.index.isin(future.customer).astype(int))


def retail() -> tuple[Report, pd.DataFrame]:
    with zipfile.ZipFile(RAW / "uci-502.zip") as z:
        book = io.BytesIO(z.read("online_retail_II.xlsx"))
    sheets = pd.read_excel(book, sheet_name=None, engine="calamine",
                           usecols=["Invoice", "Quantity", "Price", "InvoiceDate", "Customer ID"])
    orders = []
    seen = 0
    cancellations = 0
    missing = 0
    for frame in sheets.values():
        seen += len(frame)
        cancel = frame.Invoice.astype(str).str.upper().str.startswith("C")
        cancellations += int(cancel.sum())
        missing += int(frame["Customer ID"].isna().sum())
        eligible = frame[~cancel & (frame.Quantity > 0) & (frame.Price > 0)].dropna().copy()
        eligible["spend"] = eligible.Quantity * eligible.Price
        eligible["invoice"] = eligible.Invoice.astype(str).str.removesuffix(".0")
        # Group inside each sheet first so repeated product lines within one order are retained.
        orders.append(eligible.groupby(["Customer ID", "invoice"], as_index=False).agg(
            date=("InvoiceDate", "min"), units=("Quantity", "sum"), spend=("spend", "sum")))
    combined = pd.concat(orders, ignore_index=True).rename(columns={"Customer ID": "customer"})
    distinct = combined.drop_duplicates().copy()
    if distinct.duplicated(["customer", "invoice"]).any():
        raise ValueError("conflicting invoice across retail sheets")
    train_at, test_at = pd.Timestamp("2011-03-01"), pd.Timestamp("2011-09-01")
    if (distinct.date.min() > train_at - pd.Timedelta(days=180)
            or distinct.date.max() < test_at + pd.Timedelta(days=90)):
        raise ValueError("incomplete retail observation period")
    train, test = (repeat_sample(distinct, at) for at in (train_at, test_at))
    monthly = distinct.groupby(distinct.date.dt.strftime("%Y-%m")).agg(
        orders=("invoice", "size"), customers=("customer", "nunique"), units=("units", "sum"))
    return {"source": "https://doi.org/10.24432/C5CG6D", "lines": seen, "cancellation_lines": cancellations,
            "missing_customer_lines": missing, "eligible_orders": len(distinct),
            "overlapping_orders_removed": len(combined) - len(distinct),
            "train_cutoff": str(train_at.date()), "test_cutoff": str(test_at.date()),
            "target": "repeat positive-price order within 90 days after 180 days of history",
            **benchmark(train, test, ["recency_days", "log_orders", "log_units", "log_spend"], False)}, monthly


def pulse() -> pd.DataFrame:
    rows = []
    for year, q in QUARTERS:
        def payload(kind: str, period: str = f"{year}-{q}") -> Report:
            raw = json.loads((RAW / f"{kind}-{period}.json").read_bytes())
            if raw.get("success") is not True or raw.get("code") != "SUCCESS":
                raise ValueError("invalid Pulse response")
            return dict(raw["data"])

        counts = {"registered_merchants": payload("merchant")["aggregated"]["registeredCount"]}
        for item in payload("transaction")["transactionData"]:
            instrument, = item["paymentInstruments"]
            if instrument["type"] != "TOTAL" or item["name"] in counts:
                raise ValueError("unexpected Pulse transaction category")
            counts[item["name"]] = instrument["count"]
        if set(counts) != {"registered_merchants", "P2P", "Retail", "Utility"} or any(
                type(v) is not int or v < 0 for v in counts.values()):
            raise ValueError("invalid Pulse counts")
        rows.append({"quarter": f"{year}Q{q}", **counts})
    return pd.DataFrame(rows)


def run() -> Report:
    inputs = manifest()
    india = pulse()
    session = sessions()
    purchases, monthly = retail()
    report = {"source_class": "public_research", "version": 1, "snapshot": SNAPSHOT,
              "algorithm": "logistic_regression",
              "merchant_evidence": False, "production_eligible": False, "session_purchase": session,
              "repeat_purchase": purchases, "phonepe": {"commit": PULSE, "quarters": len(india),
                                                        "latest": india.iloc[-1].to_dict()}}
    OUT.mkdir(parents=True, exist_ok=True)
    monthly.to_csv(OUT / "retail_monthly.csv", index_label="month")
    india.to_csv(OUT / "india_quarterly.csv", index=False)
    (OUT / "pulse-LICENSE").write_bytes((RAW / "pulse-LICENSE").read_bytes())
    (OUT / "manifest.json").write_text(json.dumps(inputs, indent=2), encoding="utf-8")
    (OUT / "SOURCES.txt").write_text(
        "D. Chen (2012), Online Retail II, https://doi.org/10.24432/C5CG6D\n"
        "C. Sakar and Y. Kastro (2018), Online Shoppers Purchasing Intention Dataset, "
        "https://doi.org/10.24432/C5F88Q\n"
        "UCI Machine Learning Repository, CC BY 4.0 https://creativecommons.org/licenses/by/4.0/\n"
        "Modified by Nirantar for filtering, aggregation, feature extraction and evaluation.\n"
        f"PhonePe Pulse, https://github.com/PhonePe/pulse/tree/{PULSE}, national totals combined. "
        "See pulse-LICENSE.\n", encoding="utf-8")
    (OUT / "metrics.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    if parser.parse_args().fetch:
        fetch()
    run()
    print(OUT / "metrics.json")


if __name__ == "__main__":
    main()
