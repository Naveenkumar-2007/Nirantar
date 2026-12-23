"""LLM gateway v2 (ADR-0033): per-business AI usage, cost, budget and rate limit.

A business's AI work runs inside `llm_scope(engine, tenant_id)`. Inside the scope the gateway
- refuses a call when the business is over its monthly budget or its per-minute rate (`LLMBudgetExceeded`, a kind of
  LLMUnavailable — so every caller already falls back to its deterministic path: approved templates, keyword rules);
- records every provider attempt in ai.llm_calls with tokens and an estimated cost (hashes only, never the text).
Outside a scope (platform jobs, evals) nothing is metered.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml
from sqlalchemy import Connection, Engine, text

from nirantar.core.ids import new_id

if TYPE_CHECKING:
    from nirantar.llm.gateway import LLMCallRecord


@dataclass(frozen=True)
class Scope:
    engine: Engine
    tenant_id: str


_SCOPE: ContextVar[Scope | None] = ContextVar("nirantar_llm_scope", default=None)


@contextmanager
def llm_scope(engine: Engine, tenant_id: str) -> Iterator[None]:
    token = _SCOPE.set(Scope(engine, tenant_id))
    try:
        yield
    finally:
        _SCOPE.reset(token)


def current() -> Scope | None:
    return _SCOPE.get()


@cache
def prices() -> dict[str, tuple[float, float]]:
    default = Path(__file__).resolve().parents[1] / "settings" / "defaults" / "llm_routing.yaml"
    doc = yaml.safe_load(Path(os.environ.get("NIRANTAR_LLM_ROUTING") or default).read_text(encoding="utf-8"))
    table = doc.get("prices_usd_per_mtok") or {}
    return {k: (float(v[0]), float(v[1])) for k, v in table.items()}


def cost_usd_micro(model: str, prompt_tokens: int | None, completion_tokens: int | None) -> int:
    """Estimated cost in millionths of a USD (USD per 1M tokens × tokens = µUSD). Unknown token counts cost zero,
    unknown models are costed at `default` — never free."""
    p_in, p_out = prices().get(model) or prices().get("default", (1.0, 3.0))
    return round((prompt_tokens or 0) * p_in + (completion_tokens or 0) * p_out)


def limits(engine: Engine, tenant_id: str) -> tuple[float, int]:
    from nirantar.db.session import tenant_tx

    with tenant_tx(tenant_id, engine) as c:
        return _limits(c, tenant_id)


def _limits(c: Connection, tenant_id: str) -> tuple[float, int]:
    from nirantar.settings import service as settings
    from nirantar.settings.schema import AI

    ai = settings.model(c, tenant_id, "ai", AI)
    return ai.monthly_budget_usd, ai.max_calls_per_minute


def spend(engine: Engine, tenant_id: str, now: datetime) -> dict[str, Any]:
    from nirantar.db.session import tenant_tx

    month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    with tenant_tx(tenant_id, engine) as c:
        r = c.execute(text(
            "SELECT coalesce(sum(cost_usd_micro), 0) AS month_micro, "
            "count(*) FILTER (WHERE created_at >= :minute) AS last_minute FROM ai.llm_calls "
            "WHERE tenant_id=:t AND created_at >= :month"),
            {"t": tenant_id, "month": month, "minute": now - timedelta(minutes=1)}).one()
    return {"month_usd": int(r.month_micro) / 1e6, "last_minute_calls": int(r.last_minute)}


def check(now: datetime | None = None) -> None:
    """Before a model call: raise LLMBudgetExceeded when the scoped business is over its budget or rate."""
    from nirantar.llm.gateway import LLMBudgetExceeded

    sc = current()
    if sc is None:
        return
    budget, per_minute = limits(sc.engine, sc.tenant_id)
    used = spend(sc.engine, sc.tenant_id, now or datetime.now(UTC))
    if used["month_usd"] >= budget:
        raise LLMBudgetExceeded(f"monthly AI budget of ${budget:.2f} used (${used['month_usd']:.4f})")
    if used["last_minute_calls"] >= per_minute:
        raise LLMBudgetExceeded(f"AI rate limit: {per_minute} calls per minute")


def record(rec: LLMCallRecord) -> None:
    """After a provider attempt: persist it for the scoped business (never the prompt or the reply)."""
    from nirantar.db.session import tenant_tx

    sc = current()
    if sc is None:
        return
    with tenant_tx(sc.tenant_id, sc.engine) as c:
        c.execute(text(
            "INSERT INTO ai.llm_calls (tenant_id, call_id, task, provider, model, ok, error, latency_ms, "
            "prompt_tokens, completion_tokens, cost_usd_micro, input_sha256, output_sha256, guard) "
            "VALUES (:t, :id, :task, :p, :m, "
            ":ok, :err, :lat, :pt, :ct, :cost, :ih, :oh, CAST(:g AS jsonb))"),
            {"t": sc.tenant_id, "id": new_id("llm"), "task": rec.task, "p": rec.provider, "m": rec.model,
             "ok": rec.ok, "err": rec.error[:300] if rec.error else None, "lat": rec.latency_ms,
             "pt": rec.prompt_tokens, "ct": rec.completion_tokens,
             "cost": cost_usd_micro(rec.model, rec.prompt_tokens, rec.completion_tokens),
             "ih": rec.input_hash, "oh": rec.output_hash, "g": json.dumps(rec.guard, default=str)})


def summary(engine: Engine, tenant_id: str, now: datetime) -> dict[str, Any]:
    """This month: spend against budget, by task and by model, failure rate and latency — for the owner's AI page."""
    from nirantar.db.session import tenant_tx

    with tenant_tx(tenant_id, engine) as c:
        return summary_in_transaction(c, tenant_id, now)


def summary_in_transaction(c: Connection, tenant_id: str, now: datetime) -> dict[str, Any]:
    month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    budget, per_minute = _limits(c, tenant_id)
    rows = c.execute(text(
        "SELECT task, provider, model, count(*) AS calls, count(*) FILTER (WHERE ok) AS ok, "
        "coalesce(sum(prompt_tokens), 0) AS tin, coalesce(sum(completion_tokens), 0) AS tout, "
        "coalesce(sum(cost_usd_micro), 0) AS cost, "
        "percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_ms) AS p50, "
        "percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95 FROM ai.llm_calls WHERE tenant_id=:t AND "
        "created_at >= :m GROUP BY task, provider, model ORDER BY cost DESC"), {"t": tenant_id, "m": month}).all()
    items = [{"task": r.task, "provider": r.provider, "model": r.model, "calls": r.calls, "ok": r.ok,
              "tokens_in": int(r.tin), "tokens_out": int(r.tout), "cost_usd": int(r.cost) / 1e6,
              "latency_ms_p50": round(r.p50 or 0), "latency_ms_p95": round(r.p95 or 0)} for r in rows]
    used = sum(i["cost_usd"] for i in items)
    return {"month": month.date().isoformat(), "budget_usd": budget, "used_usd": round(used, 6),
            "remaining_usd": round(max(0.0, budget - used), 6), "max_calls_per_minute": per_minute,
            "calls": sum(i["calls"] for i in items), "failed": sum(i["calls"] - i["ok"] for i in items),
            "by_task_model": items, "cost_note": "estimated from the routing price table; the provider's bill wins"}
