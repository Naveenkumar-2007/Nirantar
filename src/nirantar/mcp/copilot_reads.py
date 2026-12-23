"""Allowlisted read-only business tools. The API supplies the tenant, never the model."""
from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import Engine, text
from sqlalchemy.engine import Connection

from nirantar.db.session import tenant_tx
from nirantar.llm.usage import llm_scope, summary


def _rows(c: Connection, sql: str, **p: Any) -> list[dict[str, Any]]:
    return [dict(r._mapping) for r in c.execute(text(sql), p)]


def _days(args: dict[str, Any], default: int = 30) -> int:
    try:
        return max(1, min(90, int(args.get("days", default))))
    except (TypeError, ValueError):
        return default


def t_overview(c: Connection, tenant: str, now: datetime, args: dict[str, Any]) -> Any:
    from nirantar.api import queries

    o = queries.overview(c, now)
    o.pop("experiment", None)
    return o


def t_recovery_trend(c: Connection, tenant: str, now: datetime, args: dict[str, Any]) -> Any:
    from nirantar.api.queries import recovery_trend

    since = now - timedelta(days=_days(args, 14))
    failed = _rows(c, "SELECT (created_at AT TIME ZONE 'UTC')::date AS day, count(*) AS failed_payments, "
                      "coalesce(sum(amount_minor), 0) AS failed_minor FROM billing.payments WHERE status='failed' "
                      "AND created_at BETWEEN :s AND :end GROUP BY 1 ORDER BY 1", s=since, end=now)
    rec = recovery_trend(c, since, now)
    return {"days": _days(args, 14), "failed_by_day": failed, "verified_recovered_by_day": rec,
            "note": "amounts in paise (minor units); recovered = provider-verified only"}


def t_failure_reasons(c: Connection, tenant: str, now: datetime, args: dict[str, Any]) -> Any:
    from nirantar.agents.failure_triage import TriageIn, triage

    rows = _rows(c, "SELECT coalesce(error_code, 'unknown') AS code, max(error_reason) AS reason, count(*) AS n, "
                    "coalesce(sum(amount_minor), 0) AS amount_minor FROM billing.payments WHERE status='failed' AND "
                    "created_at >= :s GROUP BY 1 ORDER BY n DESC LIMIT 12", s=now - timedelta(days=_days(args)))
    for r in rows:
        r["category"] = triage(TriageIn(error_code=r["code"], error_reason=r["reason"]), None).category
        r.pop("reason")
    return {"days": _days(args), "by_code": rows}


def t_list_debits(c: Connection, tenant: str, now: datetime, args: dict[str, Any]) -> Any:
    from nirantar.api import queries

    status = args.get("status") if args.get("status") in ("failed", "scheduled", "succeeded", "cancelled") else None
    from nirantar.agents.failure_triage import TriageIn, triage

    items = queries.debits(c, status, min(20, int(args.get("limit", 10) or 10)), None)["items"]
    reasons: dict[str, str | None] = dict(c.execute(text(
        "SELECT DISTINCT ON (debit_id) debit_id, error_reason FROM billing.payments WHERE status='failed' AND "
        "debit_id = ANY(:ids) ORDER BY debit_id, created_at DESC"), {"ids": [r["debit_id"] for r in items]}).all())
    out = []
    for r in items:
        row = {k: r[k] for k in ("debit_id", "display_name", "scheduled_for", "amount_minor", "status",
                                 "attempt_count", "last_error_code")}
        if r["status"] == "failed":
            row["failure_category"] = triage(TriageIn(error_code=r["last_error_code"],
                                                      error_reason=reasons.get(r["debit_id"])), None).category
        out.append(row)
    return out


def t_debit_detail(c: Connection, tenant: str, now: datetime, args: dict[str, Any]) -> Any:
    from nirantar.api import queries

    d = queries.debit_detail(c, str(args.get("debit_id", "")))
    if d is None:
        return {"error": "no such debit in this business"}
    deb = {k: d["debit"].get(k) for k in ("debit_id", "display_name", "scheduled_for", "amount_minor", "status",
                                          "attempt_count", "last_error_code")}
    return {"debit": deb, "timeline": [{"at": t["at"], "kind": t["kind"], "title": t["title"]}
                                       for t in d["timeline"][-15:]]}


