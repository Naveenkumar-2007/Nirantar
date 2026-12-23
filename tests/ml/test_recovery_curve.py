"""Synthetic contract fixtures only. No merchant performance assertions."""
from datetime import UTC, datetime

import pandas as pd
import pytest

from nirantar.ml.recovery_curve import evaluate, report

NOW = datetime(2026, 12, 1, tzinfo=UTC)


def cycles():
    times = pd.date_range(end=NOW, periods=300, freq="D")
    delays = pd.to_timedelta([1, 7, 30, None, 31] * 60, unit="D")
    return pd.DataFrame({"cycle_id": range(300), "tenant_id": "tenant_a", "as_of": NOW,
                         "first_attempt_at": times, "first_attempt_failed": True,
                         "paid_at": times + delays, "paid": delays.notna(), "method": "upi",
                         "failure_category": "technical"}).assign(
        paid_at=lambda f: f.paid_at.where(f.paid_at <= NOW), paid=lambda f: f.paid_at.notna())


def test_capture_curve_uses_only_mature_cycles_and_separated_windows():
    rows = cycles()
    result = evaluate(rows, "tenant_a", NOW)
    assert result["immature"] == result["embargoed"] == 30
    assert (result["train"], result["test"]) == (186, 54)
    estimates = [r["mean_prediction"] for r in result["days"].values()]
    assert 0 < estimates[0] < estimates[1] < estimates[2] < 1
    assert [r["model"]["base_rate"] for r in result["days"].values()] == pytest.approx(
        [10 / 54, 21 / 54, 32 / 54])
    # Changing test outcomes must not affect fitted probabilities.
    rows.loc[216, "paid_at"] = rows.loc[216, "first_attempt_at"]
    second = evaluate(rows, "tenant_a", NOW)
    assert estimates == [r["mean_prediction"] for r in second["days"].values()]


@pytest.mark.parametrize(("field", "invalid"), [
    ("tenant_id", "tenant_b"), ("cycle_id", 2), ("paid", False), ("first_attempt_at", pd.NaT),
    ("paid_at", NOW + pd.Timedelta(days=1)),
])
def test_bad_observations_block_evaluation(field, invalid):
    rows = cycles()
    rows.loc[0, field] = invalid
    assert evaluate(rows, "tenant_a", NOW)["status"] == "not_ready"


def test_no_data_and_snapshot_change_are_explicit():
    class Lake:
        version = 1

        def snapshot_info(self, name):
            return self.version

        def read(self, name, tenant, columns):
            assert tenant == "tenant_a"
            self.version += 1
            return cycles()

    assert evaluate(pd.DataFrame(), "tenant_a", NOW)["status"] == "not_ready"
    assert report(Lake(), "tenant_a", NOW)["status"] == "not_ready"
