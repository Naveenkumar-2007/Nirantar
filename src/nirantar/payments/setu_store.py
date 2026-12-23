"""Tenant-bound FIU records. No VUA, credentials, redirect URL, profile or statement is stored here."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, text

from nirantar.audit.chain import AuditChain
from nirantar.core.canonical import sha256_hex
from nirantar.core.crypto import CryptoError, decrypt, encrypt
from nirantar.db.stores import SqlAuditStore


def identifier(tenant: str, kind: str, ref: UUID) -> str:
    return sha256_hex([tenant, "setu", kind, str(ref)])


def require_active(c: Connection, tenant: str) -> None:
    if c.scalar(text("SELECT status FROM core.tenants WHERE tenant_id=:t"), {"t": tenant}) != "active":
        raise ValueError("inactive FIU tenant")


def put(c: Connection, tenant: str, product: str, origin: str, cid: UUID, expires: datetime,
        data: dict[str, str], *, session: UUID | None = None) -> None:
    require_active(c, tenant)
    kind = "session" if session else "consent"
    key = identifier(tenant, kind, session or cid)
    consent = identifier(tenant, "consent", cid)
    payload = json.dumps(dict(data, product=product, origin=origin, cid=str(cid), expires=expires.isoformat()))
    added = c.scalar(text("""
        INSERT INTO billing.setu_bindings (tenant_id,binding_hash,consent_hash,kind,ciphertext,expires_at)
        VALUES (:t,:key,:consent,:kind,:blob,:expiry)
        ON CONFLICT DO NOTHING RETURNING binding_hash
    """), dict(t=tenant, key=key, consent=consent, kind=kind, blob=encrypt(payload, key), expiry=expires))
    if not added:
        raise ValueError("FIU identifier already bound")


def read(c: Connection, tenant: str, product: str, origin: str, kind: str, ref: UUID,
         now: datetime) -> dict[str, Any]:
    key = identifier(tenant, kind, ref)
    row = c.execute(text("""
        SELECT ciphertext,consent_hash,expires_at FROM billing.setu_bindings
        WHERE tenant_id=:t AND binding_hash=:key AND kind=:kind AND expires_at>:now
    """), dict(t=tenant, key=key, kind=kind, now=now)).one_or_none()
    try:
        if row is None:
            raise ValueError
        value: dict[str, Any] = json.loads(decrypt(bytes(row.ciphertext), key))
        if (value["product"] != product or value["origin"] != origin
                or identifier(tenant, "consent", UUID(value["cid"])) != row.consent_hash
                or datetime.fromisoformat(value["expires"]) != row.expires_at):
            raise ValueError
        return value
    except (CryptoError, AttributeError, IndexError, KeyError, TypeError, ValueError):
        raise ValueError("FIU binding unavailable or expired") from None


def purge_expired(c: Connection, tenant: str, now: datetime) -> int:
    if not c.scalar(text("SELECT 1 FROM billing.setu_bindings WHERE tenant_id=:t AND expires_at<=:now LIMIT 1"),
                    {"t": tenant, "now": now}):
        return 0
    store = SqlAuditStore(c)
    store.last(tenant)
    count = c.execute(text("DELETE FROM billing.setu_bindings WHERE tenant_id=:t AND expires_at<=:now"),
                      {"t": tenant, "now": now}).rowcount
    if count:
        AuditChain(store).append(tenant, "system:sweep", "bank.bindings.expired", {"count": count})
    return count
