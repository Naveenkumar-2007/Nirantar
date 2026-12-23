"""Ops watchdog (ADR-0037): checks run across businesses (counts only), alert on transitions, Prometheus output."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from sqlalchemy import Engine, text

from nirantar.billing.service import create_tenant
from nirantar.core.ids import new_id
from nirantar.db.session import tenant_tx
from nirantar.ops.watchdog import CHECKS, Watchdog

pytestmark = pytest.mark.integration


def test_every_check_runs_and_alerts_fire_on_transitions_only(app_engine: Engine, owner_engine: Engine) -> None:
    posts: list[dict[str, Any]] = []
    client = httpx.Client(transport=httpx.MockTransport(lambda r: (posts.append(json.loads(r.content)),
                                                                   httpx.Response(200))[1]))
    wd = Watchdog(owner_engine, webhook="https://hooks.example/x", client=client)
    first = wd.run_once()
    assert {r["name"] for r in first} == {c.name for c in CHECKS}
    assert all(r["value"] >= 0 for r in first), [r for r in first if r["value"] < 0]     # no check is broken
    baseline = {r["name"]: r["red"] for r in first}

    # plant an unbalanced ledger entry in a throwaway business → the critical check turns red, once
    t = new_id("ten")
    with tenant_tx(t, app_engine) as c:
        create_tenant(c, t, "Watchdog probe", {"synthetic": True})
    with owner_engine.begin() as c:
        c.execute(text("INSERT INTO ledger.entries (tenant_id, entry_id, idempotency_key, memo, effective_at, "
                       "posted_at, body_hash) VALUES (:t, 'ent_probe', 'probe', 'probe', now(), now(), 'x')"),
                  {"t": t})
        c.execute(text("INSERT INTO ledger.accounts (tenant_id, code, type, currency) VALUES (:t, 'asset:clearing', "
                       "'asset', 'INR') ON CONFLICT DO NOTHING"), {"t": t})
        c.execute(text("ALTER TABLE ledger.lines DISABLE TRIGGER USER"))
        c.execute(text("INSERT INTO ledger.lines (tenant_id, entry_id, line_no, account_code, side, amount_minor, "
                       "currency) VALUES (:t, 'ent_probe', 1, 'asset:clearing', 'D', 100, 'INR')"), {"t": t})
        c.execute(text("ALTER TABLE ledger.lines ENABLE TRIGGER USER"))
    try:
        n_before = len(posts)
        r = {x["name"]: x for x in wd.run_once()}
        assert r["ledger_unbalanced_entries"]["red"] and r["ledger_unbalanced_entries"]["value"] >= 1
        if not baseline["ledger_unbalanced_entries"]:
            assert len(posts) == n_before + 1 and "ledger_unbalanced_entries" in posts[-1]["text"]
        wd.run_once()
        assert len(posts) == n_before + (0 if baseline["ledger_unbalanced_entries"] else 1)   # no repeat
        assert 'nirantar_check_red{name="ledger_unbalanced_entries",severity="critical"} 1' in wd.prometheus()
    finally:
        with owner_engine.begin() as c:
            c.execute(text("ALTER TABLE ledger.lines DISABLE TRIGGER USER"))
            c.execute(text("DELETE FROM ledger.lines WHERE tenant_id=:t"), {"t": t})
            c.execute(text("ALTER TABLE ledger.lines ENABLE TRIGGER USER"))
            c.execute(text("ALTER TABLE ledger.entries DISABLE TRIGGER USER"))
            c.execute(text("DELETE FROM ledger.entries WHERE tenant_id=:t"), {"t": t})
            c.execute(text("ALTER TABLE ledger.entries ENABLE TRIGGER USER"))
    assert wd.checked_at is not None and wd.checked_at <= datetime.now(UTC)
