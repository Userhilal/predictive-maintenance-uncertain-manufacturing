"""Public data-free contract tests: no SCANIA test files or fitted models."""
import copy
import itertools
import json

import pytest

from scripts.scania_one_shot_release_gates import (
    CANDIDATES,
    ROOT,
    _read_report,
    evaluate,
)


@pytest.fixture
def proposal():
    return json.loads(
        (ROOT / "configs/scania_one_shot_acceptance_proposal_v1.json").read_text(encoding="utf-8")
    )


@pytest.fixture
def fixture_reports():
    """Software-only dictionaries: NOT real observations or performance results."""
    class_counts = {"0": 4910, "1": 16, "2": 14, "3": 30, "4": 76}
    fp = {"synthetic_fixture_file_id_for_unit_test_only": "unit-test-sha"}
    model_meta = {
        scheme: {
            "training_run_id": "fixture-" + scheme,
            "training_report_sha256": "fixture-report-" + scheme,
            "survival_parameters_sha256": "fixture-params-" + scheme,
        }
        for scheme in ("terminal", "random_original")
    }

    def candidate_gate():
        return {
            "passed_internal_gate": False,
            "metrics": {
                "interval_negative_log_likelihood": {
                    "point_estimate_candidate_minus_prevalence_only": -0.002,
                    "percentile_95_ci": [-0.01, 0.001],
                    "interval_strictly_favours_candidate": False,
                },
                "multiclass_brier_score": {
                    "point_estimate_candidate_minus_prevalence_only": 0.001,
                    "percentile_95_ci": [-0.001, 0.003],
                    "interval_strictly_favours_candidate": False,
                },
            },
        }

    sel = {
        "schema": "scania-pre-test-selection-readiness-v1",
        "status": "VALIDATION_ONLY_REVIEW_REQUIRED_NO_CANDIDATE_BEATS_NULL_ON_BOTH_LOSSES",
        "cohort": {
            "vehicles": 5046, "class_counts": class_counts, "source_sha256": fp,
        },
        "design": {
            "folds": 5, "random_state": 20261216,
            "paired_stratified_bootstrap_replicates": 1000,
            "official_test_opened": False,
        },
        "model_runs": copy.deepcopy(model_meta),
        "exploratory_null_baseline_gates": {
            name: candidate_gate() for name in CANDIDATES
        },
        "validation_ranked_candidates_clearing_null_gate": [],
        "freeze_decision": {"calibration_parameters_frozen": False},
        "official_test": {"opened": False},
    }
    rank = {
        "schema": "scania-paired-ranking-capacity-v1",
        "status": "VALIDATION_ONLY_PAIRED_RANKING_COMPLETED_REVIEW_REQUIRED",
        "validation": {
            "vehicles": 5046, "class_counts": class_counts, "source_sha256": fp,
        },
        "design": {
            "folds": 5, "seed": 20261216,
            "bootstrap_replicates": 1000, "official_test_opened": False,
        },
        "model_provenance": copy.deepcopy(model_meta),
        "science_and_release": {
            "official_test_access": "BLOCKED", "calibrator_frozen": False,
        },
        "horizons": {"48": {
            "observed_event_count": 136,
            "all_six_pairwise_candidate_contrasts": {
                f"{a}__{b}": {} for a, b in itertools.combinations(CANDIDATES, 2)
            },
            "candidate_point_metrics": {
                name: {
                    "roc_auc": 0.67,
                    "average_precision": 0.05,
                    "top_k_ranking": {
                        "5%": {
                            "vehicles": 253,
                            "observed_events_in_top_k": 13,
                            "event_recall_at_k": 13 / 136,
                        },
                    },
                }
                for name in CANDIDATES
            },
        }},
    }
    disc = {
        "schema": "scania-validation-discrimination-v1",
        "status": "VALIDATION_ONLY_RISK_RANKING_COMPLETED_PENDING_REVIEW",
        "input_provenance": {
            "vehicles": 5046, "class_counts": class_counts,
            "validation_source_sha256": fp,
            "training_runs": {
                scheme: {"run_id": meta["training_run_id"], **{
                    key: meta[key] for key in (
                        "training_report_sha256", "survival_parameters_sha256"
                    )
                }}
                for scheme, meta in model_meta.items()
            },
        },
        "validation_design": {
            "deterministic_five_fold_vehicle_oof": True,
            "random_state": 20261216,
            "bootstrap_replicates": 1000,
            "official_test_opened": False,
        },
        "scientific_gate": {
            "official_test_opened": False, "model_frozen": False,
        },
        "horizons": {"48": {
            "event_count": 136,
            "candidates": {
                name: {
                    "risk_ranking_metrics": {
                        "roc_auc": 0.67, "average_precision": 0.05
                    },
                    "paired_minus_no_feature_reference": {
                        "average_precision": {
                            "point_delta_candidate_minus_prevalence_baseline": 0.01,
                            "percentile_95_ci": [0.001, 0.03],
                        },
                    },
                }
                for name in CANDIDATES
            },
        }},
    }
    return sel, rank, disc


