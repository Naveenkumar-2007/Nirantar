"""Read one authorised FIU session using a tenant-bound, authenticated Setu client.

The FIU supplies current consent and an independently verified bank reference mapping.
Never infer a UTR from narration or retain account profiles.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import Engine, text

from nirantar.audit.chain import AuditChain
from nirantar.core.canonical import sha256_hex
from nirantar.db.session import tenant_tx
from nirantar.db.stores import SqlAuditStore
from nirantar.payments.bank_matching import BankCredit, guard_bank_evidence, match_credits


@dataclass(frozen=True, repr=False)
class DepositGrant:
    tenant: str
    consent_id: UUID
    session_id: UUID
    fip_id: str
    account_ref: str
    start: datetime
    end: datetime
    expires: datetime
    active: bool


def _time(value: str) -> datetime:
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("timezone required")
    return stamp


def _account(detail: dict[str, Any], fip: str, reference: str) -> None:
    accounts = detail["accounts"]
    if (not isinstance(accounts, list) or len(accounts) != 1
            or not all(isinstance(v, str) and v and v.strip() == v for v in (fip, reference))
            or accounts[0]["fiType"] != "DEPOSIT" or accounts[0]["fipId"] != fip
            or accounts[0]["linkRefNumber"] != reference):
        raise ValueError("account outside approved scope")


def _active(client: httpx.Client, grant: DepositGrant, now: datetime, deny: Callable[[UUID, str], None]) -> None:
    try:
        response = client.get(f"consents/{grant.consent_id}", params={"expanded": "true"},
                              timeout=12, follow_redirects=False)
        if response.status_code != 200:
            raise ValueError
        body = response.json()
        if (body["id"] == str(grant.consent_id)
                and body["status"] in ("REVOKED", "PAUSED", "EXPIRED", "REJECTED")):
            deny(grant.consent_id, body["status"])
            raise ValueError
        detail = body["detail"]
        _account(detail, grant.fip_id, grant.account_ref)
        if (body["id"] != str(grant.consent_id) or body["status"] != "ACTIVE"
                or not _time(detail["consentStart"]) <= now < _time(detail["consentExpiry"])
                or now >= grant.expires or detail["fiTypes"] != ["DEPOSIT"]
                or _time(detail["consentExpiry"]) < grant.expires
                or _time(detail["dataRange"]["from"]) > grant.start
                or _time(detail["dataRange"]["to"]) < grant.end):
            raise ValueError
    except (httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError):
        raise ValueError("active deposit consent could not be confirmed") from None


def reconcile_session(engine: Engine, client: httpx.Client, grant: DepositGrant, *, tenant: str, actor: str,
                      product: str, snapshot_id: str, utr_by_transaction: dict[str, str], max_age: timedelta,
                      approved_splits: list[list[str]] | None = None,
                      statement_hash: str | None = None,
                      clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> dict[str, Any]:
    """Server-side operation. Only pass a trusted tenant client, current grant and authorised actor."""
    from nirantar.payments.setu_consent import SetuControl, check_allowed, ensure_allowed, stored_grant

    if tenant != grant.tenant or not actor.strip():
        raise ValueError("invalid tenant or actor")
    control = SetuControl(engine, tenant, product, actor, client)
    audit = {"snapshot_id": snapshot_id, "grant_hash": sha256_hex([str(grant.consent_id), str(grant.session_id)]),
             "scope_hash": sha256_hex([product, str(client.base_url), grant.fip_id, grant.account_ref,
                                       grant.start, grant.end, grant.expires])}
    with tenant_tx(tenant, engine) as c:
        saved = c.scalar(text("SELECT report FROM billing.settlement_snapshots WHERE tenant_id=:t "
                              "AND snapshot_id=:s"), {"t": tenant, "s": snapshot_id})
    if not saved:
        raise ValueError("unknown settlement snapshot")
    try:
        now = clock()
        _scope(client, grant, tenant, now)
        if max_age <= timedelta(0) or now - grant.end > max_age:
            raise ValueError("statement exceeds freshness budget")
        ensure_allowed(engine, tenant, str(grant.consent_id))
        if control.grant(grant.session_id) != grant:
            raise ValueError("unbound session")
        _active(client, grant, now, control._block)
        ensure_allowed(engine, tenant, str(grant.consent_id))
        credits = _fetch_credits(client, grant, tenant=tenant, now=clock(), utr_by_transaction=utr_by_transaction,
                                 statement_hash=statement_hash)
        _active(client, grant, clock(), control._block)
        ensure_allowed(engine, tenant, str(grant.consent_id))
        if clock() - grant.end > max_age or clock() >= grant.expires:
            raise ValueError("expired evidence")
        result = match_credits(saved, credits, approved_splits=approved_splits)
        result["source"] = "setu_session_with_operator_utr_mapping"
        result["local_exceptions"] = [i["entity_id"] for i in saved["items"]
                                      if i.get("match") not in ("matched", "refund_matched")]
        result["requires_review"] = not result["all_matched"] or bool(result["local_exceptions"])
        result["evidence_sha256"] = sha256_hex(credits)
        if statement_hash is not None:
            result["statement_hash"] = statement_hash
        result["approved_splits"] = approved_splits
    except (TypeError, ValueError):
        with tenant_tx(tenant, engine) as c:
            AuditChain(SqlAuditStore(c)).append(tenant, actor, "bank.session_denied", audit)
        raise ValueError("bank evidence unavailable or outside approved scope") from None
    from nirantar.core.ids import new_id

    digest = sha256_hex([audit, result])
    with tenant_tx(tenant, engine) as c:
        # Serialize with local revocation. Do not hold the audit lock over any provider I/O.
        guard_bank_evidence(c, tenant, snapshot_id, saved, result)
        check_allowed(c, tenant, str(grant.consent_id))
        commit_at = clock()
        if commit_at >= grant.expires or commit_at - grant.end > max_age:
            raise ValueError("expired evidence")
        if stored_grant(c, tenant, product, client, grant.session_id, commit_at) != grant:
            raise ValueError("session binding changed")
        params = {"t": tenant, "s": snapshot_id, "id": new_id("cmp"), "actor": actor, "h": digest,
                  "ref": "setu-" + audit["grant_hash"], "result": json.dumps(result)}
        added = c.scalar(text("INSERT INTO billing.bank_comparisons (tenant_id,comparison_id,snapshot_id,actor,"
                              "evidence_ref,request_hash,result) VALUES "
                              "(:t,:id,:s,:actor,:ref,:h,CAST(:result AS jsonb)) "
                              "ON CONFLICT (tenant_id,snapshot_id,request_hash) DO NOTHING RETURNING comparison_id"),
                         params)
        if added:
            comparison = added
        else:
            comparison, result = c.execute(text("SELECT comparison_id,result FROM billing.bank_comparisons "
                                                "WHERE tenant_id=:t AND snapshot_id=:s AND request_hash=:h"),
                                           params).one()
        AuditChain(SqlAuditStore(c)).append(tenant, actor, "bank.session_read",
                                           {**audit, "comparison_id": comparison, "result_hash": sha256_hex(result)})
    return {**result, "comparison_id": comparison}


def _scope(client: httpx.Client, grant: DepositGrant, tenant: str, now: datetime) -> None:
    if (not tenant or tenant != grant.tenant or grant.active is not True or not grant.fip_id
            or not grant.account_ref or any(t.tzinfo is None for t in (grant.start, grant.end, grant.expires, now))
            or not grant.start < grant.end <= now < grant.expires or not isinstance(grant.session_id, UUID)
            or not isinstance(grant.consent_id, UUID) or client.base_url.scheme != "https"
            or not client.base_url.host.endswith(".setu.co")):
        raise ValueError("invalid FIU scope")


def _fetch_credits(client: httpx.Client, grant: DepositGrant, *, tenant: str, now: datetime,
                   utr_by_transaction: dict[str, str], statement_hash: str | None = None) -> list[BankCredit]:
    statement = _statement(client, grant, tenant=tenant, now=now)
    if statement_hash is not None and statement.get("statement_hash") != statement_hash:
        raise ValueError("reviewed FIU statement changed")
    rows = statement.get("credits", [])
    if not rows or set(utr_by_transaction) != {row["entry_id"] for row in rows}:
        raise ValueError("incomplete, invalid or out-of-scope FIU evidence")
    return [BankCredit(entry_id=row["entry_id"], utr=utr_by_transaction[row["entry_id"]],
                       currency="INR", amount_minor=row["amount_minor"]) for row in rows]


def _statement(client: httpx.Client, grant: DepositGrant, *, tenant: str, now: datetime) -> dict[str, Any]:
    """Internal transport step between the two authenticated consent checks."""
    _scope(client, grant, tenant, now)
    try:
        response = client.get(f"sessions/{grant.session_id}", timeout=12, follow_redirects=False)
    except httpx.HTTPError:
        raise ValueError("FIU unavailable") from None
    if response.status_code != 200:
        raise ValueError(f"FIU returned HTTP {response.status_code}")
    try:
        return _parse(response.json(), grant)
    except (ValueError, TypeError, KeyError, AttributeError, IndexError):
        raise ValueError("incomplete, invalid or out-of-scope FIU evidence") from None


def _parse(body: dict[str, Any], grant: DepositGrant) -> dict[str, Any]:
    if (body["id"] == str(grant.session_id) and body["consentId"] == str(grant.consent_id)
            and body["status"] == "PENDING"):
        return {"status": "PENDING"}
    if (body["status"] != "COMPLETED" or body["format"] != "json"
            or body["id"] != str(grant.session_id) or body["consentId"] != str(grant.consent_id)
            or _time(body["dataRange"]["from"]) != grant.start or _time(body["dataRange"]["to"]) != grant.end):
        raise ValueError
    fip, = body["fips"]
    detail, = fip["accounts"]
    account = detail["data"]["account"]
    if (fip["fipID"] != grant.fip_id or detail["status"] != "DELIVERED"
            or detail["linkRefNumber"] != grant.account_ref or account["linkedAccRef"] != grant.account_ref
            or account["type"] != "deposit" or account["summary"]["currency"] != "INR"):
        raise ValueError
    rows = account["transactions"]["transaction"]
    if not isinstance(rows, list) or len(rows) > 5000:
        raise ValueError
    seen: set[str] = set()
    credits: list[dict[str, Any]] = []
    for row in rows:
        entry = row["txnId"]
        if (not isinstance(entry, str) or not re.fullmatch(r"\S{1,200}", entry) or entry in seen
                or not grant.start <= _time(row["transactionTimestamp"]) <= grant.end
                or row["type"] not in ("DEBIT", "CREDIT")):
            raise ValueError
        seen.add(entry)
        if row["type"] == "DEBIT":
            continue
        amount = row["amount"]
        if not isinstance(amount, str) or not re.fullmatch(r"[0-9]{1,16}(?:\.[0-9]{1,2})?", amount):
            raise ValueError
        whole, _, fraction = amount.partition(".")
        minor = int(whole) * 100 + int(fraction.ljust(2, "0"))
        if minor <= 0:
            raise ValueError
        credits.append({"entry_id": entry, "currency": "INR", "amount_minor": minor,
                        "at": _time(row["transactionTimestamp"]).isoformat()})
    credits.sort(key=lambda credit: credit["entry_id"])
    digest = sha256_hex([grant.tenant, str(grant.session_id), sorted(rows, key=lambda row: row["txnId"])])
    return {"status": "COMPLETED", "credits": credits, "statement_hash": digest}
