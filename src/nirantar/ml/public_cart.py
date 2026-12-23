"""Offline first-cart benchmark. No identifiers leave the query and no contact is scheduled."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import duckdb
import httpx
import pandas as pd

from nirantar.data.public_sources import RAW
from nirantar.ml.public_research import OUT, benchmark

SOURCE = "https://www.kaggle.com/datasets/mkechinov/ecommerce-events-history-in-cosmetics-shop"
URL = "https://www.kaggle.com/api/v1/datasets/download/mkechinov/ecommerce-events-history-in-cosmetics-shop/2019-Oct.csv?datasetVersionNumber=6"
ARCHIVE = RAW / "rees46-oct2019.zip"
DIGEST = "2ff4afaf3e18e072dac566245c57613a42ddd1927b4fbc36e82da40a961d144e"
SIZE = 87_127_708


def cohort(db: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """One first observed cart per shopper. Break simultaneous additions by product ID."""
    return db.execute("""
        WITH first_cart AS (
          SELECT user_id, min(ts) AS added, arg_min(product_id, ts ORDER BY product_id) AS item
          FROM events WHERE kind='cart' GROUP BY user_id
        ), observations AS (
          SELECT f.user_id, added,
            count(*) FILTER (WHERE kind='cart' AND ts<=added+INTERVAL '30 minutes') AS adds,
            count(*) FILTER (WHERE kind='view' AND ts<=added+INTERVAL '30 minutes') AS views,
            count(DISTINCT product_id) FILTER (
              WHERE kind='cart' AND ts<=added+INTERVAL '30 minutes') AS products,
            bool_or(kind='remove_from_cart' AND product_id=item AND ts<=added+INTERVAL '30 minutes') AS removed,
            bool_or(kind='purchase' AND product_id=item AND ts<=added+INTERVAL '30 minutes') AS converted,
            bool_or(kind='purchase' AND product_id=item AND ts>added+INTERVAL '30 minutes') AS purchased
          FROM first_cart f JOIN events e ON e.user_id=f.user_id
            AND e.ts BETWEEN added AND added+INTERVAL '24 hours'
          GROUP BY f.user_id, added
        )
        SELECT added, adds, views, products, hour(added) AS hour_utc,
          CASE WHEN added+INTERVAL '24 hours' >= TIMESTAMP '2019-11-01' THEN 'incomplete'
               WHEN converted THEN 'already_purchased' WHEN removed THEN 'removed'
               WHEN added < TIMESTAMP '2019-10-21' THEN 'train'
               WHEN added >= TIMESTAMP '2019-10-22' THEN 'test' ELSE 'embargo' END AS split,
          purchased::INTEGER AS label
        FROM observations ORDER BY added,adds,views,products,split,label
    """).df()


def evaluate(csv: Path) -> dict[str, Any]:
    with duckdb.connect(config={"threads": 2, "memory_limit": "1GB"}) as db:
        db.execute("SET TimeZone='UTC'")
        db.execute("""
            CREATE TEMP TABLE events AS
            SELECT cast(event_time AS TIMESTAMPTZ)::TIMESTAMP AS ts, event_type AS kind,
                   product_id::BIGINT AS product_id, user_id::BIGINT AS user_id
            FROM read_csv(?, header=true, all_varchar=true)
        """, [str(csv)])
        invalid = db.execute("""
            SELECT count(*) FROM events WHERE ts IS NULL OR product_id IS NULL OR user_id IS NULL OR kind IS NULL
              OR ts<TIMESTAMP '2019-10-01' OR ts>=TIMESTAMP '2019-11-01'
              OR kind NOT IN ('view','cart','remove_from_cart','purchase')
        """).fetchall()[0][0]
        if invalid:
            raise ValueError("unexpected REES46 events")
        counts = dict(db.execute("SELECT kind,count(*) FROM events GROUP BY kind ORDER BY kind").fetchall())
        if db.execute("SELECT count(DISTINCT ts::DATE) FROM events").fetchall()[0][0] != 31:
            raise ValueError("incomplete calendar")
        rows = cohort(db)
    train, test = rows[rows.split == "train"], rows[rows.split == "test"]
    return {"source": SOURCE, "provider": "https://rees46.com/en/datasets", "sha256": DIGEST,
            "source_class": "public_research", "production_eligible": False, "merchant_evidence": False,
            "target": "same item purchased after 30 minutes and within 24 hours of first observed add",
            "algorithm": "logistic_regression", "events": counts, "first_carts": len(rows),
            "cohort": rows.split.value_counts().to_dict(),
            **benchmark(train, test, ["adds", "views", "products", "hour_utc"], False)}


def verified(path: Path) -> bool:
    if path.stat().st_size != SIZE:
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == DIGEST


def download() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    partial = ARCHIVE.with_suffix(".download")
    offset = partial.stat().st_size if partial.exists() else 0
    if offset < SIZE:
        headers = {"Range": f"bytes={offset}-"} if offset else {}
        with httpx.stream("GET", URL, headers=headers, follow_redirects=True, timeout=180) as response:
            response.raise_for_status()
            append = response.status_code == 206
            if append and response.headers.get("Content-Range") != f"bytes {offset}-{SIZE - 1}/{SIZE}":
                raise ValueError("unexpected byte range")
            with partial.open("ab" if append else "wb") as output:
                for block in response.iter_bytes():
                    if output.tell() + len(block) > SIZE:
                        raise ValueError("unexpected archive size")
                    output.write(block)
    if not verified(partial):
        raise ValueError("unexpected REES46 archive")
    partial.replace(ARCHIVE)


def run() -> dict[str, Any]:
    if not verified(ARCHIVE):
        raise ValueError("REES46 snapshot mismatch")
    with tempfile.TemporaryDirectory(dir=RAW) as tmp:
        csv = Path(tmp) / "events.csv"
        with zipfile.ZipFile(ARCHIVE) as z, z.open("2019-Oct.csv") as source, csv.open("wb") as dest:
            shutil.copyfileobj(source, dest)
        report = evaluate(csv)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "cart_metrics.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    if parser.parse_args().fetch and not ARCHIVE.exists():
        download()
    print(json.dumps(run(), indent=2))
