import pytest

from nirantar.payments.bank_matching import BankCredit, match_credits, parse_statement


def source():
    return {"items": [
        {"entity_id": "pay1", "type": "payment", "settlement_id": "set1", "settled": True,
         "settlement_utr": "utr1", "currency": "INR", "credit": 10000, "debit": 0},
        {"entity_id": "refund1", "type": "refund", "settlement_id": "set1", "settled": True,
         "settlement_utr": "utr1", "currency": "INR", "credit": 0, "debit": 1000},
    ]}


def credit(amount=9000, entry="entry1", currency="INR"):
    return BankCredit(entry_id=entry, utr="utr1", currency=currency, amount_minor=amount)


def test_net_settlement_matches_exact_credit():
    result = match_credits(source(), [credit()])
    assert result["all_matched"]
    assert result["items"][0]["expected_minor"] == 9000


def test_single_settlement_cannot_match_two_transfer_references():
    report = source()
    report["items"].append(dict(report["items"][0], entity_id="pay2", settlement_utr="utr2"))
    other = BankCredit(entry_id="entry2", utr="utr2", currency="INR", amount_minor=10000)
    result = match_credits(report, [credit(), other])
    assert not result["all_matched"]
    assert [r["status"] for r in result["items"]] == ["ambiguous_provider_reference"] * 2


def test_partial_report_cannot_clear_pending_entries():
    report = source()
    report["items"].append({"entity_id": "later", "settled": False})
    result = match_credits(report, [credit()])
    assert result["items"][0]["status"] == "matched"
    assert not result["all_matched"] and result["pending_provider_entries"] == ["later"]
    report = source()
    report["items"][0]["settlement_id"] = None
    assert not match_credits(report, [credit()])["all_matched"]


@pytest.mark.parametrize("entries,status", [
    ([credit(8000)], "amount_mismatch"),
    ([credit(), credit(entry="entry2")], "ambiguous_bank_reference"),
    ([], "missing_bank_credit"),
])
def test_ambiguous_or_missing_credit_is_not_matched(entries, status):
    result = match_credits(source(), entries)
    assert not result["all_matched"]
    assert result["items"][0]["status"] == status


def test_duplicate_ids_and_currency_mismatch():
    with pytest.raises(ValueError):
        match_credits(source(), [credit(), credit()])
    assert not match_credits(source(), [credit(currency="USD")])["all_matched"]
    repeated = source()
    repeated["items"].append(repeated["items"][0])
    with pytest.raises(ValueError):
        match_credits(repeated, [credit()])


def test_missing_utr_and_empty_report_never_claim_match():
    missing = source()
    missing["items"][0]["settlement_utr"] = None
    assert not match_credits(missing, [credit()])["all_matched"]
    assert not match_credits({"items": []}, [])["all_matched"]


def test_split_requires_full_explicit_group_and_exact_amount():
    entries = parse_statement("\ufeffentry_id,utr,currency,amount_minor\r\na,utr1,INR,3000\r\nb,utr1,INR,6000")
    assert not match_credits(source(), entries)["all_matched"]
    result = match_credits(source(), entries, approved_splits=[["a", "b"]])
    assert result["all_matched"] and not result["bank_statement_verified"]
    with pytest.raises(ValueError):
        match_credits(source(), entries, approved_splits=[["a", "c"]])
    entries[0].amount_minor += 1
    assert not match_credits(source(), entries, approved_splits=[["a", "b"]])["all_matched"]


def test_reused_provider_reference_does_not_automatically_net():
    report = source()
    report["items"][1]["settlement_id"] = "different"
    assert match_credits(report, [credit()])["items"][0]["status"] == "ambiguous_provider_reference"


@pytest.mark.parametrize("row", ["", "id,utr,INR,1.0", "id,utr,INR,-1", "id,utr,INR,10,extra", '"unclosed'])
def test_invalid_statement_rejected(row):
    with pytest.raises(ValueError):
        parse_statement("entry_id,utr,currency,amount_minor\n" + row)
