"""Offline diagnostic for a single merchant's pseudonymised INR debit history."""

import argparse
import csv
import hashlib
import io
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from nirantar.recovery.history import WINDOW

HEADER = "debit_key,event_key,occurred_at,status,principal_minor,amount_minor,currency".split(",")
LIMIT = 16 * 1024 * 1024
BUCKETS = ("no_capture_after_window", "awaiting_window", "reported_within_window", "reported_late", "review")
STATUSES = {"failed", "captured", "refunded", "disputed", "pending", "cancelled", "other"}


@dataclass(frozen=True)
class Event:
    debit: str
    at: datetime
    status: str
    principal: int
    amount: int


def _utc(value: str) -> datetime:
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z", value):
        raise ValueError
    return datetime.fromisoformat(value)


def _bucket(events: list[Event], first: datetime, cutoff: datetime) -> str:
    if any(e.status not in {"failed", "captured"} or e.amount != e.principal for e in events):
        return "review"
    captures = [e.at for e in events if e.status == "captured"]
    if not captures:
        return "no_capture_after_window" if cutoff - first >= WINDOW else "awaiting_window"
    if len(captures) != 1 or captures[0] <= max(e.at for e in events if e.status == "failed"):
        return "review"
    return "reported_within_window" if captures[0] - first <= WINDOW else "reported_late"


def audit(raw: bytes, as_of: str) -> dict[str, Any]:
    """Reject the entire file on malformed input. Never include source values in diagnostics."""
    try:
        cutoff = _utc(as_of)
        if cutoff > datetime.now(UTC) or len(raw) > LIMIT:
            raise ValueError
    except ValueError:
        raise ValueError("Expected a past UTC cutoff and at most 16 MiB of input") from None
    rows = csv.reader(io.StringIO(raw.decode("utf-8-sig", errors="replace"), newline=""), strict=True)
    seen: dict[str, Event] = {}
    groups: dict[str, list[Event]] = defaultdict(list)
    duplicates = 0
    try:
        if next(rows, None) != HEADER:
            raise ValueError
        for row in rows:
            debit, key, stamp, status, principal, amount, currency = row
            if not all(re.fullmatch("[a-f0-9]{32}", v) for v in (debit, key)):
                raise ValueError
            if not all(re.fullmatch("[1-9][0-9]{0,14}", v) for v in (principal, amount)):
                raise ValueError
            event = Event(debit, _utc(stamp), status, int(principal), int(amount))
            if currency != "INR" or status not in STATUSES or event.at > cutoff:
                raise ValueError
            if key in seen:
                if seen[key] != event:
                    raise ValueError
                duplicates += 1
                continue
            if groups[debit] and groups[debit][0].principal != event.principal:
                raise ValueError
            seen[key] = event
            groups[debit].append(event)
        if not seen:
            raise ValueError
    except (ValueError, csv.Error):
        raise ValueError(f"Invalid or conflicting export at line {rows.line_num}") from None

    totals = {name: {"debits": 0, "principal_minor": 0} for name in BUCKETS}
    attempts = failed = 0
    for events in groups.values():
        failures = [e.at for e in events if e.status == "failed"]
        if not failures:
            continue
        attempts += len(failures)
        failed += 1
        bucket = totals[_bucket(events, min(failures), cutoff)]
        bucket["debits"] += 1
        bucket["principal_minor"] += events[0].principal
    return {
        "basis": "unverified_merchant_export_v1", "as_of": cutoff.isoformat(),
        "sha256": hashlib.sha256(raw).hexdigest(), "currency": "INR", "unit": "paise",
        "outcome_days": WINDOW.days, "unique_events": len(seen), "duplicate_rows": duplicates,
        "failed_attempts": attempts, "distinct_failed_debits": failed, "by_outcome": totals,
        "debits_without_failure": len(groups) - failed,
        "verified_recovered_minor": None, "settled_minor": None, "bank_confirmed_minor": None,
        "incremental_minor": None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--as-of", required=True, help="Complete history cutoff in UTC, YYYY-MM-DDTHH:MM:SSZ")
    args = parser.parse_args()
    try:
        with args.file.open("rb") as stream:
            report = audit(stream.read(LIMIT + 1), args.as_of)
    except OSError:
        parser.error("Unable to read export")
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
