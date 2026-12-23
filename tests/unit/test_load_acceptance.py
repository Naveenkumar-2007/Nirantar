import pytest

from scripts.ops.load_test import summary


def evidence():
    return {"carts": 100, "failed_once": 100, "events": 200, "outbox": 200, "complete_pairs": 100}


@pytest.mark.parametrize("field", list(evidence()))
def test_incomplete_checkout_fails_even_at_low_latency(field):
    samples = {"read": [10.0] * 100, "ingest": [20.0] * 100}
    counts = evidence()
    assert summary(samples, {}, 10, 4, counts)["pass"]
    counts[field] -= 1
    assert not summary(samples, {}, 10, 4, counts)["pass"]


def test_performance_limits_are_strict_and_require_both_operations():
    samples = {"read": [100.0] * 100, "ingest": [200.0] * 100}
    assert not summary(samples, {"read 503": 2}, 10, 4, evidence())["pass"]
    for kind, limit in (("read", 500), ("ingest", 800)):
        assert not summary({kind: samples[kind]}, {}, 10, 4, evidence())["pass"]
        assert not summary(samples | {kind: [limit] * 100}, {}, 10, 4, evidence())["pass"]
