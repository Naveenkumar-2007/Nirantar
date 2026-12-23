from datetime import UTC, datetime, timedelta
from itertools import pairwise

import pandas as pd
import pytest

from nirantar.ml import churn
from nirantar.ml.models import training_threads
from nirantar.ml.tenant_training import temporal_split

NOW = datetime(2026, 10, 1, tzinfo=UTC)


@pytest.mark.parametrize("change", [{"tenant_id": "other"}, {"source": "tenant"}, {"cycle_id": "a"},
                                    {"label": 3}, {"as_of": NOW}, {"feature": float("inf")}])
def test_training_rejects_unreliable_rows(change):
    from nirantar.ml.tenant_training import FEATURE_SET_ID, training_gap

    row = {"tenant_id": "test", "source": "synthetic", "cycle_id": "a", "entity_id": "c", "due_at": NOW,
           "as_of": NOW - timedelta(days=1), "label": 1, "feature_set": FEATURE_SET_ID, "feature": 0.4}
    other = {**row, "cycle_id": "b", "label": 0}
    assert training_gap(pd.DataFrame([row, other]), "test", "synthetic", NOW) is None
    assert training_gap(pd.DataFrame([row, {**other, **change}]), "test", "synthetic", NOW)


def test_same_instant_never_crosses_temporal_windows():
    ts = pd.DataFrame({"as_of": [NOW + timedelta(hours=i // 3) for i in range(101)]})
    windows = list(temporal_split(ts.sample(frac=1, random_state=1)).values())
    assert sum(map(len, windows)) == len(ts)
    for left, right in pairwise(windows):
        assert left.as_of.max() < right.as_of.min()


def test_outcomes_at_or_after_next_window_cannot_train_earlier_predictions():
    times = pd.date_range(NOW, periods=100, freq="D")
    rows = pd.DataFrame({"as_of": times, "label_known_at": times + timedelta(days=3)})
    windows = list(temporal_split(rows).values())
    assert list(map(len, windows)) == [57, 7, 7, 20]
    for left, right in pairwise(windows):
        assert left.label_known_at.max() < right.as_of.min()


def test_embargoed_observations_are_not_new_training_data():
    from nirantar.ml.monitoring import label_growth

    metadata = {"rows": {"train": 55, "test": 15}, "excluded": {"overlap": 25, "immature": 5}}
    assert label_growth(metadata, 100) == 0
    assert label_growth(metadata, 125) == 0.25
    assert label_growth({"rows": {"train": 100}}, 100) == 0


def test_training_resource_limit(monkeypatch):
    monkeypatch.setenv("NIRANTAR_ML_THREADS", "1")
    assert training_threads() == 1
    monkeypatch.setenv("NIRANTAR_ML_THREADS", "0")
    with pytest.raises(ValueError):
        training_threads()


@pytest.mark.parametrize("build", [churn.build_m6_training_set, churn.build_m13_training_set])
def test_churn_training_uses_only_known_events_and_pre_churn_snapshots(monkeypatch, build):
    class Lake:
        def read(self, table, tenant):
            if table == churn.M1_TABLE:
                return pd.DataFrame({"entity_id": ["known", "known", "future"], "label": [False] * 3,
                                     "as_of": [NOW - timedelta(days=5), NOW, NOW - timedelta(days=1)]})
            return pd.DataFrame({"entity_id": ["known", "future"], "status": ["churned"] * 2,
                                 "churn_type": ["involuntary"] * 2,
                                 "churn_at": [NOW - timedelta(days=2), NOW + timedelta(days=3)]})

    monkeypatch.setattr(churn, "_with_tenure", lambda lake, tenant, df: df)
    monkeypatch.setattr(churn, "_write", lambda *args: None)
    rows = build(Lake(), "test", now=NOW, source="synthetic")
    assert rows.entity_id.tolist() == ["known"]
    assert rows.as_of.tolist() == [NOW - timedelta(days=5)]
    assert rows.label.tolist() == [True]
