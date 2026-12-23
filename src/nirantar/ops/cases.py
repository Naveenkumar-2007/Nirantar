"""Assign operational cases without changing recovery or payment state."""
from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from nirantar.audit.chain import AuditChain
from nirantar.db.stores import SqlAuditStore


def release_contact_hold(conn: Connection, tenant: str, case_id: str, actor: str, evidence_ref: str) -> dict[str, Any]:
    """Release only this reviewed hold. Other cases, opt-outs and debit state remain independent."""
    row = conn.execute(text("SELECT summary FROM ops.cases WHERE tenant_id=:t AND case_id=:c "
                            "AND kind='collections' FOR UPDATE"), {"t": tenant, "c": case_id}).one_or_none()
    if row is None:
        raise LookupError("collections case not found")
    if row.summary.get("contact_hold") is not True:
        raise ValueError("no active contact hold on this case")
    conn.execute(text("UPDATE ops.cases SET summary=jsonb_set(summary, '{contact_hold}', 'false'::jsonb) "
                      "WHERE tenant_id=:t AND case_id=:c"), {"t": tenant, "c": case_id})
    record = {"case_id": case_id, "contact_hold": False, "evidence_ref": evidence_ref}
    AuditChain(SqlAuditStore(conn)).append(tenant, actor, "case.contact_hold_released", record)
    return record


def assign(conn: Connection, tenant: str, case_id: str, assignee: str | None,
           actor: str, note: str, expected_assignee: str | None) -> dict[str, Any]:
    row = conn.execute(text("SELECT summary FROM ops.cases WHERE tenant_id=:t AND case_id=:c FOR UPDATE"),
                       {"t": tenant, "c": case_id}).one_or_none()
    if row is None:
        raise LookupError("case not found")
    previous = (row.summary or {}).get("assignee")
    if previous != expected_assignee:
        raise ValueError("case assignment changed; reload before assigning")
    conn.execute(text("UPDATE ops.cases SET summary=jsonb_set(summary, '{assignee}', "
                      "coalesce(to_jsonb(CAST(:a AS text)), 'null'::jsonb)) WHERE tenant_id=:t AND case_id=:c"),
                 {"a": assignee, "t": tenant, "c": case_id})
    AuditChain(SqlAuditStore(conn)).append(tenant, actor, "case.assigned",
                                          {"case_id": case_id, "previous": previous,
                                           "assignee": assignee, "note": note})
    return {"case_id": case_id, "assignee": assignee}
