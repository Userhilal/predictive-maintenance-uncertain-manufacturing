"""Data-independent regression tests for the cross-platform baseline build guard.

Only creates unfitted estimators. No original data are read and no prediction
or fit/score routines are called.
"""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.prediction.ai4i import baseline_config as bc


def _patch_data_dependent_approvals(monkeypatch):
    """Replace data-access calls with stubs to exercise construction in CI."""
    monkeypatch.setattr(bc, "validate_runtime_environment", lambda: {"status": "PASS"})
    monkeypatch.setattr(bc, "load_access_policy", lambda: {})
    monkeypatch.setattr(bc, "load_imbalance_config", lambda: {})
    monkeypatch.setattr(bc, "require_partition_access", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        bc,
        "compute_training_class_weights",
        lambda: SimpleNamespace(class_weights={0: 0.5171111111111111, 1: 15.11038961038961}),
    )
    monkeypatch.setattr(bc, "validate_class_weight_result", lambda result: None)


def test_unfitted_baselines_construct_with_strict_canonical_sha(monkeypatch):
    _patch_data_dependent_approvals(monkeypatch)
    models = bc.build_baseline_estimators()
    assert tuple(models) == bc.MODEL_ORDER
    for estimator in models.values():
        bc.validate_unfitted_estimator(estimator)


def test_raw_file_change_during_construction_is_rejected(monkeypatch, tmp_path):
    _patch_data_dependent_approvals(monkeypatch)

    # Use an isolated genuine copy; changing LF <-> CRLF keeps the canonical
    # fingerprint identical but MUST still fail the mid-build raw-byte guard.
    source = bc.BASELINE_CONFIG_PATH.read_bytes().replace(b"\\r\\n", b"\\n")
    copy_path = tmp_path / "baseline.json"
    copy_path.write_bytes(source)
    monkeypatch.setattr(bc, "BASELINE_CONFIG_PATH", copy_path)

    initial_config = bc.load_baseline_config()
    monkeypatch.setattr(bc, "load_baseline_config", lambda: initial_config)
    original_weights = bc.compute_training_class_weights

    def mutate_copy_during_build():
        copy_path.write_bytes(source.replace(b"\\n", b"\\r\\n"))
        return original_weights()

    monkeypatch.setattr(bc, "compute_training_class_weights", mutate_copy_during_build)
    with pytest.raises(bc.BaselineConfigurationError, match="changed during construction"):
        bc.build_baseline_estimators()


def test_changed_hyperparameters_still_rejected(tmp_path):
    content = bc.BASELINE_CONFIG_PATH.read_bytes().replace(b"\\r\\n", b"\\n")
    assert b'"n_estimators": 200' in content
    path = tmp_path / "changed.json"
    path.write_bytes(content.replace(b'"n_estimators": 200', b'"n_estimators": 500'))
    with pytest.raises(bc.BaselineConfigurationError, match="SHA-256 mismatch"):
        bc.load_baseline_config(path)
