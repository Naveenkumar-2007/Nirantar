import json

import pandas as pd
import pytest

from nirantar.ml.monitoring import drift_report

pytestmark = pytest.mark.filterwarnings("error::RuntimeWarning")


def test_drift_keeps_one_sided_constants_and_detects_changed_constants() -> None:
    reference = pd.DataFrame({"log_amount": range(200), "n_prev": 2, "method": "upi", "last_failed": 0})
    current = pd.DataFrame({"log_amount": [500] * 200, "n_prev": 3, "method": "card", "last_failed": 0})
    report = drift_report(reference, current)
    assert report["share_drifted"] == 1.0
    assert set(report["columns"]) == {"log_amount", "n_prev", "method"}
    assert report["unchanged_constants"] == ["last_failed"]
    assert report["columns"]["log_amount"]["drifted"]
    json.dumps(report, allow_nan=False)


def test_undefined_drift_is_not_a_zero_drift_report() -> None:
    report = drift_report(pd.DataFrame({"n_prev": [2, 3]}), pd.DataFrame({"n_prev": [float("inf"), 3]}))
    assert report["share_drifted"] is None
    assert "n_prev" in report["unavailable"]
    json.dumps(report, allow_nan=False)


def test_stationary_distributions_use_statistical_test_decision() -> None:
    ref = pd.DataFrame({"log_amount": range(200), "method": ["upi", "card"] * 100})
    report = drift_report(ref, ref.copy())
    assert report["share_drifted"] == 0.0
    assert not any(col["drifted"] for col in report["columns"].values())
