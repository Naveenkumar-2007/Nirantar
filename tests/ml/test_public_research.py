import json

import pandas as pd
import pytest

from nirantar.data import public_sources as sources
from nirantar.ml import public_research as research


def test_outcome_window_is_excluded_from_features():
    cutoff = pd.Timestamp("2011-09-01")
    orders = pd.DataFrame({"date": [cutoff + pd.Timedelta(days=n) for n in [-181, -180, -1, 0, 90]],
                           "customer": ["old", "a", "b", "a", "b"], "units": 1, "spend": 4})
    sample = research.repeat_sample(orders, cutoff)
    assert sample.label.to_dict() == {"a": 1, "b": 0}
    assert sample.recency_days.to_dict() == {"a": 180, "b": 1}
    orders.loc[3, "spend"] = 100000
    pd.testing.assert_frame_equal(sample, research.repeat_sample(orders, cutoff))


def test_invalid_public_inputs_never_score(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="unexpected UCI"):
        sources.verify("uci-502.zip", b"unexpected")
    monkeypatch.setattr(sources, "RAW", tmp_path)
    monkeypatch.setattr(sources, "sources", lambda: {"pulse-LICENSE": "local"})
    (tmp_path / "pulse-LICENSE").write_text("changed")
    with pytest.raises(ValueError, match="snapshot mismatch"):
        sources.manifest()
    frame = pd.DataFrame({"label": [1, 0]})
    with pytest.raises(ValueError, match="invalid benchmark"):
        research.benchmark(frame, frame, ["label"], False)


def test_ambiguous_quarter_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(research, "RAW", tmp_path)
    entry = {"name": "Retail", "paymentInstruments": [{"type": "TOTAL", "count": 99}]}
    for name, payload in [("merchant", {"aggregated": {"registeredCount": 10}}),
                          ("transaction", {"transactionData": [entry, entry]})]:
        (tmp_path / f"{name}-2018-1.json").write_text(json.dumps({"success": True, "code": "SUCCESS", "data": payload}))
    with pytest.raises(ValueError, match="category"):
        research.pulse()


def test_inputs_are_pinned_to_public_sources():
    files = sources.sources()
    assert len(files) == 73
    assert all(url.startswith(("https://archive.ics.uci.edu/", f"https://raw.githubusercontent.com/PhonePe/pulse/{sources.PULSE}/"))
               for url in files.values())
