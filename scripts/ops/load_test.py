"""Load test against a running API (local stack): a mixed workload from one business, latency percentiles and errors.

    uv run python scripts/ops/load_test.py --isolated --seconds 120 --concurrency 16 --competing-users 4

Uses its own throwaway business (created via the admin CLI on first run; keys in .local/loadtest-business.json).
Workload per virtual user, in a loop:
  60%  dashboard reads   GET /v1/overview, /v1/debits, /v1/checkout-recovery, /v1/ai/usage
  40%  checkout events   POST /v1/checkout/events (initiated → payment_failed), amounts BELOW the ₹100 recovery
                         minimum, so their workflows end at assessment and no customer is ever contacted.
Pass bar (printed): error rate < 1%, p95 < 500 ms for reads and < 800 ms for event ingest.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import statistics
import time
import uuid
from collections import defaultdict
from collections.abc import Callable
from contextlib import ExitStack
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / ".local" / "loadtest-business.json"
READS = ("/v1/overview", "/v1/debits?limit=25", "/v1/checkout-recovery", "/v1/ai/usage")


def business() -> dict[str, str]:
    if not STATE.exists():
        from nirantar.admin import create_business
        from nirantar.core.dotenv import load_dotenv

        load_dotenv()
        create_business("Load Test Store (synthetic)", "ecommerce", str(STATE), ("owner", "checkout_ingest"))
    d = json.loads(STATE.read_text(encoding="utf-8"))
    return {"owner": d["api_keys"]["owner"], "ingest": d["api_keys"]["checkout_ingest"]}


async def user(api: str, keys: dict[str, str], until: float, lat: dict[str, list[float]], errs: dict[str, int],
               rng: random.Random, transport: httpx.AsyncBaseTransport | None = None) -> int:
    owner = {"Authorization": f"Bearer {keys['owner']}"}
    ingest = {"Authorization": f"Bearer {keys['ingest']}"}
    requests = 0
    async with httpx.AsyncClient(base_url=api, timeout=30, transport=transport) as c:
        while time.monotonic() < until:
            requests += 1
            if rng.random() < 0.6:
                path, kind = rng.choice(READS), "read"
                t0 = time.perf_counter()
                r = await c.get(path, headers=owner)
            else:
                kind, ref = "ingest", f"LT-{uuid.uuid4().hex[:10]}"
                now = datetime.now(UTC).isoformat()
                t0 = time.perf_counter()
                r = await c.post("/v1/checkout/events", headers=ingest, json={
                    "event_id": f"{ref}-1", "type": "initiated", "checkout_ref": ref, "amount_rupees": "49",
                    "customer": {"external_ref": f"LTC-{rng.randint(1, 500)}", "name": "Load Test",
                                 "consents": {}}, "at": now})
                if r.is_success:
                    requests += 1
                    r = await c.post("/v1/checkout/events", headers=ingest, json={
                        "event_id": f"{ref}-2", "type": "payment_failed", "checkout_ref": ref,
                        "failure_code": "bank_technical_error", "at": now})
            lat[kind].append((time.perf_counter() - t0) * 1000)
            if not r.is_success:
                errs[f"{kind} {r.status_code}"] += 1
    return requests


def pct(xs: list[float], p: float) -> float:
    return statistics.quantiles(xs, n=100)[int(p) - 1] if len(xs) >= 100 else max(xs, default=0.0)


Inspection = Callable[[], dict[str, int]]


def isolated(stack: ExitStack, merchants: int) -> tuple[httpx.ASGITransport, list[tuple[dict[str, str], Inspection]]]:
    """Only a disposable synthetic tenant in the local test database. No external provider dependencies."""
    from sqlalchemy import create_engine, event, text
    from sqlalchemy.pool import QueuePool

    from nirantar.api.app import create_app
    from nirantar.api.deps import Services
    from nirantar.billing.service import create_tenant
    from nirantar.core.ids import new_id
    from nirantar.db.session import tenant_tx
    from nirantar.security.keys import create_principal, issue_api_key, revoke_api_key

    size = int(os.environ.get("NIRANTAR_DB_POOL_SIZE", "5"))
    overflow = int(os.environ.get("NIRANTAR_DB_MAX_OVERFLOW", "5"))
    if size < 1 or overflow < 0 or size + overflow > 32:
        raise ValueError("invalid isolated pool budget")
    acquisition: list[float] = []
    held: list[float] = []

    class MeasuredPool(QueuePool):
        def connect(self) -> Any:
            start = time.perf_counter()
            connection = super().connect()
            acquisition.append((time.perf_counter() - start) * 1000)
            return connection

    engine = create_engine("postgresql+psycopg://nirantar_app:nirantar_app@localhost:25432/nirantar_test",
                           poolclass=MeasuredPool, pool_size=size, max_overflow=overflow, pool_pre_ping=True)
    pool = engine.pool
    if not isinstance(pool, QueuePool):
        raise TypeError("Shared load testing requires a bounded database queue pool")
    peak = 0

    @event.listens_for(engine, "checkout")
    def checked_out(dbapi: Any, record: Any, proxy: Any) -> None:
        nonlocal peak
        record.info["checkout_time"] = time.perf_counter()
        peak = max(peak, pool.checkedout())

    @event.listens_for(engine, "checkin")
    def checked_in(dbapi: Any, record: Any) -> None:
        started = record.info.pop("checkout_time", None)
        if started is not None:
            held.append((time.perf_counter() - started) * 1000)
    stack.callback(engine.dispose)

    def provision() -> tuple[dict[str, str], Inspection]:
        tenant = new_id("ten")
        with tenant_tx(tenant, engine) as c:
            create_tenant(c, tenant, "Synthetic load", {"synthetic": True, "demo": True, "segments": ["ecommerce"]})
        keys = {}
        for name, role in [("owner", "owner"), ("ingest", "checkout_ingest")]:
            pid = create_principal(engine, tenant, "load-test", "user", [role])
            key = issue_api_key(engine, tenant, pid)
            stack.callback(revoke_api_key, engine, tenant, key.key_id)
            keys[name] = key.plaintext

        def inspect() -> dict[str, int]:
            # Freeze the shared pool totals before verification queries acquire a connection.
            if not pool_metrics:
                pool_metrics.update(checkouts=len(acquisition), acquire_p95_ms=round(pct(acquisition, 95)),
                                    held_p95_ms=round(pct(held, 95)), peak_connections=peak)
            with tenant_tx(tenant, engine) as c:
                counts = c.execute(text("""
                    WITH pairs AS (
                        SELECT session_id, count(*) AS n,
                               count(*) FILTER (WHERE type='initiated') AS starts,
                               count(*) FILTER (WHERE type='payment_failed') AS failures
                        FROM ops.checkout_events WHERE tenant_id=:t GROUP BY session_id
                    ), published AS (
                        SELECT subject_id, count(*) AS n,
                               count(*) FILTER (WHERE envelope->'payload'->>'type'='initiated') AS starts,
                               count(*) FILTER (WHERE envelope->'payload'->>'type'='payment_failed') AS failures
                        FROM events.outbox WHERE tenant_id=:t AND event_type='checkout.updated' GROUP BY subject_id
                    )
                    SELECT count(*) AS carts, count(*) FILTER (WHERE attempts=1) AS failed_once,
                           (SELECT coalesce(sum(n),0)::bigint FROM pairs) AS events,
                           (SELECT coalesce(sum(n),0)::bigint FROM published) AS outbox,
                           count(*) FILTER (WHERE p.n=2 AND p.starts=1 AND p.failures=1
                                             AND o.n=2 AND o.starts=1 AND o.failures=1) AS complete_pairs
                    FROM billing.checkout_sessions s LEFT JOIN pairs p ON s.session_id=p.session_id
                    LEFT JOIN published o ON s.session_id=o.subject_id WHERE s.tenant_id=:t
                """), {"t": tenant}).one()
            return {**dict(counts._mapping), "pool_size": size, "max_overflow": overflow,
                    **pool_metrics}

        return keys, inspect

    pool_metrics: dict[str, int] = {}
    tenants = [provision() for _ in range(merchants)]
    acquisition.clear()
    held.clear()
    peak = 0

    return httpx.ASGITransport(app=create_app(Services(engine=engine))), tenants


def summary(lat: dict[str, list[float]], errs: dict[str, int], seconds: float, concurrency: int,
            persisted: dict[str, int] | None) -> dict[str, Any]:
    total = sum(len(v) for v in lat.values())
    report: dict[str, Any] = {
        "seconds": seconds, "concurrency": concurrency, "operations": total,
        "operations_per_second": round(total / seconds, 1), "error_rate": round(sum(errs.values()) / max(total, 1), 4),
        "errors": dict(errs),
    }
    for kind, xs in lat.items():
        report[kind] = {"n": len(xs), "p50_ms": round(pct(xs, 50)), "p95_ms": round(pct(xs, 95)),
                        "p99_ms": round(pct(xs, 99))}
    ok = (bool(lat.get("read")) and bool(lat.get("ingest")) and sum(errs.values()) < total * 0.01
          and pct(lat["read"], 95) < 500
          and pct(lat["ingest"], 95) < 800)
    if persisted is not None:
        report["persisted"] = persisted
        ok = (ok and persisted["carts"] == persisted["failed_once"] == persisted["complete_pairs"] == len(lat["ingest"])
              and persisted["events"] == persisted["outbox"] == 2 * len(lat["ingest"]))
    report["pass"] = ok
    return report


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=int, default=60)
    ap.add_argument("--concurrency", type=int, default=20)
    ap.add_argument("--api", default="http://localhost:18080")
    ap.add_argument("--isolated", action="store_true", help="run the current API in-process on nirantar_test")
    ap.add_argument("--competing-users", type=int, default=0,
                    help="extra clients in a second isolated merchant sharing the API and database pool")
    a = ap.parse_args()
    if a.competing_users < 0 or (a.competing_users and not a.isolated):
        ap.error("competing users require isolated mode and a non-negative count")
    if a.seconds < 1 or a.concurrency < 1:
        ap.error("seconds and concurrency must be positive")
    groups = [a.concurrency] + ([a.competing_users] if a.competing_users else [])
    samples: list[dict[str, list[float]]] = [defaultdict(list) for _ in groups]
    errors: list[dict[str, int]] = [defaultdict(int) for _ in groups]
    with ExitStack() as stack:
        transport = None
        if a.isolated:
            transport, tenants = isolated(stack, len(groups))
            keys = [item[0] for item in tenants]
        else:
            keys = [business()]
        start = time.monotonic()
        until = start + a.seconds
        requests = await asyncio.gather(*(
            user(a.api, keys[g], until, samples[g], errors[g],
                 random.Random(g * a.concurrency + i), transport)  # noqa: S311 - synthetic request mix only
            for g, count in enumerate(groups) for i in range(count)
        ))
        elapsed = time.monotonic() - start
        reports = [summary(samples[g], errors[g], elapsed, count, tenants[g][1]() if a.isolated else None)
                   for g, count in enumerate(groups)]
        offset = 0
        for row, size in zip(reports, groups, strict=True):
            n = sum(requests[offset:offset + size])
            row.update(requests=n, throughput_rps=round(n / elapsed, 1))
            offset += size
    report = reports[0]
    if a.isolated:
        from nirantar.core.build import MIGRATION, SOURCE_SHA256

        report.update(source_sha256=SOURCE_SHA256, migration=MIGRATION, scope="in-process synthetic checkout only",
                      timestamp=datetime.now(UTC).isoformat())
    if a.competing_users:
        report["competitor"] = reports[1]
        report["primary_pass"] = report["pass"]
        report["pass"] = all(row["pass"] for row in reports)
    print(json.dumps(report, indent=2))
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
