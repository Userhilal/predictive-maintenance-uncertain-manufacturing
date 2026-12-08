"""Step 5.1.1 Task E: inspect an evaluation policy without training or scoring.

No data files, estimators, protected test rows, or prediction outputs are read here.
This module deliberately has no fit/predict/score or metric-execution functions.
"""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from .feature_contract import PROJECT_ROOT

PROTOCOL_PATH = PROJECT_ROOT / "configs" / "ai4i_evaluation_protocol.json"
PROTOCOL_VERSION = "1.0.0"
APPROVED_CANDIDATES = (
    "dummy_classifier", "logistic_regression", "random_forest"
)
SECONDARY_METRICS = frozenset({
    "precision", "recall", "f1", "f2", "roc_auc", "balanced_accuracy",
    "mcc", "confusion_matrix", "brier_score", "calibration_curve",
})


class EvaluationProtocolError(ValueError):
    """Invalid or unsafe pre-training evaluation policy."""


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise EvaluationProtocolError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _require_equal(mapping: dict[str, Any], key: str, expected: Any) -> None:
    if mapping.get(key) != expected:
        raise EvaluationProtocolError(
            f"Unsafe or unexpected '{key}': {mapping.get(key)!r}; expected {expected!r}"
        )


def _require_mapping(mapping: dict[str, Any], key: str) -> dict[str, Any]:
    value = mapping.get(key)
    if not isinstance(value, dict):
        raise EvaluationProtocolError(f"Missing or invalid section: {key}")
    return value


def validate_evaluation_protocol(protocol: dict[str, Any]) -> dict[str, Any]:
    """Validate the *planning-only* contract. Return a detached copy."""
    if not isinstance(protocol, dict):
        raise EvaluationProtocolError("Protocol must be a mapping")

    for key, expected in (
        ("protocol_version", PROTOCOL_VERSION),
        ("project_step", "5.1.1"),
        ("task", "E - Baseline Evaluation Protocol"),
        ("dataset", "AI4I 2020"),
        ("prediction_task", "binary_classification"),
        ("positive_label", 1),
        ("negative_label", 0),
        ("random_seed", 42),
        ("model_candidates", list(APPROVED_CANDIDATES)),
        ("primary_metric", "average_precision"),
        ("current_status", "PROTOCOL_DEFINED_ONLY_NO_TRAINING_NO_EVALUATION"),
    ):
        _require_equal(protocol, key, expected)

    metrics = protocol.get("secondary_metrics")
    if not isinstance(metrics, list) or set(metrics) != SECONDARY_METRICS or len(metrics) != len(SECONDARY_METRICS):
        raise EvaluationProtocolError("Secondary metrics do not match approved set")
    definitions = _require_mapping(protocol, "metric_definitions")
    for key in ("average_precision", "trapezoidal_pr_auc", "brier_score"):
        if not isinstance(definitions.get(key), str) or not definitions[key].strip():
            raise EvaluationProtocolError(f"Missing metric distinction: {key}")

    access = _require_mapping(protocol, "data_access")
    for key, expected in (
        ("training_partition", "train"),
        ("validation_partition", "validation"),
        ("protected_partition", "test"),
        ("fit_on", ["train"]),
        ("model_selection_on", ["validation"]),
        ("threshold_selection_on", ["validation"]),
        ("calibration_fit_on", ["train", "validation"]),
        ("protected_test_used_during_development", False),
        ("final_test_access_requires_formal_release", True),
        ("stage_5_1_1_allows_model_training", False),
        ("stage_5_1_1_allows_prediction", False),
        ("stage_5_1_1_allows_evaluation", False),
    ):
        _require_equal(access, key, expected)

    threshold = _require_mapping(protocol, "threshold_policy")
    for key, expected in (
        ("status", "SPECIFIED_NOT_EXECUTED"),
        ("selection_partition", "validation"),
        ("reference_threshold", 0.5),
        ("threshold_locked", False),
        ("business_costs_observed", False),
        ("threshold_selection_permitted_during_step_5_1_1", False),
    ):
        _require_equal(threshold, key, expected)

    validation = _require_mapping(protocol, "validation_policy")
    _require_equal(validation, "threshold_free_metrics_used_for_model_selection", True)
    _require_equal(validation, "test_usage",
                   "one final protected holdout evaluation only after all choices locked and formal release")
    calibration = _require_mapping(protocol, "calibration_policy")
    for key, expected in (
        ("status", "PLANNED_NOT_EXECUTED"),
        ("fit_requires_disjoint_or_oof_predictions", True),
        ("never_fit_to_test", True),
        ("weighted_probabilities_not_assumed_calibrated", True),
    ):
        _require_equal(calibration, key, expected)
    integrity = _require_mapping(protocol, "integrity_policy")
    for flag in (
        "preserve_partitions", "preserve_original_artifacts",
        "preserve_feature_contract", "no_resampling",
        "no_additional_datasets", "no_xgboost", "no_training_until_authorized",
    ):
        _require_equal(integrity, flag, True)
    return deepcopy(protocol)


def load_evaluation_protocol(path: Path | None = None) -> dict[str, Any]:
    """Read configuration only. Never access AI4I data or test partitions."""
    source = PROTOCOL_PATH if path is None else Path(path)
    try:
        with source.open("r", encoding="utf-8") as handle:
            document = json.load(handle, object_pairs_hook=_no_duplicate_keys)
    except (OSError, json.JSONDecodeError) as exc:
        raise EvaluationProtocolError(f"Cannot read evaluation protocol: {exc}") from exc
    return validate_evaluation_protocol(document)


def evaluation_protocol_summary(path: Path | None = None) -> dict[str, Any]:
    """Structured summary safe to use in pre-training review reports."""
    policy = load_evaluation_protocol(path)
    return {
        "status": policy["current_status"],
        "version": policy["protocol_version"],
        "primary_metric": policy["primary_metric"],
        "model_candidates": list(policy["model_candidates"]),
        "model_training_performed": False,
        "model_evaluation_performed": False,
        "protected_test_released": False,
        "next_gate": "Task F reproducibility, Task G final verification and formal authorization",
    }
