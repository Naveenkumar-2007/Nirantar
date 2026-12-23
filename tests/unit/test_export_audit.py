import json

import pytest

from nirantar.recovery.export_audit import audit

HEADER = "debit_key,event_key,occurred_at,status,principal_minor,amount_minor,currency\n"
END = "2025-01-31T00:00:00Z"


def row(key: int, status: str, day: int, debit: int = 1, amount: int = 50000) -> str:
    return f"{debit:032x},{key:032x},2025-01-{day:02d}T00:00:00Z,{status},50000,{amount},INR\n"


def test_first_failure_and_window() -> None:
    data = [
        row(1, "failed", 1), row(2, "failed", 12), row(2, "failed", 12), row(3, "captured", 15),
        row(4, "failed", 17, 2), row(5, "failed", 18, 3), row(6, "captured", 12, 4),
        row(7, "failed", 1, 5), row(8, "captured", 16, 5),
    ]
    result = audit((HEADER + "".join(reversed(data))).encode(), END)
    assert result["failed_attempts"] == 5
    assert result["distinct_failed_debits"] == 4
    assert result["duplicate_rows"] == result["debits_without_failure"] == 1
    for name, counts in result["by_outcome"].items():
        assert counts["debits"] == (0 if name == "review" else 1)
        assert counts["principal_minor"] == counts["debits"] * 50000
    for field in ("verified_recovered_minor", "settled_minor", "bank_confirmed_minor", "incremental_minor"):
        assert result[field] is None
    assert f"{1:032x}" not in json.dumps(result)


@pytest.mark.parametrize("extra", [
    row(2, "captured", 1), row(2, "captured", 2), row(2, "captured", 3, amount=40000),
    row(2, "captured", 3, amount=60000), row(2, "captured", 3) + row(3, "captured", 4),
    row(2, "captured", 3) + row(3, "refunded", 4), row(2, "disputed", 3),
    row(2, "pending", 3), row(2, "cancelled", 3), row(2, "other", 3),
])
def test_uncertain_debt_excluded(extra: str) -> None:
    buckets = audit((HEADER + row(1, "failed", 2) + extra).encode(), END)["by_outcome"]
    assert buckets["review"]["debits"] == sum(v["debits"] for v in buckets.values()) == 1


@pytest.mark.parametrize("bad", [
    row(1, "captured", 2), row(1, "failed", 1, 2), row(2, "failed", 2).replace("50000", "1"),
    row(2, "failed", 2, amount=-1), row(2, "failed", 2).replace("INR", "USD"),
    row(2, "failed", 2).replace("Z", ""), row(2, "failed", 31).replace("00Z", "01Z"),
    row(2, "private@example.org", 2), row(2, "failed", 2).replace("INR", "INR,private@example.org"),
    "private@example.org", '"unterminated',
])
def test_reject_whole_file_without_disclosure(bad: str) -> None:
    with pytest.raises(ValueError, match=r"^Invalid or conflicting export at line [0-9]+$"):
        audit((HEADER + row(1, "failed", 1) + bad).encode(), END)
