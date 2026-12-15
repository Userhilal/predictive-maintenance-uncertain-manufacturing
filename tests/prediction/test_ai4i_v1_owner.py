"""Mandatory owner verification, deliberately outside the public profile."""
from sklearn.ensemble import RandomForestClassifier

from src.prediction.ai4i import frozen_v1 as v


def test_verified_owner_load(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("No fit, prediction or dynamic Markdown discovery")

    monkeypatch.setattr(RandomForestClassifier, "fit", forbidden)
    monkeypatch.setattr(RandomForestClassifier, "predict_proba", forbidden)
    monkeypatch.setattr(v.f, "manifest", forbidden)
    bundle = v.load_candidate()
    assert bundle["threshold"] == .16
    assert len(bundle["model"].estimators_) == 200
