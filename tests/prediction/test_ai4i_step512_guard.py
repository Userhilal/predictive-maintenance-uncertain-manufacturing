"""Step 5.1.2 non-training smoke checks with NO synthetic source observations."""
import inspect

import pytest

from src.prediction.ai4i import train_validate_baselines as step


def test_training_explicit_opt_in():
    with pytest.raises(step.Step512Error, match="--authorize-step512"):
        step.run_step512(authorized=False)


def test_guard_blocks_data_loader_without_opt_in(monkeypatch):
    def forbidden():
        pytest.fail("Development data loaded without permission")
    monkeypatch.setattr(step, "load_development_data", forbidden)
    with pytest.raises(step.Step512Error):
        step.run_step512()


def test_preconditions_leave_test_locked():
    step.validate_preconditions()


def test_only_original_candidates_and_no_extra_training():
    assert step.MODEL_ORDER == ("dummy_classifier", "logistic_regression", "random_forest")
    assert len(step.THRESHOLDS) == 19


def test_no_test_loader_or_synthetic_samples_in_training_module():
    source = inspect.getsource(step)
    assert 'load_partition("test"' not in source
    assert 'load_partition(\'test\'' not in source
    assert "make_classification" not in source
    assert "SMOTE" not in source
    assert "train_test_split" not in source
