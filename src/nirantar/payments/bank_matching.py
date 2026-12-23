"""Match supplied bank credits to provider settlement references without fuzzy attribution."""
from __future__ import annotations

import csv
import io
import re
from collections import Counter, defaultdict
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Connection, text

from nirantar.core.canonical import sha256_hex
from nirantar.db.stores import SqlAuditStore


class BankCredit(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    entry_id: str = Field(min_length=1, max_length=200)
    utr: str = Field(min_length=1, max_length=200)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    amount_minor: int = Field(strict=True, gt=0)


def parse_statement(statement: str) -> list[BankCredit]:
    """Read normalized UTF-8 credit exports. Reject partial rows, floats and extra columns."""
    rows = csv.reader(io.StringIO(statement.removeprefix("\ufeff"), newline=""), strict=True)
    credits: list[BankCredit] = []
    try:
        if next(rows, None) != ["entry_id", "utr", "currency", "amount_minor"]:
            raise ValueError("invalid statement columns")
        for row in rows:
            if len(credits) >= 5000 or len(row) != 4 or not re.fullmatch("[1-9][0-9]{0,17}", row[3]):
                raise ValueError("invalid statement row")
            credits.append(BankCredit(entry_id=row[0], utr=row[1], currency=row[2], amount_minor=int(row[3])))
    except csv.Error as exc:
        raise ValueError("malformed statement") from exc
    if not credits:
        raise ValueError("empty statement")
    return credits


def match_credits(report: dict[str, Any], credits: list[BankCredit], *,
                  approved_splits: list[list[str]] | None = None) -> dict[str, Any]:
    if len({credit.entry_id for credit in credits}) != len(credits):
        raise ValueError("bank entry IDs must be unique")
    expected: dict[tuple[str, str], int] = defaultdict(int)
    settlements: dict[tuple[str, str], set[str]] = defaultdict(set)
    references: dict[str, set[tuple[str, str]]] = defaultdict(set)
    missing = []
    pending = []
    seen = set()
    for item in report["items"]:
        if item["settled"] is not True:
            pending.append(item["entity_id"])
            continue
        identity = (item["entity_id"], item["type"], item["settlement_id"])
        if identity in seen:
            raise ValueError("duplicate provider settlement entry")
        seen.add(identity)
        if not item.get("settlement_id") or not (item["settlement_utr"] or "").strip():
            missing.append(item["entity_id"])
            continue
        reference = (item["settlement_utr"].strip(), item["currency"])
        expected[reference] += item["credit"] - item["debit"]
        settlements[reference].add(item["settlement_id"])
        references[item["settlement_id"]].add(reference)
    bank: dict[tuple[str, str], list[BankCredit]] = defaultdict(list)
    for credit in credits:
        bank[(credit.utr, credit.currency)].append(credit)
    splits = set()
    for group in approved_splits or []:
        ids = frozenset(group)
        if len(ids) < 2 or len(ids) != len(group) or ids in splits:
            raise ValueError("invalid split group")
        splits.add(ids)
    rows = []
    for utr, currency in sorted(set(expected) | set(bank)):
        key = (utr, currency)
        entries = bank.get(key, [])
        amount = expected.get(key)
        status = "unmatched_bank_credit"
        if amount is not None:
            status = "missing_bank_credit"
            ids = frozenset(entry.entry_id for entry in entries)
            if len(settlements[key]) > 1 or any(len(references[s]) > 1 for s in settlements[key]):
                status = "ambiguous_provider_reference"
            elif len(entries) > 1 and ids in splits:
                splits.remove(ids)
                status = "matched_split" if sum(e.amount_minor for e in entries) == amount else "amount_mismatch"
            elif len(entries) > 1:
                status = "ambiguous_bank_reference"
            elif entries:
                status = "matched" if entries[0].amount_minor == amount else "amount_mismatch"
        rows.append({"utr": utr, "currency": currency, "expected_minor": amount,
                     "bank_minor": sum(entry.amount_minor for entry in entries),
                     "amount_minor_by_entry": {entry.entry_id: entry.amount_minor for entry in entries},
                     "bank_entry_ids": [entry.entry_id for entry in entries], "status": status})
    if splits:
        raise ValueError("split must cover one complete settlement reference")
    return {"source": "operator_supplied_bank_credits", "items": rows, "bank_statement_verified": False,
            "missing_provider_references": missing, "pending_provider_entries": pending,
            "all_matched": bool(rows) and not missing and not pending and
            all(row["status"] in {"matched", "matched_split"} for row in rows)}


def _claims(provider: str, report: dict[str, Any], result: dict[str, Any]) -> dict[tuple[str, ...], dict[str, Any]]:
    """Index exact matches by bank entry, transfer reference and provider settlement."""
    groups: dict[tuple[str, str], list[tuple[Any, ...]]] = defaultdict(list)
    for item in report["items"]:
        if item.get("settled") is True and item.get("settlement_id") and item.get("settlement_utr"):
            ref = (item["settlement_utr"].strip(), item["currency"])
            groups[ref].append((item["settlement_id"], item["type"], item["entity_id"], item["credit"], item["debit"]))
    claims: dict[tuple[str, ...], dict[str, Any]] = {}
    for row in result["items"]:
        if row["status"] not in ("matched", "matched_split"):
            continue
        ref = (row["utr"], row["currency"])
        lines = groups[ref]
        if not lines:
            raise ValueError("matched credit has no settlement details")
        # Missing legacy allocations cannot prove that a split is unchanged.
        identity = sha256_hex([provider, ref, sorted(lines), row.get("amount_minor_by_entry")])
        claim = {"row": row, "identity": identity}
        claims[("transfer", *ref)] = claim
        for entry in row["bank_entry_ids"]:
            claims[("entry", entry)] = claim
        for line in lines:
            claims[("settlement", provider, line[0])] = claim
    return claims


def guard_bank_evidence(c: Connection, tenant: str, snapshot: str, report: dict[str, Any],
                        result: dict[str, Any]) -> None:
    """Call inside the comparison write transaction, after all provider I/O.

    Serialise against both import paths. Re-reading the same settlement in a revised
    snapshot is allowed only when its financial lines and bank allocations agree.
    """
    SqlAuditStore(c).last(tenant)
    provider: str = c.execute(text("SELECT provider FROM billing.settlement_snapshots "
                                   "WHERE tenant_id=:t AND snapshot_id=:s"), {"t": tenant, "s": snapshot}).scalar_one()
    current = _claims(provider, report, result)
    if not current:
        return
    # Use the original snapshots so comparisons written before this check also participate.
    history = c.execute(text("""
        SELECT b.comparison_id,b.snapshot_id,b.result,s.provider,s.report FROM billing.bank_comparisons b
        JOIN billing.settlement_snapshots s ON s.tenant_id=b.tenant_id AND s.snapshot_id=b.snapshot_id
        WHERE b.tenant_id=:t AND (EXISTS (
            SELECT 1 FROM jsonb_array_elements(b.result->'items') r
            WHERE r->>'status' IN ('matched','matched_split') AND
                (r->>'utr'=ANY(CAST(:refs AS text[])) OR r->'bank_entry_ids' ?| CAST(:ids AS text[]))
        ) OR (s.provider=:provider AND EXISTS (
            SELECT 1 FROM jsonb_array_elements(s.report->'items') p
            WHERE p->>'settlement_id'=ANY(CAST(:settlements AS text[]))
        )))
        ORDER BY b.created_at,b.comparison_id
    """).execution_options(yield_per=8), {
        "t": tenant, "provider": provider, "refs": [k[1] for k in current if k[0] == "transfer"],
        "ids": [k[1] for k in current if k[0] == "entry"],
        "settlements": [k[2] for k in current if k[0] == "settlement"],
    })
    for prior in history:
        for key, old in _claims(prior.provider, prior.report, prior.result).items():
            candidate = current.get(key)
            if candidate and candidate["identity"] != old["identity"]:
                row = candidate["row"]
                row["status"] = "bank_evidence_conflict"
                row.setdefault("prior_comparison_id", prior.comparison_id)
                row.setdefault("prior_snapshot_id", prior.snapshot_id)
                result.update(all_matched=False, requires_review=True)


def review_queue(c: Connection, tenant: str, limit: int, offset: int) -> dict[str, Any]:
    """Match the watchdog's latest-per-snapshot rule. Preserve comparison history separately."""
    rows = c.execute(text("""
        WITH latest AS (
            SELECT DISTINCT ON (snapshot_id) snapshot_id,comparison_id,created_at,result
            FROM billing.bank_comparisons WHERE tenant_id=:t
            ORDER BY snapshot_id,created_at DESC,comparison_id DESC
        )
        SELECT l.*,s.provider,s.year,s.month FROM latest l
        JOIN billing.settlement_snapshots s ON s.tenant_id=:t AND s.snapshot_id=l.snapshot_id
        WHERE l.result->>'requires_review'='true'
        ORDER BY l.created_at DESC,l.comparison_id DESC LIMIT :n OFFSET :offset
    """), {"t": tenant, "n": limit + 1, "offset": offset}).mappings().all()
    items = []
    for row in rows[:limit]:
        item = dict(row)
        result = item.pop("result")
        counts = Counter(r["status"] for r in result["items"] if r["status"] not in ("matched", "matched_split"))
        for name in ("local_exceptions", "missing_provider_references", "pending_provider_entries"):
            if result.get(name):
                counts[name] = len(result[name])
        items.append({**item, "reasons": dict(counts)})
    return {"items": items, "next_offset": offset + limit if len(rows) > limit else None}
