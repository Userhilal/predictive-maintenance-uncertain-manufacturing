"""Task E contract tests only: no test observations, fitting or prediction."""
from copy import deepcopy

import pytest

from src.prediction.ai4i import evaluation_protocol as ep


def test_loads_real_committed_protocol():
    p = ep.load_evaluation_protocol()
    assert p["primary_metric"] == "average_precision"


def test_no_training_or_evaluation():
    s = ep.evaluation_protocol_summary()
    assert s["model_training_performed"] is False
    assert s["model_evaluation_performed"] is False
    assert s["protected_test_released"] is False


def test_contract_preserves_model_candidates():
    assert ep.load_evaluation_protocol()["model_candidates"] == list(ep.APPROVED_CANDIDATES)


@pytest.mark.parametrize("path,value", [
    (("data_access","protected_test_used_during_development"), True),
    (("data_access","model_selection_on"), ["test"]),
    (("data_access","fit_on"), ["train","test"]),
    (("data_access","threshold_selection_on"), ["test"]),
    (("data_access","calibration_fit_on"), ["test"]),
    (("data_access","stage_5_1_1_allows_model_training"), True),
    (("threshold_policy","threshold_selection_permitted_during_step_5_1_1"), True),
    (("threshold_policy","selection_partition"), "test"),
    (("threshold_policy","threshold_locked"), True),
    (("calibration_policy","never_fit_to_test"), False),
    (("integrity_policy","no_xgboost"), False),
    (("integrity_policy","no_resampling"), False),
])
def test_forbidden_config_changes_rejected(path, value):
    p = deepcopy(ep.load_evaluation_protocol())
    p[path[0]][path[1]] = value
    with pytest.raises(ep.EvaluationProtocolError):
        ep.validate_evaluation_protocol(p)


def test_accuracy_cannot_replace_primary_metric():
    p = deepcopy(ep.load_evaluation_protocol())
    p["primary_metric"] = "accuracy"
    with pytest.raises(ep.EvaluationProtocolError):
        ep.validate_evaluation_protocol(p)


def test_no_extra_model():
    p = deepcopy(ep.load_evaluation_protocol())
    p["model_candidates"].append("xgboost")
    with pytest.raises(ep.EvaluationProtocolError):
        ep.validate_evaluation_protocol(p)


def test_summary_is_deterministic():
    assert ep.evaluation_protocol_summary() == ep.evaluation_protocol_summary()
