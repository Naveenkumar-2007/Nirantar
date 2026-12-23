from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock

import pytest
from sqlalchemy import Engine, text

from nirantar.billing.service import create_tenant
from nirantar.core.ids import new_id
from nirantar.db.session import tenant_tx
from nirantar.ml.features import build_features
from nirantar.ml.models import m1_debit_failure as m1
from nirantar.ml.recursim import SimConfig, simulate
from nirantar.ml.serving import Predictor

pytestmark = pytest.mark.integration


def test_predictions_are_persisted_with_version_and_feature_hash(app_engine: Engine) -> None:
    sim = simulate(SimConfig(n_customers=300, months=8, seed=2))
    feats = build_features(sim.customers, sim.debits, sim.failures, sim.bank_hourly)
    model = m1.train(feats).model
    predictor = Predictor(model, m1.MODEL_NAME, "test-1")
    t = new_id("ten")
    rows = feats[feats.month == 7].head(5)
    with tenant_tx(t, app_engine) as c:
        create_tenant(c, t, "x")
        preds = predictor.predict_and_log(c, t, rows, "debit_id", datetime.now(UTC))
        stored = c.execute(text("SELECT model_version, features_hash, score FROM ai.predictions")).all()
    assert len(preds) == len(stored) == 5
    assert all(0 < p.score < 1 for p in preds)
    assert {s.model_version for s in stored} == {"test-1"}
    invalid_batches = [[[0.5, 0.5]] * 4, [[0.5]] * 5]
    for last in ([0.5, float("nan")], [-1.0, 2.0], [0.5, 0.6]):
        invalid_batches.append([[0.5, 0.5]] * 4 + [last])
    with tenant_tx(t, app_engine) as c:
        for invalid in invalid_batches:
            broken = Mock()
            broken.predict_proba.return_value = invalid
            with pytest.raises(ValueError, match="invalid binary probabilities"):
                Predictor(broken, m1.MODEL_NAME, "invalid").predict_and_log(c, t, rows, "debit_id", datetime.now(UTC))
        assert c.scalar(text("SELECT count(*) FROM ai.predictions")) == 5
    with pytest.raises(ValueError, match="serving contract"):
        with tenant_tx(t, app_engine) as c:
            predictor.predict_and_log(c, t, rows.drop(columns=["bank_td_rate_24h"]), "debit_id", datetime.now(UTC))


def test_champion_loads_from_registry_when_trained(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A promotion between resolving and downloading must not mislabel a prediction."""
    import mlflow
    from sklearn.dummy import DummyClassifier

    from nirantar.ml import registry

    previous = mlflow.get_tracking_uri(), mlflow.get_registry_uri()
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"sqlite:///{(tmp_path / 'registry.db').as_posix()}")
    try:
        registry.configure()
        client = mlflow.tracking.MlflowClient()
        name = m1.MODEL_NAME
        client.create_registered_model(name)
        versions = []
        for label in (0, 1):
            model = DummyClassifier(strategy="constant", constant=label).fit([[0], [1]], [0, 1])
            path = tmp_path / f"classifier-{label}"
            mlflow.sklearn.save_model(model, str(path), pip_requirements=[])
            versions.append(str(client.create_model_version(name, path.as_uri()).version))
        registry.promote(name, versions[0])
        load = mlflow.sklearn.load_model

        def load_during_promotion(uri: str) -> object:
            registry.promote(name, versions[1])
            return load(uri)

        monkeypatch.setattr(mlflow.sklearn, "load_model", load_during_promotion)
        for version, label in zip(versions, (0, 1), strict=True):
            predictor = Predictor.from_registry(name)
            assert predictor.model_version == version
            assert predictor.model.predict([[0]]).tolist() == [label]
    finally:
        mlflow.set_tracking_uri(previous[0])
        mlflow.set_registry_uri(previous[1])
