"""Audited operator resolution of uncertain external actions."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.engine import Connection

from nirantar.audit.chain import AuditChain
from nirantar.db.stores import SqlAuditStore
from nirantar.mcp.gateway import EXECUTING_LEASE


class ResolutionError(ValueError):
    pass


def resolve(conn: Connection, tenant_id: str, action_id: str, *, actor: str,
            outcome: Literal["confirmed_executed", "confirmed_not_executed"],
            evidence_ref: str, provider_ref: str | None, now: datetime) -> dict[str, Any]:
    """An operator attests external evidence. This never creates a verified payment."""
    if not evidence_ref.strip():
        raise ResolutionError("provider evidence reference is required")
    if outcome == "confirmed_executed" and not provider_ref:
        raise ResolutionError("provider receipt is required for confirmed execution")
    key = conn.execute(text("SELECT idempotency_key FROM ops.actions WHERE tenant_id=:t AND action_id=:a"),
                       {"t": tenant_id, "a": action_id}).scalar_one_or_none()
    if key is None:
        raise ResolutionError("action not found")
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:t || '/' || :k, 0))"),
                 {"t": tenant_id, "k": key})
    row = conn.execute(text("SELECT * FROM ops.actions WHERE tenant_id=:t AND action_id=:a FOR UPDATE"),
                       {"t": tenant_id, "a": action_id}).one_or_none()
    if row is None:
        raise ResolutionError("action not found")
    resolution = {"outcome": outcome, "evidence_ref": evidence_ref, "provider_ref": provider_ref}
    previous = dict(row.result or {})
    if previous.get("resolution") == resolution:
        return {"action_id": action_id, "status": row.status, "resolution": resolution}
    if row.status not in ("failed", "executing"):
        raise ResolutionError("only an uncertain action can be resolved")
    if row.status == "executing" and now - row.updated_at < EXECUTING_LEASE:
        raise ResolutionError("action is still executing")
    status = "executed" if outcome == "confirmed_executed" else "proposed"
    result = {**previous, "resolution": resolution}
    if provider_ref:
        result["provider_ref"] = provider_ref
    conn.execute(text("UPDATE ops.actions SET status=:s, result=CAST(:r AS jsonb), updated_at=:n, "
                      "provider_request_id=coalesce(:pr, provider_request_id) WHERE tenant_id=:t AND action_id=:a"),
                 {"s": status, "r": json.dumps(result), "n": now, "pr": provider_ref, "t": tenant_id, "a": action_id})
    AuditChain(SqlAuditStore(conn)).append(tenant_id, actor, "action.resolved",
                                          {"action_id": action_id, **resolution, "previous_status": row.status})
    return {"action_id": action_id, "status": status, "resolution": resolution}
