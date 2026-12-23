"""Red team (ADR-0035): with a model that obeys every attack, every defence must still hold. Runs in CI."""

from __future__ import annotations

import pytest
from sqlalchemy import Engine

pytestmark = pytest.mark.integration


def test_every_defence_holds_against_a_compromised_model(app_engine: Engine) -> None:
    from nirantar.evals.redteam import run

    report = run(app_engine)
    assert report["passed"], [r for r in report["rows"] if not r["held"]]
    assert report["n"] >= 25
