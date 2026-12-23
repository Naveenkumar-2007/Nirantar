"""Opt-in Setu FIU sandbox endpoints. One operator-configured merchant per sandbox product."""
from __future__ import annotations

import hmac
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import timedelta
from typing import Annotated, Any
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy import text

from nirantar.api.deps import Services, require, services
from nirantar.core.canonical import sha256_hex
from nirantar.core.crypto import CryptoError, _keyring
from nirantar.core.demo import is_demo
from nirantar.db.session import tenant_tx
from nirantar.payments.setu_consent import SetuControl, SubmissionUnconfirmed
from nirantar.security.rbac import Permission, Principal

BASE = "https://fiu-sandbox.setu.co/v2/"
Reference = Annotated[str, Field(min_length=1, max_length=200, pattern=r"^\S+$")]


class Scope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    consent_id: UUID


class Create(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: AwareDatetime
    end: AwareDatetime
    days: int = Field(strict=True, ge=1, le=365)


class SelectAccount(Scope):
    account_selector: str = Field(pattern="^[0-9a-f]{64}$")


class Session(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: UUID


class Compare(Session):
    snapshot_id: Reference
    statement_hash: str = Field(pattern="^[0-9a-f]{64}$")
    utr_by_transaction: dict[Reference, Reference] = Field(min_length=1, max_length=5000)


class PrivateRoute(APIRoute):
    def get_route_handler(self) -> Callable[..., Any]:
        handler = super().get_route_handler()

        async def private(request: Request) -> Response:
            try:
                res = await handler(request)
            except RequestValidationError:
                raise HTTPException(422, "Invalid banking request") from None
            res.headers["Cache-Control"] = "no-store"
            return res

        return private


def _tenant() -> str:
    tenant = os.getenv("SETU_TENANT_ID", "")
    if (not tenant or os.getenv("NIRANTAR_SETU_SANDBOX") != "1" or is_demo()
            or os.getenv("NIRANTAR_ENV", "local") not in ("local", "test", "staging")
            or os.getenv("SETU_BASE_URL", BASE) != BASE):
        raise HTTPException(503, "FIU sandbox disabled")
    return tenant


@contextmanager
def _control(svc: Services, tenant: str, actor: str) -> Iterator[SetuControl]:
    if tenant != _tenant():
        raise HTTPException(403, "FIU access denied")
    product = os.getenv("SETU_PRODUCT_INSTANCE_ID", "")
    headers = {"x-client-id": os.getenv("SETU_CLIENT_ID", ""), "x-client-secret": os.getenv("SETU_CLIENT_SECRET", ""),
               "x-product-instance-id": product}
    if (not os.getenv("DATA_KEYS") or len(set(headers.values())) != 3
            or any(not v or not v.isascii() or not v.isprintable() or v.strip() != v for v in headers.values())):
        raise HTTPException(503, "FIU sandbox not configured")
    try:
        if _keyring()[0] == "dev":
            raise CryptoError("development key")
    except (CryptoError, ValueError):
        raise HTTPException(503, "FIU storage not configured") from None
    try:
        with httpx.Client(base_url=BASE, headers=headers, follow_redirects=False, trust_env=False,
                          timeout=12, transport=svc.extra.get("setu_transport")) as client:
            yield SetuControl(svc.engine, tenant, product, actor, client)
    except SubmissionUnconfirmed:
        raise HTTPException(409, {"code": "fiu_submission_unconfirmed", "retry_allowed": False}) from None
    except (ValueError, CryptoError, httpx.HTTPError):
        raise HTTPException(409, "FIU operation unavailable or unconfirmed. Check status before retrying.") from None


def finance(p: Principal = Depends(require(Permission.APPROVALS_DECIDE)),
            svc: Services = Depends(services)) -> Iterator[SetuControl]:
    if p.kind != "user":
        raise HTTPException(403, "Finance user required")
    with _control(svc, p.tenant_id, f"user:{p.principal_id}") as control:
        yield control


def mount(app: FastAPI) -> None:
    router = APIRouter(prefix="/v1/banking/setu", route_class=PrivateRoute)

    @router.post("/consents", status_code=201)
    def create(body: Create, idempotency_key: UUID = Header(), ctl: SetuControl = Depends(finance)) -> dict[str, str]:
        vua = os.getenv("SETU_SANDBOX_VUA", "")
        if not vua:
            raise HTTPException(503, "Sandbox test account not configured")
        consent, url = ctl.create(vua, body.start, body.end, days=body.days, key=idempotency_key)
        return {"consent_id": str(consent.consent_id), "status": "PENDING", "url": url}

    @router.post("/consents/status")
    def inspect(body: Scope, ctl: SetuControl = Depends(finance)) -> dict[str, str]:
        return ctl.inspect(ctl.restore(body.consent_id))

    @router.post("/sessions", status_code=201)
    def session(body: SelectAccount, idempotency_key: UUID = Header(),
                ctl: SetuControl = Depends(finance)) -> dict[str, str]:
        sid = ctl.selected_session(ctl.restore(body.consent_id), key=idempotency_key, selector=body.account_selector)
        return {"session_id": str(sid), "status": "PENDING"}

    @router.post("/consents/revoke")
    def revoke(body: Scope, idempotency_key: UUID = Header(), ctl: SetuControl = Depends(finance)) -> dict[str, str]:
        ctl.revoke(ctl.restore(body.consent_id), key=idempotency_key)
        return {"status": "REVOKED"}

    @router.post("/consents/revocation-status")
    def revocation_status(body: Scope, ctl: SetuControl = Depends(finance)) -> dict[str, Any]:
        return ctl.revocation_status(body.consent_id)

    @router.post("/sessions/credits")
    def preview(body: Session, ctl: SetuControl = Depends(finance)) -> dict[str, Any]:
        return ctl.preview(body.session_id, timedelta(hours=24))

    @router.post("/reconcile")
    def compare(body: Compare, ctl: SetuControl = Depends(finance)) -> dict[str, Any]:
        with tenant_tx(ctl.tenant, ctl.engine) as c:
            saved = c.execute(text("SELECT report,content_hash FROM billing.settlement_snapshots "
                                   "WHERE tenant_id=:t AND snapshot_id=:s"),
                              {"t": ctl.tenant, "s": body.snapshot_id}).one_or_none()
            if not saved or saved.content_hash != sha256_hex(saved.report) or not saved.report.get("items"):
                raise HTTPException(409, "Missing or invalid settlement snapshot")
        result = ctl.reconcile(body.session_id, snapshot_id=body.snapshot_id,
                               utr_by_transaction=body.utr_by_transaction, max_age=timedelta(hours=24),
                               statement_hash=body.statement_hash)
        return {key: result[key] for key in ("comparison_id", "source", "all_matched", "requires_review",
                                             "bank_statement_verified")}

    app.include_router(router)
    relay = APIRouter(prefix="/internal/setu", route_class=PrivateRoute, include_in_schema=False)

    @relay.post("/consent", status_code=204)
    def notification(body: dict[str, Any], authorization: str = Header(default=""),
                     svc: Services = Depends(services)) -> Response:
        # Internal relay contract only. The upstream receiver must authenticate Setu independently.
        secret = os.getenv("SETU_RELAY_TOKEN", "")
        if (len(secret) < 32 or not secret.isascii() or not authorization.isascii()
                or secret == os.getenv("SETU_CLIENT_SECRET")
                or not hmac.compare_digest(authorization, "Bearer " + secret)):
            raise HTTPException(401, "Authenticated FIU relay required")
        with _control(svc, _tenant(), "system:setu-relay") as ctl:
            ctl.notification(body)
        return Response(status_code=204)

    app.include_router(relay)
