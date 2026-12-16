"""One-shot SCANIA acceptance, calibration and official-test stop-gate report.

This program NEVER reads any SCANIA official test files, NEVER freezes a
candidate, and NEVER executes a final test. It only verifies and reconciles
owner-local AGGREGATE validation reports with an explicitly UNAPPROVED
research protocol. Gate failure is a valid, successful program outcome.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = ROOT / "data" / "processed"
CANDIDATES = (
    "terminal::cox_ph::power",
    "terminal::weibull_aft::power",
    "random_original::cox_ph::power",
    "random_original::weibull_aft::power",
)
REQUIRED_FILES = {
    "selection": "scania_pretest_selection_report.json",
    "ranking": "paired_ranking_capacity_report.json",
    "discrimination": "discrimination_audit_report.json",
}


def _read_report(path: Path, expected_name: str):
    """Read exactly an allowed owner-local aggregate JSON, never a test file."""
    path = Path(path)
    resolved = path.expanduser().resolve(strict=True)
    if (
        path.name != expected_name
        or not resolved.is_relative_to(DATA_ROOT.resolve())
        or not resolved.is_file()
        or path.is_symlink()
    ):
        raise ValueError("Only named aggregate validation reports under data/processed/ are allowed")
    binary = resolved.read_bytes()
    if len(binary) > 10_000_000:
        raise ValueError("Oversized aggregate validation report")
    result = json.loads(binary)
    if not isinstance(result, dict):
        raise ValueError("Invalid aggregate JSON object")
    return result, {
        "relative_path": resolved.relative_to(ROOT).as_posix(),
        "sha256": hashlib.sha256(binary).hexdigest(),
    }


def _finite_float(number, name):
    if isinstance(number, bool) or not isinstance(number, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    number = float(number)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def _same_candidate_metadata(selection, ranking, discrimination):
    """Ensure all THREE reports use the same authenticated training artifacts."""
    for scheme in ("terminal", "random_original"):
        selection_row = selection["model_runs"][scheme]
        ranking_row = ranking["model_provenance"][scheme]
        discrimination_row = discrimination["input_provenance"]["training_runs"][scheme]
        for name, fields in {
            "training_run_id": (
                selection_row["training_run_id"],
                ranking_row["training_run_id"],
                discrimination_row["run_id"],
            ),
            "survival_parameters_sha256": (
                selection_row["survival_parameters_sha256"],
                ranking_row["survival_parameters_sha256"],
                discrimination_row["survival_parameters_sha256"],
            ),
            "training_report_sha256": (
                selection_row["training_report_sha256"],
                ranking_row["training_report_sha256"],
                discrimination_row["training_report_sha256"],
            ),
        }.items():
            if len(set(fields)) != 1 or not fields[0]:
                raise ValueError(f"Cross-report training provenance mismatch: {scheme} / {name}")


def _validate_inputs(selection, ranking, discrimination, protocol):
    if (
        selection.get("schema") != "scania-pre-test-selection-readiness-v1"
        or ranking.get("schema") != "scania-paired-ranking-capacity-v1"
        or discrimination.get("schema") != "scania-validation-discrimination-v1"
        or protocol.get("schema") != "scania-single-run-acceptance-proposal-v1"
    ):
        raise ValueError("Expected three precise validation aggregate schemas and protocol v1")
    if (
        selection.get("status")
        not in (
            "VALIDATION_ONLY_REVIEW_REQUIRED_NO_CANDIDATE_BEATS_NULL_ON_BOTH_LOSSES",
            "VALIDATION_ONLY_REVIEW_REQUIRED_CANDIDATES_CLEAR_EXPLORATORY_NULL_GATE",
        )
        or ranking.get("status")
        != "VALIDATION_ONLY_PAIRED_RANKING_COMPLETED_REVIEW_REQUIRED"
        or discrimination.get("status")
        != "VALIDATION_ONLY_RISK_RANKING_COMPLETED_PENDING_REVIEW"
    ):
        raise ValueError("Missing completed internal validation reports")
    n = selection["cohort"]["vehicles"]
    classes = {"0": 4910, "1": 16, "2": 14, "3": 30, "4": 76}
    if (
        n != 5046
        or selection["cohort"]["class_counts"] != classes
        or ranking["validation"]["vehicles"] != n
        or ranking["validation"]["class_counts"] != classes
        or discrimination["input_provenance"]["vehicles"] != n
        or discrimination["input_provenance"]["class_counts"] != classes
    ):
        raise ValueError("Audited original validation cohort differs between reports")
    sources = (
        selection["cohort"]["source_sha256"],
        ranking["validation"]["source_sha256"],
        discrimination["input_provenance"]["validation_source_sha256"],
    )
    if sources[0] != sources[1] or sources[0] != sources[2]:
        raise ValueError("Validation source fingerprint mismatch")
    _same_candidate_metadata(selection, ranking, discrimination)
    d_sel = selection["design"]
    d_rank = ranking["design"]
    d_disc = discrimination["validation_design"]
    if (
        d_sel["folds"] != 5
        or d_rank["folds"] != 5
        or d_disc["deterministic_five_fold_vehicle_oof"] is not True
        or d_sel["random_state"] != 20261216
        or d_rank["seed"] != 20261216
        or d_disc["random_state"] != 20261216
        or d_sel["paired_stratified_bootstrap_replicates"] < 1000
        or d_rank["bootstrap_replicates"] < 1000
        or d_disc["bootstrap_replicates"] < 1000
    ):
        raise ValueError("Fold/seed/paired bootstrap design mismatch")
    if (
        d_sel.get("official_test_opened") is not False
        or d_rank.get("official_test_opened") is not False
        or d_disc.get("official_test_opened") is not False
        or selection["official_test"].get("opened") is not False
        or ranking["science_and_release"].get("official_test_access") != "BLOCKED"
        or discrimination["scientific_gate"].get("official_test_opened") is not False
        or selection["freeze_decision"].get("calibration_parameters_frozen") is not False
        or ranking["science_and_release"].get("calibrator_frozen") is not False
        or discrimination["scientific_gate"].get("model_frozen") is not False
    ):
        raise ValueError("Contradictory protected-test or model-freeze claim")
    if (
        protocol["scope"] != "VALIDATION_REVIEW_ONLY_NOT_AN_APPROVED_RELEASE_PROTOCOL"
        or protocol["protected_test"]["read_any_test_data_in_this_workflow"] is not False
        or protocol["protected_test"]["execute_final_test_in_this_workflow"] is not False
        or protocol["protected_test"]["allow_automatic_model_freeze"] is not False
        or protocol["protected_test"]["test_access_authorized"] is not False
    ):
        raise ValueError("Protocol must explicitly prohibit automatic freeze or test access")
    return n


def evaluate(selection, ranking, discrimination, protocol):
    """Pure evaluation of signed-by-nobody proposal; always fail closed."""
    n = _validate_inputs(selection, ranking, discrimination, protocol)
    scenario = protocol["proposed_scenario"]
    horizon = scenario["primary_horizon_anonymized_steps"]
    frac = _finite_float(scenario["inspect_top_fraction"], "inspect_top_fraction")
    if horizon not in (6, 12, 24, 48) or frac not in (0.01, 0.05, 0.10):
        raise ValueError("Proposed horizon/capacity must be an evaluated combination")
    if (
        scenario["selected_after_inspecting_validation"] is not True
        or scenario["operational_horizon_approved"] is not False
        or scenario["operational_capacity_approved"] is not False
        or scenario["measured_inspection_cost_available"] is not False
        or scenario["measured_missed_event_cost_available"] is not False
    ):
        raise ValueError("This proposal is retrospective and lacks operating-cost evidence")
    k = max(1, math.ceil(n * frac))
    if scenario["inspect_slots_for_5046_validation_vehicles"] != k:
        raise ValueError("Incorrect review workload size")
    key = f"{frac:.0%}"
    ranking_horizon = ranking["horizons"][str(horizon)]
    discrimination_horizon = discrimination["horizons"][str(horizon)]
    if (
        len(ranking_horizon["all_six_pairwise_candidate_contrasts"]) != 6
        or ranking_horizon["observed_event_count"] != discrimination_horizon["event_count"]
        or ranking_horizon["observed_event_count"] <= 0
        or set(ranking_horizon["candidate_point_metrics"]) != set(CANDIDATES)
        or set(discrimination_horizon["candidates"]) != set(CANDIDATES)
        or set(selection["exploratory_null_baseline_gates"]) != set(CANDIDATES)
    ):
        raise ValueError("Missing selected horizon or complete direct candidate comparison")
    if protocol["validation_acceptance"][
        "require_candidate_vs_foldfit_no_feature_both_interval_nll_and_multiclass_brier_upper_95_below_zero"
    ] is not True:
        raise ValueError("Cannot relax the previously declared no-feature probability gate")
    if protocol["validation_acceptance"]["probability_quality_gate_cannot_be_overridden_by_ranking"] is not True:
        raise ValueError("Ranking cannot override failed probability calibration")

    comparisons = {}
    eligible = []
    for name in CANDIDATES:
        g = selection["exploratory_null_baseline_gates"][name]
        if set(g["metrics"]) != {
            "interval_negative_log_likelihood", "multiclass_brier_score"
        }:
            raise ValueError("Both proper scoring rules are required")
        loss_checks = {}
        for loss, measurement in g["metrics"].items():
            ci = measurement["percentile_95_ci"]
            if not isinstance(ci, list) or len(ci) != 2:
                raise ValueError("Missing paired proper-loss percentile interval")
            lower = _finite_float(ci[0], "loss ci lower")
            upper = _finite_float(ci[1], "loss ci upper")
            point = _finite_float(
                measurement["point_estimate_candidate_minus_prevalence_only"],
                "loss point",
            )
            if lower > upper:
                raise ValueError("Unordered loss interval")
            passes = point < 0.0 and upper < 0.0
            if measurement["interval_strictly_favours_candidate"] is not passes:
                raise ValueError("Stored proper loss gate flag contradicts paired interval")
            loss_checks[loss] = {
                "candidate_minus_no_feature": point,
                "paired_95_interval": [lower, upper],
                "beats_no_feature_in_this_validation": passes,
            }
        qualifies_losses = all(x["beats_no_feature_in_this_validation"] for x in loss_checks.values())
        if g["passed_internal_gate"] is not qualifies_losses:
            raise ValueError("Stored joint null gate contradicts the two proper-loss metrics")

        d = discrimination_horizon["candidates"][name]
        ap = d["paired_minus_no_feature_reference"]["average_precision"]
        ap_ci = ap["percentile_95_ci"]
        ranking_evidence = (
            _finite_float(ap["point_delta_candidate_minus_prevalence_baseline"], "AP delta") > 0
            and _finite_float(ap_ci[0], "AP CI lower") > 0
        )
        if len(ap_ci) != 2 or _finite_float(ap_ci[0], "AP CI lower") > _finite_float(ap_ci[1], "AP CI upper"):
            raise ValueError("Invalid AP interval")
        point = ranking_horizon["candidate_point_metrics"][name]
        d_point = d["risk_ranking_metrics"]
        for statistic in ("roc_auc", "average_precision"):
            if not math.isclose(
                _finite_float(point[statistic], statistic),
                _finite_float(d_point[statistic], statistic),
                rel_tol=0.0, abs_tol=1e-10,
            ):
                raise ValueError("Candidate discrimination disagrees across validation reports")
        top = point["top_k_ranking"][key]
        if (
            top["vehicles"] != k
            or top["observed_events_in_top_k"] < 0
            or top["observed_events_in_top_k"] > ranking_horizon["observed_event_count"]
        ):
            raise ValueError("Invalid review capacity / captured-event metric")
        if qualifies_losses and ranking_evidence:
            eligible.append(name)
        comparisons[name] = {
            "null_probability_skill": loss_checks,
            "joint_nll_brier_gate_passed": qualifies_losses,
            "exploratory_ap_delta_vs_no_feature": {
                "point": float(ap["point_delta_candidate_minus_prevalence_baseline"]),
                "paired_95_interval": list(ap_ci),
                "positive_conditional_interval": ranking_evidence,
            },
            "observed_selected_horizon_roc_auc": float(point["roc_auc"]),
            "observed_selected_horizon_ap": float(point["average_precision"]),
            "review_capacity_vehicles": int(k),
            "observed_events_in_review_capacity": int(top["observed_events_in_top_k"]),
            "observed_events_total_at_horizon": int(ranking_horizon["observed_event_count"]),
            "observed_recall_at_capacity": float(top["event_recall_at_k"]),
        }

    reported_eligible = selection["validation_ranked_candidates_clearing_null_gate"]
    if set(reported_eligible) != {
        name for name, row in comparisons.items() if row["joint_nll_brier_gate_passed"]
    }:
        raise ValueError("Ranked list differs from independently checked proper-loss gates")

    approvals = protocol["approvals"]
    barriers = []
    if not eligible:
        barriers.append("NO_CANDIDATE_BEATS_FOLD_FIT_PREVALENCE_ON_BOTH_NLL_AND_BRIER")
    if (
        scenario["operational_horizon_approved"] is not True
        or scenario["operational_capacity_approved"] is not True
    ):
        barriers.append("HORIZON_AND_5_PERCENT_CAPACITY_ARE_POST_HOC_ACADEMIC_NOT_OPERATIONALLY_APPROVED")
    if (
        approvals["scientific_collaborator_review"] != "APPROVED"
        or approvals["operational_horizon_and_capacity_signoff"] != "APPROVED"
    ):
        barriers.append("MISSING_INDEPENDENT_SCIENTIFIC_AND_OPERATIONAL_SIGNOFF")
    if (
        approvals["trained_model_and_calibrator_selection"] != "APPROVED"
        or approvals["immutable_calibration_parameter_manifest"] != "FROZEN_AND_VERIFIED"
    ):
        barriers.append("NO_VERIFIED_IMMUTABLE_MODEL_OR_CALIBRATOR_FREEZE")
    if (
        approvals["independent_test_evaluator_code_review"] != "APPROVED"
        or approvals["single_use_test_execution_lock_verified"] is not True
        or approvals["official_test_release"] != "APPROVED"
    ):
        barriers.append("NO_APPROVED_SINGLE_USE_FINAL_TEST_EVALUATOR")

    # Deliberate hard separation: this script does not contain test-data
    # loading/evaluation or artifact-freeze code, even if approvals later
    # change. The independent final evaluator is a different reviewed task.
    return {
        "status": (
            "BLOCKED_NO_CANDIDATE_PASSES_PROPER_LOSS_GATE"
            if not eligible
            else "BLOCKED_PENDING_APPROVAL_AND_INDEPENDENT_RELEASE_EVALUATOR"
        ),
        "scenario": {
            "horizon_anonymized_steps": horizon,
            "review_fraction": frac,
            "review_vehicles": k,
            "scientific_classification": "EXPLORATORY_POST_HOC_NOT_APPROVED_OPERATING_POLICY",
            "capacity_costs_observed": False,
        },
        "candidate_evidence": comparisons,
        "candidates_clearing_exploratory_joint_gate": eligible,
        "blockers": barriers,
        "freeze": {
            "authorized": False, "performed": False, "model_chosen": None,
            "calibrator_parameters_written": False,
        },
        "official_test": {
            "publisher_v2_lists_test_labels": protocol["protected_test"]["label_file_listed_by_publisher_v2"],
            "local_test_labels_verified": False,
            "authorized": False, "read": False, "executed": False,
            "single_use_evaluator_available_in_this_workflow": False,
        },
        "integration": {
            "three_source_catalog": "PREVIOUS_OWNER_VERIFICATION_RECORDED; NOT_REEXECUTED",
            "ai4i": "SEPARATE_MODEL_AND_FROZEN_TEST_ACCESS_POLICY",
            "scania": "VALIDATION_ONLY_WITH_UNPASSED_PROPER_LOSS_GATE",
            "vision": "SYNTHETIC_REFERENCE_EXPLORATORY_SCOPE_ONLY",
            "rag": "SOFTWARE_PRESENT; REAL_APPROVED_CORPUS_NOT_VERIFIED",
            "decision_support": "NOT_IMPLEMENTED",
            "dashboard": "NOT_IMPLEMENTED",
            "cross_source_machine_identity": "NOT_ESTABLISHED",
            "end_to_end_integrated": False,
        },
    }


def run(args):
    protocol_path = ROOT / "configs/scania_one_shot_acceptance_proposal_v1.json"
    raw_protocol = protocol_path.read_bytes()
    protocol = json.loads(raw_protocol)
    reports = {}
    file_audit = {}
    for key in ("selection", "ranking", "discrimination"):
        reports[key], file_audit[key] = _read_report(
            getattr(args, key), REQUIRED_FILES[key]
        )
    evaluation = evaluate(
        reports["selection"], reports["ranking"],
        reports["discrimination"], protocol,
    )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    result = {
        "schema": "scania-one-shot-validation-release-gates-v1",
        "created_utc": stamp,
        "validation_report_sha256": file_audit,
        "proposed_protocol_sha256": hashlib.sha256(raw_protocol).hexdigest(),
        **evaluation,
        "safety": {
            "authoritative_provenance_reconciled": True,
            "only_three_allowed_aggregate_validation_reports_read": True,
            "no_original_sensor_csv_read": True,
            "no_protected_test_file_opened": True,
            "no_retraining": True,
            "no_auto_freeze_or_test_in_this_program": True,
            "synthetic_experimental_records_created": False,
        },
    }
    output_root = Path(args.output_root).expanduser().resolve()
    try:
        rel = output_root.relative_to(DATA_ROOT.resolve())
        if not rel.parts:
            raise ValueError("Output root cannot be data/processed itself")
        subprocess.run(
            ["git", "check-ignore", "-q", "--", output_root.relative_to(ROOT).as_posix()],
            cwd=ROOT, check=True,
        )
    except (ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit("Output must be in an ignored data/processed subdirectory") from exc
    directory = output_root / stamp
    directory.mkdir(parents=True, exist_ok=False)
    path = directory / "scania_release_gates_report.json"
    path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("SCANIA_ONE_SHOT_GATE_REPORT", path, flush=True)
    print("SCIENTIFIC_RELEASE_STATUS", result["status"], flush=True)
    print("HORIZON", result["scenario"]["horizon_anonymized_steps"],
          "CAPACITY_VEHICLES", result["scenario"]["review_vehicles"], flush=True)
    print("CANDIDATES_CLEARING_PROPER_LOSS_AND_RANK_GATE",
          len(result["candidates_clearing_exploratory_joint_gate"]), flush=True)
    for blocker in result["blockers"]:
        print("BLOCKER", blocker, flush=True)
    print("OFFICIAL_TEST_UNOPENED", True, flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--selection", default=str(
            DATA_ROOT / "scania_release_readiness_v1" /
            "20261216T111947471097Z" / "scania_pretest_selection_report.json"
        ),
    )
    parser.add_argument(
        "--ranking", default=str(
            DATA_ROOT / "scania_paired_ranking_capacity_v1" /
            "20261216T114200327537Z" / "paired_ranking_capacity_report.json"
        ),
    )
    parser.add_argument(
        "--discrimination", default=str(
            DATA_ROOT / "scania_discrimination_audit_v1" /
            "20261216T112744663674Z" / "discrimination_audit_report.json"
        ),
    )
    parser.add_argument(
        "--output-root", default=str(
            DATA_ROOT / "scania_one_shot_release_gates_v1"
        ),
    )
    run(parser.parse_args())


if __name__ == "__main__":
    main()
