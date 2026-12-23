from datetime import UTC, datetime

import pytest

from nirantar.api.queries import overview
from nirantar.core.clock import FixedClock
from nirantar.core.demo import DemoModeViolation
from nirantar.db.session import tenant_tx
from nirantar.demo.seed import reset_session, seed
from nirantar.ml.live_eval import evaluate_live
from nirantar.security.keys import AuthError, authenticate_api_key


def test_presenter_session_requires_isolation(app_engine, monkeypatch):
    monkeypatch.delenv("NIRANTAR_DEMO", raising=False)
    with pytest.raises(DemoModeViolation):
        seed(app_engine, 1, session_hours=1)
    with pytest.raises(DemoModeViolation):
        reset_session(app_engine, "invalid", 1, "mixed", 1)


def test_presenter_reset_preserves_history_but_retires_keys(app_engine, monkeypatch):
    monkeypatch.setenv("NIRANTAR_DEMO", "1")
    first = seed(app_engine, 2, scenario="recovery", session_hours=1)
    assert first["stats"]["recovered"] == 2
    with pytest.raises(DemoModeViolation):
        reset_session(app_engine, first["api_keys"]["viewer"], 1, "mixed", 1)
    second = reset_session(app_engine, first["api_keys"]["owner"], 2, "unrecovered", 1)
    assert second["tenant_id"] != first["tenant_id"] and second["stats"]["unrecovered"] == 2
    for key in first["api_keys"].values():
        with pytest.raises(AuthError):
            authenticate_api_key(app_engine, key)
    for session, count in [(first, 2), (second, 0)]:
        with tenant_tx(session["tenant_id"], app_engine) as c:
            report = overview(c, datetime.now(UTC))
        assert evaluate_live(app_engine, session["tenant_id"], write=False)["data_source"] == "synthetic"
        assert report["demo"] and report["demo_scenario"] == session["scenario"]
        assert report["recovered"]["count"] == count
    key = second["api_keys"]["owner"]
    assert authenticate_api_key(app_engine, key).tenant_id == second["tenant_id"]
    with pytest.raises(AuthError):
        authenticate_api_key(app_engine, key, FixedClock(datetime.fromisoformat(second["expires_at"])))
