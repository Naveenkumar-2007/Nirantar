"""Trusted FIU control plane. Encrypted bindings and hashed audit receipts. Never auto-retry POSTs."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import Connection, Engine, text

from nirantar.audit.chain import AuditChain
from nirantar.core.canonical import sha256_hex
from nirantar.db.session import tenant_tx
from nirantar.db.stores import SqlAuditStore
from nirantar.payments import setu_store
from nirantar.payments.setu import DepositGrant, _account, _active, _statement, _time, reconcile_session


class SubmissionUnconfirmed(ValueError):
    """A provider POST was attempted. Reconcile its outcome before any further submission."""


@dataclass(frozen=True, repr=False)
class Consent:
    tenant: str
    consent_id: UUID
    start: datetime
    end: datetime


@dataclass(frozen=True)
class SetuControl:
    """Bind once to an onboarded FIU product and merchant. The client supplies the product's auth."""
    engine: Engine
    tenant: str
    product: str
    actor: str
    client: httpx.Client

    def __post_init__(self) -> None:
        base = self.client.base_url
        if (not self.tenant or not self.product.strip() or not self.actor.strip() or base.scheme != "https"
                or base.port is not None or base.fragment
                or not base.host.endswith(".setu.co") or base.path != "/v2/" or base.query or base.userinfo):
            raise ValueError("invalid FIU configuration")

    def _receipt(self, action: str, value: Any, *, reserve: bool = False, require: bool = False) -> None:
        payload = {"product": self.product, "origin": str(self.client.base_url), "receipt": value}
        with tenant_tx(self.tenant, self.engine) as c:
            store = SqlAuditStore(c)
            store.last(self.tenant)  # serialise request reservations with the tenant's audit chain
            if reserve and action != "bank.revoke.requested":
                setu_store.require_active(c, self.tenant)
            if require or reserve:
                prior = c.scalar(text("SELECT 1 FROM audit.records WHERE tenant_id=:t AND action=:a "
                                      "AND data_hash=:h LIMIT 1"),
                                 {"t": self.tenant, "a": action, "h": sha256_hex(payload)})
                if bool(prior) != require:
                    raise ValueError("missing FIU binding or previously submitted operation")
            if not require:
                AuditChain(store).append(self.tenant, self.actor, action, payload)

    def _post(self, action: str, path: str, body: dict[str, Any] | None, key: UUID) -> dict[str, Any]:
        if not isinstance(key, UUID):
            raise ValueError("operation UUID required")
        self._receipt(action + ".requested", str(key), reserve=True)
        try:
            response = self.client.post(path, json=body, timeout=12, follow_redirects=False)
            if response.status_code not in (200, 201, 202):
                raise ValueError
            result = response.json()
            if not isinstance(result, dict):
                raise ValueError
            return result
        except (ValueError, httpx.HTTPError):
            self._receipt(action + ".unconfirmed", str(key))
            raise SubmissionUnconfirmed("FIU submission unconfirmed, reconcile before retry") from None

    def create(self, vua: str, start: datetime, end: datetime, *, days: int, key: UUID) -> tuple[Consent, str]:
        """Renew by creating a fresh pending consent. Never extend an existing approval locally."""
        if (not re.fullmatch(r"[0-9]{10}(?:@[A-Za-z0-9.-]+)?", vua) or type(days) is not int or not 1 <= days <= 365
                or start.tzinfo is None or end.tzinfo is None or not start < end <= datetime.now(UTC)):
            raise ValueError("invalid consent scope")
        body = {"vua": vua, "dataRange": {"from": start.isoformat(), "to": end.isoformat()},
                "consentDuration": {"unit": "DAY", "value": str(days)}}
        result = self._post("bank.consent", "consents", body, key)
        try:
            consent = Consent(self.tenant, UUID(result["id"]), start, end)
            link = httpx.URL(result["url"])
            if (result["status"] != "PENDING" or link.scheme != "https" or link.userinfo
                    or link.host != self.client.base_url.host or link.port is not None
                    or link.path != f"/v2/consents/webview/{consent.consent_id}"):
                raise ValueError
        except (TypeError, AttributeError, ValueError, KeyError, httpx.InvalidURL):
            self._receipt("bank.consent.unconfirmed", str(key))
            raise SubmissionUnconfirmed("invalid consent acknowledgement") from None
        with tenant_tx(self.tenant, self.engine) as c:
            store = SqlAuditStore(c)
            store.last(self.tenant)
            check_allowed(c, self.tenant, str(consent.consent_id))
            setu_store.put(c, self.tenant, self.product, str(self.client.base_url), consent.consent_id,
                           datetime.now(UTC) + timedelta(days=days),
                           {"start": start.isoformat(), "end": end.isoformat()})
            AuditChain(store).append(self.tenant, self.actor, "bank.consent.pending", {
                "product": self.product, "origin": str(self.client.base_url), "receipt": self._binding(consent)})
        return consent, str(link)

    def restore(self, consent_id: UUID) -> Consent:
        """Recover a pending binding. Only an authenticated provider read can establish ACTIVE."""
        with tenant_tx(self.tenant, self.engine) as c:
            check_allowed(c, self.tenant, str(consent_id))
            data = setu_store.read(c, self.tenant, self.product, str(self.client.base_url),
                                   "consent", consent_id, datetime.now(UTC))
            return Consent(self.tenant, consent_id, _time(data["start"]), _time(data["end"]))

    def grant(self, session_id: UUID) -> DepositGrant:
        with tenant_tx(self.tenant, self.engine) as c:
            return stored_grant(c, self.tenant, self.product, self.client, session_id, datetime.now(UTC))

    def preview(self, session_id: UUID, max_age: timedelta) -> dict[str, Any]:
        """Expose minimal credits only after a fresh provider read and local revocation check."""
        grant = self.grant(session_id)
        receipt = {"session_hash": sha256_hex([self.tenant, self.product, str(session_id)])}
        try:
            now = datetime.now(UTC)
            if max_age <= timedelta(0) or now - grant.end > max_age:
                raise ValueError("expired evidence")
            _active(self.client, grant, now, self._block)
            ensure_allowed(self.engine, self.tenant, str(grant.consent_id))
            result = _statement(self.client, grant, tenant=self.tenant, now=datetime.now(UTC))
            _active(self.client, grant, datetime.now(UTC), self._block)
            with tenant_tx(self.tenant, self.engine) as c:
                store = SqlAuditStore(c)
                store.last(self.tenant)
                now = datetime.now(UTC)
                if (now - grant.end > max_age or now >= grant.expires
                        or stored_grant(c, self.tenant, self.product, self.client, session_id, now) != grant):
                    raise ValueError("stale grant")
                AuditChain(store).append(self.tenant, self.actor, "bank.statement.preview",
                                         {**receipt, "status": result["status"],
                                          "statement_hash": result.get("statement_hash")})
            return result
        except ValueError:
            self._receipt("bank.statement.denied", receipt)
            raise

    def reconcile(self, session_id: UUID, *, snapshot_id: str, utr_by_transaction: dict[str, str],
                  max_age: timedelta, approved_splits: list[list[str]] | None = None,
                  statement_hash: str | None = None) -> dict[str, Any]:
        """Resolve account and dates from encrypted storage, never from an operator request."""
        return reconcile_session(self.engine, self.client, self.grant(session_id), tenant=self.tenant,
                                 product=self.product, actor=self.actor, snapshot_id=snapshot_id,
                                 utr_by_transaction=utr_by_transaction, max_age=max_age,
                                 approved_splits=approved_splits, statement_hash=statement_hash)

    def _block(self, cid: UUID, reason: str) -> None:
        with tenant_tx(self.tenant, self.engine) as c:
            store = SqlAuditStore(c)
            store.last(self.tenant)
            if blocked(c, self.tenant, str(cid)):
                return
            c.execute(text("DELETE FROM billing.setu_bindings WHERE tenant_id=:t AND consent_hash=:h"),
                      {"t": self.tenant, "h": setu_store.identifier(self.tenant, "consent", cid)})
            chain = AuditChain(store)
            chain.append(self.tenant, self.actor, "bank.consent.blocked", str(cid))
            chain.append(self.tenant, self.actor, "bank.consent.suppressed", [str(cid), reason])
            if reason == "LOCAL_REVOKE":
                chain.append(self.tenant, self.actor, "bank.revoke.scope",
                             {"product": self.product, "origin": str(self.client.base_url), "receipt": str(cid)})

    def revocation_status(self, cid: UUID) -> dict[str, Any]:
        """Read only status after local withdrawal. Never restore a deleted grant or replay the POST."""
        self._receipt("bank.revoke.scope", str(cid), require=True)
        with tenant_tx(self.tenant, self.engine) as c:
            if not blocked(c, self.tenant, str(cid)):
                raise ValueError("missing local block")
        status = "UNCONFIRMED"
        try:
            response = self.client.get(f"consents/{cid}", timeout=12, follow_redirects=False)
            if response.status_code == 200:
                data = response.json()
                if data["id"] == str(cid) and data["status"] in (
                    "ACTIVE", "PENDING", "PAUSED", "REJECTED", "EXPIRED", "REVOKED"
                ):
                    status = data["status"]
        except (httpx.HTTPError, ValueError, TypeError, KeyError):
            pass  # The local block and the unconfirmed result both survive a failed status request.
        self._receipt("bank.revoke.checked", [str(cid), status])
        return {"local_blocked": True, "provider_status": status, "revocation_confirmed": status == "REVOKED"}

    def notification(self, payload: dict[str, Any]) -> None:
        """Only for authenticated server-side delivery. Notifications never grant access."""
        try:
            if payload["type"] != "CONSENT_STATUS_UPDATE":
                raise ValueError
            cid = UUID(payload["consentId"])
            if payload["success"] is False:
                status = "DENIED"
            elif payload["success"] is True:
                status = payload["data"]["status"]
                if status not in ("ACTIVE", "PENDING", "REVOKED", "EXPIRED", "PAUSED", "REJECTED"):
                    raise ValueError
            else:
                raise ValueError
        except (ValueError, TypeError, KeyError, AttributeError):
            raise ValueError("invalid consent notification") from None
        with tenant_tx(self.tenant, self.engine) as c:
            if blocked(c, self.tenant, str(cid)):
                return
        self.restore(cid)
        if status not in ("ACTIVE", "PENDING"):
            self._block(cid, status)

    def _binding(self, consent: Consent) -> list[str]:
        if consent.tenant != self.tenant or not isinstance(consent.consent_id, UUID):
            raise ValueError("invalid tenant consent")
        return [str(consent.consent_id), consent.start.isoformat(), consent.end.isoformat()]

    def revoke(self, consent: Consent, *, key: UUID) -> None:
        binding = self._binding(consent)
        self._receipt("bank.consent.pending", binding, require=True)
        # Deny future local requests even when the remote revocation times out.
        self._block(consent.consent_id, "LOCAL_REVOKE")
        result = self._post("bank.revoke", f"consents/{consent.consent_id}/revoke", None, key)
        if result.get("status") != "REVOKED" or result.get("id", str(consent.consent_id)) != str(consent.consent_id):
            self._receipt("bank.revoke.unconfirmed", str(key))
            raise SubmissionUnconfirmed("revocation unconfirmed")
        self._receipt("bank.consent.revoked", binding)

    def _inspect(self, consent: Consent) -> tuple[str, dict[str, Any]]:
        binding = self._binding(consent)
        self._receipt("bank.consent.pending", binding, require=True)
        cid = str(consent.consent_id)
        if self.restore(consent.consent_id) != consent:
            raise ValueError("consent binding mismatch")
        with tenant_tx(self.tenant, self.engine) as c:
            setu_store.require_active(c, self.tenant)
        try:
            res = self.client.get(f"consents/{cid}", params={"expanded": "true"}, timeout=12, follow_redirects=False)
            data = res.json()
            if res.status_code != 200 or data["id"] != cid:
                raise ValueError
            if data["status"] in ("REVOKED", "PAUSED", "REJECTED", "EXPIRED"):
                self._block(consent.consent_id, data["status"])
                return data["status"], {}
            if data["status"] == "PENDING":
                return "PENDING", {}
            detail = data["detail"]
            account, = detail["accounts"]
            _account(detail, account["fipId"], account["linkRefNumber"])
            if (data["status"] != "ACTIVE"
                    or not _time(detail["consentStart"]) <= datetime.now(UTC) < _time(detail["consentExpiry"])
                    or detail["fiTypes"] != ["DEPOSIT"]
                    or _time(detail["dataRange"]["from"]) > consent.start
                    or _time(detail["dataRange"]["to"]) < consent.end):
                raise ValueError
        except (httpx.HTTPError, ValueError, AttributeError, KeyError, TypeError, IndexError):
            self._receipt("bank.session.denied", binding)
            raise ValueError("current consent unavailable") from None
        if self.restore(consent.consent_id) != consent or datetime.now(UTC) >= _time(detail["consentExpiry"]):
            raise ValueError("consent expired before submission")
        return "ACTIVE", detail

    def inspect(self, consent: Consent) -> dict[str, str]:
        """Only expose a consent-specific selector, never the bank account reference."""
        status, detail = self._inspect(consent)
        out = {"status": status}
        if status == "ACTIVE":
            account = detail["accounts"][0]
            out.update(account_selector=self._selector(consent, account), expires=detail["consentExpiry"])
        return out

    def _selector(self, consent: Consent, account: dict[str, str]) -> str:
        return sha256_hex([self.product, self._binding(consent), account["fipId"], account["linkRefNumber"]])

    def session(self, consent: Consent, *, key: UUID, fip_id: str, account_ref: str) -> UUID:
        return self._session(consent, key, (fip_id, account_ref), None)

    def selected_session(self, consent: Consent, *, key: UUID, selector: str) -> UUID:
        return self._session(consent, key, None, selector)

    def _session(self, consent: Consent, key: UUID, expected: tuple[str, str] | None, selector: str | None) -> UUID:
        binding = self._binding(consent)
        cid = binding[0]
        status, detail = self._inspect(consent)
        if status != "ACTIVE":
            raise ValueError("current consent unavailable")
        account = detail["accounts"][0]
        fip_id, account_ref = account["fipId"], account["linkRefNumber"]
        matches = (expected == (fip_id, account_ref) if expected is not None
                   else selector == self._selector(consent, account))
        if not matches:
            self._receipt("bank.session.denied", binding)
            raise ValueError("current consent unavailable")
        result = self._post("bank.session", "sessions", {"consentId": cid, "format": "json",
                            "dataRange": {"from": binding[1], "to": binding[2]}}, key)
        try:
            sid = UUID(result["id"])
            if (result["consentId"] != cid or result["status"] != "PENDING"
                    or _time(result["dataRange"]["from"]) != consent.start
                    or _time(result["dataRange"]["to"]) != consent.end):
                raise ValueError
        except (ValueError, AttributeError, TypeError, KeyError):
            self._receipt("bank.session.unconfirmed", str(key))
            raise SubmissionUnconfirmed("invalid session acknowledgement") from None
        with tenant_tx(self.tenant, self.engine) as c:
            store = SqlAuditStore(c)
            store.last(self.tenant)
            check_allowed(c, self.tenant, cid)
            now = datetime.now(UTC)
            saved = setu_store.read(c, self.tenant, self.product, str(self.client.base_url),
                                    "consent", consent.consent_id, now)
            expiry = min(_time(saved["expires"]), _time(detail["consentExpiry"]))
            if now >= expiry:
                raise ValueError("consent expired during session creation")
            setu_store.put(c, self.tenant, self.product, str(self.client.base_url), consent.consent_id, expiry,
                           {"start": binding[1], "end": binding[2], "fip": fip_id, "account": account_ref},
                           session=sid)
            AuditChain(store).append(self.tenant, self.actor, "bank.session.pending",
                                     {"product": self.product, "receipt": [cid, str(sid)]})
        return sid


def stored_grant(c: Connection, tenant: str, product: str, client: httpx.Client, session_id: UUID,
                 now: datetime) -> DepositGrant:
    setu_store.require_active(c, tenant)
    data = setu_store.read(c, tenant, product, str(client.base_url), "session", session_id, now)
    check_allowed(c, tenant, data["cid"])
    return DepositGrant(tenant, UUID(data["cid"]), session_id, data["fip"], data["account"],
                        _time(data["start"]), _time(data["end"]), _time(data["expires"]), True)


def ensure_allowed(engine: Engine, tenant: str, consent_id: str) -> None:
    with tenant_tx(tenant, engine) as c:
        setu_store.require_active(c, tenant)
        check_allowed(c, tenant, consent_id)


def blocked(c: Connection, tenant: str, consent_id: str) -> bool:
    return bool(c.scalar(text("SELECT 1 FROM audit.records WHERE tenant_id=:t AND action='bank.consent.blocked' "
                              "AND data_hash=:h LIMIT 1"), {"t": tenant, "h": sha256_hex(consent_id)}))


def check_allowed(c: Connection, tenant: str, consent_id: str) -> None:
    if blocked(c, tenant, consent_id):
        raise ValueError("consent blocked locally")
