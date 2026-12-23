import pytest

from scripts.ops.normalize_statement import normalize_statement

HEAD = "\ufeffRef,Note,DR,ID,CR\r\n"
COLUMNS = ("ID", "Ref", "CR", "DR")


def test_minimal_credit_export():
    raw = HEAD + 'ref,"private, note",0,a,123.01\r\n,,2,b,\nref2,,,c,0.1'
    assert normalize_statement(raw, COLUMNS) == "entry_id,utr,currency,amount_minor\na,ref,INR,12301\nc,ref2,INR,10\n"


@pytest.mark.parametrize("row", [
    "ref,,0,a,1.009", "ref,,0,a,1e5", "ref,,1,a,2", "ref,,0,a,0", "ref,,0,a,-1",
    ",ref,0,a,1", "ref,,0,=x,1", "ref,,0,a,1\nref2,,0,a,2", "ref,,0,a", "ref,,1,a,",
])
def test_reject_ambiguous_exports(row):
    with pytest.raises(ValueError):
        normalize_statement(HEAD + row, COLUMNS)
