"""Offline conversion of single-account INR credit/debit CSVs for match-bank."""
from __future__ import annotations

import argparse
import csv
import io
import re
from pathlib import Path

from nirantar.payments.bank_matching import parse_statement


def _paise(value: str) -> int:
    value = value.strip()
    if not value:
        return 0
    if not re.fullmatch(r"[0-9]{1,16}(?:\.[0-9]{1,2})?", value):
        raise ValueError("expected unsigned INR without grouping separators")
    whole, _, fraction = value.partition(".")
    return int(whole) * 100 + int(fraction.ljust(2, "0"))


def normalize_statement(raw: str, columns: tuple[str, str, str, str]) -> str:
    rows = csv.reader(io.StringIO(raw.removeprefix("\ufeff"), newline=""), strict=True)
    header = next(rows, [])
    if (len(set(header)) != len(header) or len(set(columns)) != 4
            or any(not name.strip() or name not in header for name in columns)):
        raise ValueError("missing or ambiguous column mapping")
    indices = [header.index(name) for name in columns]
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["entry_id", "utr", "currency", "amount_minor"])
    seen: set[str] = set()
    for line, row in enumerate(rows, 2):
        if len(row) != len(header):
            raise ValueError(f"invalid width at record {line}")
        entry, utr, credit, debit = (row[i].strip() for i in indices)
        amount, withdrawal = _paise(credit), _paise(debit)
        if bool(amount) == bool(withdrawal):
            raise ValueError(f"expected exactly one positive amount at record {line}")
        if withdrawal:
            continue
        if entry in seen or any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,199}", v)
                                for v in (entry, utr)):
            raise ValueError(f"duplicate credit ID or invalid credit reference at record {line}")
        seen.add(entry)
        writer.writerow([entry, utr, "INR", amount])
    normalized = output.getvalue()
    parse_statement(normalized)
    return normalized


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--inr-only", action="store_true", required=True,
                        help="Confirm the source is exclusively denominated in INR")
    parser.add_argument("--columns", nargs=4, required=True, metavar=("ID", "UTR", "CREDIT", "DEBIT"))
    args = parser.parse_args()
    try:
        data = normalize_statement(args.source.read_text(encoding="utf-8"), tuple(args.columns))
        with args.output.open("x", encoding="utf-8", newline="") as target:
            target.write(data)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(f"conversion failed ({type(exc).__name__}), check paths, headers, amounts and references")
    print(f"Prepared {len(data.splitlines()) - 1} credits for comparison only. Debit rows excluded.")


if __name__ == "__main__":
    main()