def test_negative_probability_skill_blocks_freeze_and_official_test(fixture_reports, proposal):
    evaluation = evaluate(*fixture_reports, proposal)
    assert evaluation["status"] == "BLOCKED_NO_CANDIDATE_PASSES_PROPER_LOSS_GATE"
    assert evaluation["candidates_clearing_exploratory_joint_gate"] == []
    assert not evaluation["freeze"]["authorized"]
    assert not evaluation["freeze"]["performed"]
    assert not evaluation["official_test"]["read"]
    assert not evaluation["official_test"]["executed"]
    assert evaluation["scenario"]["review_vehicles"] == 253
    assert len(evaluation["candidate_evidence"]) == 4


def test_positive_internal_metrics_still_do_not_authorize_test(fixture_reports, proposal):
    selection, ranking, discrimination = copy.deepcopy(fixture_reports)
    for row in selection["exploratory_null_baseline_gates"].values():
        row["passed_internal_gate"] = True
        for loss in row["metrics"].values():
            loss["point_estimate_candidate_minus_prevalence_only"] = -0.01
            loss["percentile_95_ci"] = [-0.02, -0.001]
            loss["interval_strictly_favours_candidate"] = True
    selection["validation_ranked_candidates_clearing_null_gate"] = list(CANDIDATES)
    selection["status"] = (
        "VALIDATION_ONLY_REVIEW_REQUIRED_CANDIDATES_CLEAR_EXPLORATORY_NULL_GATE"
    )
    result = evaluate(selection, ranking, discrimination, proposal)
    assert len(result["candidates_clearing_exploratory_joint_gate"]) == 4
    assert result["status"] == "BLOCKED_PENDING_APPROVAL_AND_INDEPENDENT_RELEASE_EVALUATOR"
    assert result["official_test"]["authorized"] is False
    assert result["freeze"]["performed"] is False


def test_proposed_horizon_and_capacity_are_explicitly_unapproved(proposal):
    s = proposal["proposed_scenario"]
    assert s["primary_horizon_anonymized_steps"] == 48
    assert s["inspect_top_fraction"] == 0.05
    assert s["selected_after_inspecting_validation"] is True
    assert s["operational_horizon_approved"] is False
    assert s["operational_capacity_approved"] is False
    assert proposal["protected_test"]["test_access_authorized"] is False


def test_reject_protected_test_access_claim(fixture_reports, proposal):
    s, r, d = copy.deepcopy(fixture_reports)
    r["design"]["official_test_opened"] = True
    with pytest.raises(ValueError, match="protected-test"):
        evaluate(s, r, d, proposal)


def test_reject_cross_report_model_hash_change(fixture_reports, proposal):
    s, r, d = copy.deepcopy(fixture_reports)
    d["input_provenance"]["training_runs"]["terminal"]["survival_parameters_sha256"] = "changed"
    with pytest.raises(ValueError, match="provenance mismatch"):
        evaluate(s, r, d, proposal)


def test_reject_cohort_and_original_source_mismatch(fixture_reports, proposal):
    s, r, d = copy.deepcopy(fixture_reports)
    r["validation"]["source_sha256"] = {"different": "sha"}
    with pytest.raises(ValueError, match="fingerprint mismatch"):
        evaluate(s, r, d, proposal)
    r["validation"]["source_sha256"] = s["cohort"]["source_sha256"]
    r["validation"]["class_counts"]["1"] = 15
    with pytest.raises(ValueError, match="cohort differs"):
        evaluate(s, r, d, proposal)


def test_reject_stored_gate_flag_contradicting_intervals(fixture_reports, proposal):
    s, r, d = copy.deepcopy(fixture_reports)
    s["exploratory_null_baseline_gates"][CANDIDATES[0]]["passed_internal_gate"] = True
    with pytest.raises(ValueError, match="Stored joint null gate"):
        evaluate(s, r, d, proposal)


def test_reject_missing_direct_candidate_pair(fixture_reports, proposal):
    s, r, d = copy.deepcopy(fixture_reports)
    r["horizons"]["48"]["all_six_pairwise_candidate_contrasts"].popitem()
    with pytest.raises(ValueError, match="complete direct candidate"):
        evaluate(s, r, d, proposal)


def test_reject_candidate_point_difference_across_reports(fixture_reports, proposal):
    s, r, d = copy.deepcopy(fixture_reports)
    d["horizons"]["48"]["candidates"][CANDIDATES[0]]["risk_ranking_metrics"]["roc_auc"] = 0.74
    with pytest.raises(ValueError, match="disagrees"):
        evaluate(s, r, d, proposal)


def test_reject_unapproved_protocol_trying_to_enable_test(fixture_reports, proposal):
    p = copy.deepcopy(proposal)
    p["protected_test"]["execute_final_test_in_this_workflow"] = True
    with pytest.raises(ValueError, match="prohibit automatic freeze"):
        evaluate(*fixture_reports, p)


def test_strict_report_loader_rejects_test_file_name_and_other_roots(tmp_path):
    other = tmp_path / "test_labels.csv"
    other.write_text("not a validation report", encoding="utf-8")
    with pytest.raises(ValueError):
        _read_report(other, "scania_pretest_selection_report.json")
    spoof = tmp_path / "scania_pretest_selection_report.json"
    spoof.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError):
        _read_report(spoof, "scania_pretest_selection_report.json")