def t_find_customer(c: Connection, tenant: str, now: datetime, args: dict[str, Any]) -> Any:
    q = str(args.get("name", ""))[:60]
    if len(q) < 2:
        return {"error": "give at least 2 letters of the name or reference"}
    return _rows(c, "SELECT cu.customer_id, cu.display_name, cu.external_ref, cu.preferred_language, "
                    "(SELECT count(*) FROM billing.debits d WHERE d.customer_id=cu.customer_id AND d.status='failed') "
                    "AS failed_debits, (SELECT coalesce(sum(i.amount_minor - i.paid_minor), 0) FROM billing.invoices i "
                    "WHERE i.customer_id=cu.customer_id AND i.status IN ('open','partially_paid')) "
                    "AS invoices_owed_minor "
                    "FROM billing.customers cu WHERE cu.display_name ILIKE :q OR cu.external_ref ILIKE :q LIMIT 5",
                 q=f"%{q}%")


def t_checkout_recovery(c: Connection, tenant: str, now: datetime, args: dict[str, Any]) -> Any:
    from nirantar.checkout.service import stats

    return stats(c, now, _days(args))


def t_receivables_ageing(c: Connection, tenant: str, now: datetime, args: dict[str, Any]) -> Any:
    from nirantar.receivables.service import ageing

    out = ageing(c, now.date())
    out["top_debtors"] = _rows(c, "SELECT cu.display_name, cu.customer_id, sum(i.amount_minor - i.paid_minor) AS "
                                  "owed_minor, min(i.due_on) AS oldest_due FROM billing.invoices i JOIN "
                                  "billing.customers cu ON cu.tenant_id=i.tenant_id AND cu.customer_id=i.customer_id "
                                  "WHERE i.status IN ('open','partially_paid') GROUP BY 1, 2 ORDER BY 3 DESC LIMIT 5")
    return out


def t_pending_approvals(c: Connection, tenant: str, now: datetime, args: dict[str, Any]) -> Any:
    from nirantar.api import queries

    return [{k: a.get(k) for k in ("approval_id", "tool_name", "reason", "requested_at", "expires_at")}
            for a in queries.approvals(c, "pending")[:10]]


def t_rules(c: Connection, tenant: str, now: datetime, args: dict[str, Any]) -> Any:
    from nirantar.rag.store import retrieve_compliance

    hits = retrieve_compliance(c, str(args.get("question", ""))[:300], k=4)
    return [{"id": h.doc_id, "title": h.title, "section": h.section_path, "text": h.text[:700]} for h in hits]


def t_ai_usage(c: Connection, tenant: str, now: datetime, args: dict[str, Any]) -> Any:
    return {"note": "see the AI usage summary"}            # replaced at run time (needs the engine, not a txn)


ToolFn = Callable[[Connection, str, datetime, dict[str, Any]], Any]
TOOLS: dict[str, tuple[ToolFn, str]] = {
    "overview": (t_overview, "headline numbers: debits by status, failed, verified recovered, recovery rate, "
                             "agent actions (30d), pending approvals, open cases"),
    "recovery_trend": (t_recovery_trend, "args {days}: failed payments and verified recoveries per day"),
    "failure_reasons": (t_failure_reasons, "args {days}: why payments failed, by bank code and category"),
    "list_debits": (t_list_debits, "args {status: failed|scheduled|succeeded|cancelled, limit<=20}: recent debits"),
    "debit_detail": (t_debit_detail, "args {debit_id}: one debit and its timeline (events and agent actions)"),
    "find_customer": (t_find_customer, "args {name}: customers by name or reference, failed debits, invoice dues"),
    "checkout_recovery": (t_checkout_recovery, "args {days}: abandoned-checkout funnel and verified recovery"),
    "receivables_ageing": (t_receivables_ageing, "B2B invoices: ageing buckets and top debtors"),
    "pending_approvals": (t_pending_approvals, "actions waiting for a person to approve"),
    "rules": (t_rules, "args {question}: the binding Indian rules (RBI, NPCI, TRAI) and internal policies"),
    "ai_usage": (t_ai_usage, "this month's AI spend against the budget"),
}


@dataclass(frozen=True)
class CopilotReads:
    _engine: Engine
    _tenant: str

    def scope(self) -> AbstractContextManager[None]:
        return llm_scope(self._engine, self._tenant)

    def catalogue(self) -> str:
        return "\n".join(f"- {k}: {v[1]}" for k, v in TOOLS.items())

    def read(self, tool: str, args: dict[str, Any], now: datetime) -> Any:
        if tool not in TOOLS or {"tenant_id", "tenant", "merchant_id"}.intersection(args):
            return {"error": "invalid_tool_request"}
        if tool == "ai_usage":
            return summary(self._engine, self._tenant, now)
        with tenant_tx(self._tenant, self._engine) as c:
            c.execute(text("SET TRANSACTION READ ONLY"))
            c.execute(text("SET LOCAL statement_timeout = '5s'"))
            return TOOLS[tool][0](c, self._tenant, now, args)
