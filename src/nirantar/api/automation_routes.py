"""The kill switch (NIR-GOV-KILL-SWITCH-001): pause or resume all automated outreach and money movement for a business.

GET  /v1/automation          current state, who changed it and why
POST /v1/automation/pause    {reason}  — agents:operate; takes effect on the very next tool call
POST /v1/automation/resume   {reason}  — agents:operate
Every change is a new settings version (history) and an audit record.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import Depends, FastAPI
from pydantic import BaseModel, Field

from nirantar.api.deps import Services, require, services
from nirantar.audit.chain import AuditChain
from nirantar.core.clock import FixedClock
from nirantar.db.session import tenant_tx
from nirantar.db.stores import SqlAuditStore
from nirantar.security.rbac import Permission, Principal
from nirantar.settings import service as settings_service


class ReasonIn(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


def _state(v: Any) -> dict[str, Any]:
    return {"paused": bool(v.value.get("paused")), "reason": v.value.get("reason") or "", "version": v.version,
            "changed_by": v.changed_by, "changed_at": v.created_at.isoformat() if v.created_at else None}


def mount(app: FastAPI) -> None:
    @app.get("/v1/automation")
    def automation(p: Principal = Depends(require(Permission.READ)), s: Services = Depends(services)) -> dict[str, Any]:
        with tenant_tx(p.tenant_id, s.engine) as c:
            return _state(settings_service.get(c, p.tenant_id, "automation"))

    def _set(paused: bool, body: ReasonIn, p: Principal, s: Services) -> dict[str, Any]:
        now = datetime.now(UTC)
        actor = f"{p.kind}:{p.principal_id}"
        with tenant_tx(p.tenant_id, s.engine) as c:
            cur = settings_service.get(c, p.tenant_id, "automation")
            settings_service.update(c, p.tenant_id, "automation", {"paused": paused, "reason": body.reason},
                                    actor=actor, reason=body.reason, now=now, expected_version=cur.version)
            AuditChain(SqlAuditStore(c), FixedClock(now)).append(
                p.tenant_id, actor, "automation.paused" if paused else "automation.resumed", {"reason": body.reason})
            return _state(settings_service.get(c, p.tenant_id, "automation"))

    @app.get("/v1/overpayments")
    def overpayments(p: Principal = Depends(require(Permission.READ)),
                     s: Services = Depends(services)) -> dict[str, Any]:
        from sqlalchemy import text

        with tenant_tx(p.tenant_id, s.engine) as c:
            rows = [dict(r) for r in c.execute(text(
                "SELECT case_id, subject_id AS debit_id, customer_id, status, summary, opened_at, closed_at FROM "
                "ops.cases WHERE kind='overpayment' ORDER BY opened_at DESC LIMIT 200")).mappings()]
        for r in rows:
            r["opened_at"] = r["opened_at"].isoformat()
            r["closed_at"] = r["closed_at"].isoformat() if r["closed_at"] else None
        return {"items": rows}

    @app.post("/v1/overpayments/{case_id}/refund")
    def refund(case_id: str, body: ReasonIn, p: Principal = Depends(require(Permission.APPROVALS_DECIDE)),
               s: Services = Depends(services)) -> dict[str, Any]:
        """A customer paid twice for one charge (ADR-0031): a finance approver refunds the duplicate. Idempotent at
        the provider and in the ledger; audited."""
        from fastapi import HTTPException
        from sqlalchemy import text

        from nirantar.payments.domain import ProviderError
        from nirantar.payments.provider_retry import refund_overpayment
        from nirantar.payments.providers.resolver import ProviderResolver, provider_for

        now = datetime.now(UTC)
        actor = f"{p.kind}:{p.principal_id}"
        try:
            with tenant_tx(p.tenant_id, s.engine) as c:
                name = c.scalar(text("SELECT summary->>'provider' FROM ops.cases WHERE tenant_id=:t "
                                     "AND case_id=:id AND kind='overpayment'"), {"t": p.tenant_id, "id": case_id})
                if not name:
                    raise HTTPException(404, "overpayment not found")
                adapter = provider_for(s.provider or ProviderResolver(s.engine), p.tenant_id, name)
                out = refund_overpayment(c, p.tenant_id, case_id, adapter, actor, now)
                event = "overpayment.refunded" if out["status"] == "refunded" else "overpayment.refund_checked"
                AuditChain(SqlAuditStore(c), FixedClock(now)).append(
                    p.tenant_id, actor, event, {"case_id": case_id, "reason": body.reason, **out})
        except ProviderError as exc:
            raise HTTPException(502, "refund requires provider reconciliation") from exc
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        return out

    @app.post("/v1/automation/pause")
    def pause(body: ReasonIn, p: Principal = Depends(require(Permission.AGENTS_OPERATE)),
              s: Services = Depends(services)) -> dict[str, Any]:
        return _set(True, body, p, s)

    @app.post("/v1/automation/resume")
    def resume(body: ReasonIn, p: Principal = Depends(require(Permission.AGENTS_OPERATE)),
               s: Services = Depends(services)) -> dict[str, Any]:
        return _set(False, body, p, s)
