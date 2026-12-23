"""Ops watchdog (ADR-0037): platform health checks for a self-hosted install with no monitoring team.

Every few minutes the services process evaluates the checks below against the database (as the platform owner role,
across businesses — counts only, never business data). Results are served as
- Prometheus text at /metrics on the services port (scrape it if you run Prometheus; rules in deploy/alerts.yml);
- JSON at /ops/health;
- and, when a check turns red (or back to green), a POST to OPS_ALERT_WEBHOOK (Slack / Discord / any HTTP endpoint;
  body {"text": ...}). An alert is sent on the transition, not every cycle.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import httpx
from sqlalchemy import Engine, text
from sqlalchemy.engine import Connection


@dataclass(frozen=True)
class Check:
    name: str
    severity: str                         # critical | warning
    sql: str
    red: Callable[[float], bool]
    explain: str


CHECKS: tuple[Check, ...] = (
    Check("unallocated_invoice_receipts", "warning",
          "SELECT count(*) FROM (SELECT tenant_id,currency FROM ledger.lines "
          "WHERE account_code='liability:unallocated_receipts' GROUP BY tenant_id,currency "
          "HAVING sum(CASE WHEN side='C' THEN amount_minor ELSE -amount_minor END) <> 0) balances",
          lambda v: v > 0, "unallocated invoice receipts require finance review"),
    Check("bank_comparisons_requiring_review", "warning",
          "SELECT count(*) FROM (SELECT DISTINCT ON (tenant_id,snapshot_id) result FROM billing.bank_comparisons "
          "ORDER BY tenant_id,snapshot_id,created_at DESC,comparison_id DESC) latest "
          "WHERE result->>'requires_review'='true'",
          lambda v: v > 0, "settlement comparisons have open bank or local payment exceptions"),
    Check("webhook_conflicts_24h", "critical",
          "SELECT count(*) FROM ingest.webhook_conflicts WHERE detected_at>=now()-interval '24 hours'",
          lambda v: v > 0, "authenticated webhook ID reused with different content. Reconcile provider records"),
    Check("dead_provider_events", "critical",
          "SELECT count(*) FROM ingest.provider_events WHERE status='dead'",
          lambda v: v > 0, "provider event processing exhausted retries or needs investigation"),
    Check("expired_action_leases", "critical",
          "SELECT count(*) FROM ops.actions WHERE status='executing' AND updated_at <= now() - interval '10 minutes'",
          lambda v: v > 0, "action execution lease expired. Reconcile provider evidence before retrying"),
    Check("unreviewed_contact_holds_24h", "warning",
          "SELECT count(*) FROM ops.cases WHERE kind='collections' AND summary->>'contact_hold'='true' "
          "AND opened_at < now() - interval '24 hours'",
          lambda v: v > 0, "customer contact holds older than a day need operator review"),
    Check("ledger_unbalanced_entries", "critical",
          "SELECT count(*) FROM (SELECT tenant_id, entry_id FROM ledger.lines GROUP BY tenant_id, entry_id HAVING "
          "sum(CASE WHEN side='D' THEN amount_minor ELSE -amount_minor END) <> 0) x",
          lambda v: v > 0, "a ledger entry whose debits and credits differ: money records are wrong — stop and look"),
    Check("outbox_unpublished_10m", "critical",
          "SELECT count(*) FROM events.outbox WHERE published_at IS NULL AND "
          "created_at < now() - interval '10 minutes'",
          lambda v: v > 0, "events older than 10 minutes not relayed: workflows are not being started or signalled "
                           "(is the services process running? Redpanda?)"),
    Check("dead_letters_1h", "warning",
          "SELECT count(*) FROM events.consumer_dead_letters WHERE replayed_at IS NULL AND "
          "created_at > now() - interval '1 hour'",
          lambda v: v >= 5, "events the bridge could not handle in the last hour (admin replay-events after a fix)"),
    Check("failed_actions_ratio_1h", "warning",
          "SELECT coalesce(avg((status = 'failed')::int), 0) FROM ops.actions WHERE created_at > now() - "
          "interval '1 hour' HAVING count(*) >= 10",
          lambda v: v > 0.25, "over 25% of agent actions failed in the last hour (a channel or provider is down?)"),
    Check("failed_messages_ratio_24h", "warning",
          "SELECT coalesce(avg((status = 'failed')::int), 0) FROM comms.messages WHERE direction='outbound' AND "
          "created_at > now() - interval '24 hours' HAVING count(*) >= 10",
          lambda v: v > 0.2, "over 20% of customer messages failed to deliver (expired WhatsApp token? DLT?)"),
    Check("llm_failure_ratio_1h", "warning",
          "SELECT coalesce(avg((NOT ok)::int), 0) FROM ai.llm_calls WHERE created_at > now() - interval '1 hour' "
          "HAVING count(*) >= 10",
          lambda v: v > 0.5, "most AI calls failed in the last hour (retired model? key? run admin check-llm) — "
                             "recovery continues on templates and rules"),
    Check("approvals_waiting_24h", "warning",
          "SELECT count(*) FROM ops.approvals WHERE status='pending' AND requested_at < now() - interval '24 hours'",
          lambda v: v > 0, "actions waiting more than a day for a person to approve"),
    Check("businesses_paused", "warning",
          "SELECT count(DISTINCT tenant_id) FROM config.settings_versions s WHERE namespace='automation' AND version = "
          "(SELECT max(version) FROM config.settings_versions x WHERE x.tenant_id=s.tenant_id AND "
          "x.namespace='automation') AND (value->>'paused')::boolean",
          lambda v: v > 0, "businesses with automation paused by the kill switch (expected if someone paused it)"),
)


def evaluate(conn: Connection) -> list[dict[str, Any]]:
    out = []
    for ch in CHECKS:
        try:
            v = conn.execute(text(ch.sql)).scalar()
            value = float(v or 0)
            out.append({"name": ch.name, "severity": ch.severity, "value": value, "red": ch.red(value),
                        "explain": ch.explain})
        except Exception as exc:                    # a broken check is itself a problem worth seeing
            conn.rollback()
            out.append({"name": ch.name, "severity": ch.severity, "value": -1.0, "red": True,
                        "explain": f"check failed: {type(exc).__name__}"})
    return out


@dataclass
class Watchdog:
    engine: Engine                                  # platform owner role (cross-business counts)
    webhook: str | None = field(default_factory=lambda: os.environ.get("OPS_ALERT_WEBHOOK") or None)
    last: list[dict[str, Any]] = field(default_factory=list)
    checked_at: datetime | None = None
    alerts_sent: int = 0
    delivery_failures: int = 0
    pending: dict[str, str] = field(default_factory=dict)
    client: httpx.Client = field(default_factory=lambda: httpx.Client(timeout=10))

    def run_once(self, now: datetime | None = None) -> list[dict[str, Any]]:
        with self.engine.connect() as c:
            results = evaluate(c)
        before = {r["name"]: r["red"] for r in self.last}
        changed = [r for r in results if before.get(r["name"], False) != r["red"]]
        self.last, self.checked_at = results, now or datetime.now(UTC)
        if self.webhook:
            for r in changed:
                state = "🔴" if r["red"] else "✅"
                detail = f" — {r['explain']}" if r["red"] else " (recovered)"
                self.pending[r["name"]] = f"{state} {r['severity'].upper()} {r['name']} = {r['value']:g}{detail}"
        if self.webhook and self.pending:
            lines = list(self.pending.values())
            try:
                self.client.post(self.webhook, content=json.dumps({"text": "Nirantar ops\n" + "\n".join(lines)}),
                                 headers={"Content-Type": "application/json"}).raise_for_status()
                self.alerts_sent += 1
                self.pending.clear()
            except httpx.HTTPError:
                self.delivery_failures += 1
        return results

    def prometheus(self) -> str:
        lines = ["# HELP nirantar_check_value Ops watchdog check value", "# TYPE nirantar_check_value gauge",
                 "# HELP nirantar_check_red 1 when the check is failing", "# TYPE nirantar_check_red gauge"]
        for r in self.last:
            labels = f'name="{r["name"]}",severity="{r["severity"]}"'
            lines += [f"nirantar_check_value{{{labels}}} {r['value']:g}",
                      f"nirantar_check_red{{{labels}}} {int(r['red'])}"]
        lines += ["# TYPE nirantar_watchdog_delivery_failures_total counter",
                  f"nirantar_watchdog_delivery_failures_total {self.delivery_failures}",
                  "# TYPE nirantar_watchdog_pending_alerts gauge",
                  f"nirantar_watchdog_pending_alerts {len(self.pending)}",
                  "# TYPE nirantar_watchdog_last_run_timestamp gauge",
                  f"nirantar_watchdog_last_run_timestamp {self.checked_at.timestamp() if self.checked_at else 0:.0f}"]
        return "\n".join(lines) + "\n"
