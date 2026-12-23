"""Read-only reconciliation of provider settlement entries against local payments."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import Engine, text

from nirantar.core.canonical import sha256_hex
from nirantar.core.ids import new_id
from nirantar.db.session import tenant_tx


def report(engine: Engine, tenant_id: str, provider: Any, year: int, month: int) -> dict[str, Any]:
    fetch = getattr(provider, "settlement_report", None)
    if fetch is None:
        raise ValueError("connected provider does not support settlement reports")
    entries = list(fetch(year, month))
    # Retain only financial references and amounts, excluding provider notes and customer data.
    fields = ("entity_id", "type", "amount", "currency", "credit", "debit", "fee", "tax",
              "settled", "settled_at", "settlement_id", "settlement_utr", "payment_id")
    rows = [{key: row.get(key) for key in fields} for row in entries]
    totals: dict[str, dict[str, int]] = {}
    seen = set()
    with tenant_tx(tenant_id, engine) as conn:
        for row in rows:
            identity = (row["type"], row["entity_id"], row["settlement_id"])
            if not row["entity_id"] or not row["type"] or identity in seen or type(row["settled"]) is not bool:
                raise ValueError("invalid or duplicate settlement record")
            seen.add(identity)
            for key in ("amount", "credit", "debit", "fee", "tax"):
                if type(row[key]) is not int or row[key] < 0:
                    raise ValueError(f"invalid provider settlement {key}")
            if not isinstance(row["currency"], str) or len(row["currency"]) != 3:
                raise ValueError("invalid settlement currency")
            reference = row["entity_id"] if row["type"] == "payment" else row["payment_id"]
            local = conn.execute(text(
                "SELECT payment_id, debit_id, amount_minor, currency, status FROM billing.payments "
                "WHERE tenant_id=:t AND provider=:p AND provider_payment_id=:id"),
                {"t": tenant_id, "p": provider.name, "id": reference}).mappings().one_or_none()
            row["local_payment_id"] = local["payment_id"] if local else None
            row["debit_id"] = local["debit_id"] if local else None
            row["match"] = "unmatched"
            if local:
                row["match"] = "reference_matched"
                if row["type"] == "payment":
                    row["match"] = ("matched" if local["amount_minor"] == row["amount"]
                                    and local["currency"] == row["currency"] else "amount_or_currency_mismatch")
                    if local["status"] not in ("captured", "partially_refunded", "refunded"):
                        row["match"] = "local_capture_missing"
                elif row["type"] == "refund":
                    observed = conn.execute(text(
                        "SELECT amount_minor,currency FROM billing.refund_observations WHERE tenant_id=:t "
                        "AND provider=:p AND refund_id=:r AND provider_payment_id=:pp AND status='processed'"),
                        {"t": tenant_id, "p": provider.name, "r": row["entity_id"], "pp": reference}).first()
                    if observed:
                        row["match"] = ("refund_matched" if tuple(observed) == (row["amount"], row["currency"])
                                        else "refund_mismatch")
            if row["settled"] is True:
                bucket = totals.setdefault(row["currency"], {"credit_minor": 0, "debit_minor": 0,
                                                             "net_minor": 0, "fee_minor": 0, "tax_minor": 0})
                for key in ("credit", "debit", "fee", "tax"):
                    bucket[f"{key}_minor"] += row[key]
                bucket["net_minor"] += row["credit"] - row["debit"]
    return {"provider": provider.name, "year": year, "month": month, "source": "provider_api",
            "totals_by_currency": totals, "items": rows, "bank_statement_verified": False}

    
def snapshot(engine: Engine, tenant_id: str, provider: Any, year: int, month: int) -> dict[str, Any]:
    result = report(engine, tenant_id, provider, year, month)
    result["items"].sort(key=lambda item: (str(item["entity_id"]), str(item["settlement_id"])))
    digest = sha256_hex(result)
    with tenant_tx(tenant_id, engine) as conn:
        conn.execute(text(
            "INSERT INTO billing.settlement_snapshots "
            "(tenant_id,snapshot_id,provider,year,month,content_hash,report) "
            "VALUES (:t,:id,:p,:y,:m,:h,CAST(:r AS jsonb)) ON CONFLICT DO NOTHING"),
            {"t": tenant_id, "id": new_id("recon"), "p": provider.name, "y": year, "m": month,
             "h": digest, "r": json.dumps(result)})
        saved = conn.execute(text(
            "SELECT snapshot_id,created_at FROM billing.settlement_snapshots WHERE tenant_id=:t "
            "AND provider=:p AND year=:y AND month=:m AND content_hash=:h"),
            {"t": tenant_id, "p": provider.name, "y": year, "m": month, "h": digest}).one()
    return {**result, "snapshot_id": saved.snapshot_id, "observed_at": saved.created_at.isoformat()}
