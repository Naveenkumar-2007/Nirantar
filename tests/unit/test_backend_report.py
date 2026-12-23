from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from scripts.ops.accept_backend import BATCH_FIELDS, summarize


def _result(path: Path, fields: list[str]) -> None:
    suite = ET.Element("testsuite")
    case = ET.SubElement(suite, "testcase", file=r"tests\e2e\test_recovery_batch.py",
                         name="test_batch_recovers_verified_money_against_a_holdout")
    for field in fields:
        ET.SubElement(case, "property", name=field, value="0")
    for tag in ("skipped", "failure", "error"):
        case = ET.SubElement(suite, "testcase", file="tests/unit/test_example.py", name="test_[private]")
        ET.SubElement(case, tag, message="private").text = "private"
    ET.ElementTree(suite).write(path)


def test_report_keeps_counts_and_drops_private_details(tmp_path: Path) -> None:
    xml = tmp_path / "results.xml"
    _result(xml, sorted(BATCH_FIELDS))
    report = summarize(xml)
    assert "private" not in str(report)
    assert report["unexpected_skips"] == 1
    assert all(report[key] == 1 for key in ("passed", "skipped", "failed", "errors"))
    assert report["batch"] == dict(currency="INR", bank_confirmed_minor=None, **dict.fromkeys(BATCH_FIELDS, 0))


@pytest.mark.parametrize("extra", [[], ["dispatches", "dispatches"], ["unknown"]])
def test_report_rejects_missing_repeated_or_unexpected_fields(tmp_path: Path, extra: list[str]) -> None:
    xml = tmp_path / "results.xml"
    _result(xml, sorted(BATCH_FIELDS - {"dispatches"}) + extra)
    with pytest.raises(ValueError):
        summarize(xml)
