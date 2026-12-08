"""Read-only Step 5.1.1 reproducibility and acceptance preflight.

Default mode verifies committed configuration and historical evidence only.
--full-audit additionally checks existing ORIGINAL local AI4I files, including
a read-only protected-Test integrity audit. It never trains or predicts.
Produces JSON to stdout and does not write to any repository path.
"""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import platform
import sys
from pathlib import Path

from src.prediction.ai4i.baseline_config import (
    load_baseline_config, validate_baseline_configuration, BASELINE_CONFIG_PATH, EXPECTED_BASELINE_CONFIG_SHA256, canonical_baseline_config_sha256,
)
from src.prediction.ai4i.evaluation_protocol import evaluation_protocol_summary
from src.prediction.ai4i.feature_contract import (
    PROJECT_ROOT, CONTRACT_VERSION, FEATURE_COLUMNS,
    EXPECTED_SPLIT_COUNTS, sha256_file,
)
from src.prediction.ai4i.imbalance_strategy import load_imbalance_config
from src.prediction.ai4i.access_policy import load_access_policy
from src.prediction.ai4i.validation import validate_all_ai4i_data

EXPECTED_REPORT_STATUSES = {
    "model_input_validation.json": "AI4I_MODEL_INPUT_PIPELINE_TECHNICALLY_VALIDATED",
    "imbalance_strategy_report.json": "AI4I_IMBALANCE_STRATEGY_TECHNICALLY_VALIDATED",
    "baseline_configuration_report.json": "AI4I_BASELINE_CONFIGURATION_TECHNICALLY_VALIDATED",
}


def preflight(full_audit: bool = False) -> dict:
    """Produce an actual read-only summary with explicit pending local checks."""
    checks: dict[str, object] = {}
    errors: list[str] = []
    status = "PASS_PROTOCOL_ONLY_LOCAL_DATA_PENDING"
    report_paths = PROJECT_ROOT / "reports" / "ai4i"

    def check(name: str, action) -> None:
        try:
            checks[name] = action()
        except Exception as exc:
            checks[name] = {"status": "FAIL", "error": f"{type(exc).__name__}: {exc}"}
            errors.append(name)

    check("evaluation_protocol", evaluation_protocol_summary)
    def validate_committed_baseline_metadata():
        data = json.loads(BASELINE_CONFIG_PATH.read_text(encoding="utf-8"))
        validate_baseline_configuration(data)
        return {
            "status": "PASS_METADATA_ONLY",
            "model_order": data["model_order"],
            "committed_file_sha256": sha256_file(BASELINE_CONFIG_PATH),
        }
    check("baseline_configuration", validate_committed_baseline_metadata)
    def verify_strict_fingerprint():
        canonical = canonical_baseline_config_sha256(BASELINE_CONFIG_PATH)
        if canonical != EXPECTED_BASELINE_CONFIG_SHA256:
            raise ValueError("Canonical SHA-256 differs from approved baseline config")
        load_baseline_config()
        return {
            "status": "PASS",
            "raw_file_sha256": sha256_file(BASELINE_CONFIG_PATH),
            "canonical_lf_sha256": canonical,
            "expected_canonical_sha256": EXPECTED_BASELINE_CONFIG_SHA256,
            "matches_expected": True,
            "line_ending_policy": "CRLF normalized to LF for fingerprint only",
            "source_modified": False,
        }
    check("strict_baseline_fingerprint", verify_strict_fingerprint)
    check("imbalance_configuration", load_imbalance_config)
    check("test_access_policy", load_access_policy)

    for filename, expected in EXPECTED_REPORT_STATUSES.items():
        def read_report(name=filename, status_expected=expected):
            path = report_paths / name
            evidence = json.loads(path.read_text(encoding="utf-8"))
            actual = evidence.get("status")
            if actual != status_expected:
                raise ValueError(f"{name}: expected {status_expected}, got {actual}")
            return {"status": "PASS", "historical_report": name,
                    "report_sha256": sha256_file(path),
                    "reported_status": actual,
                    "historical_only": True}
        check(f"historical_{filename}", read_report)

    check("model_config_only", lambda: {
        "status": "PASS_METADATA_ONLY",
        "candidate_names": list(json.loads(BASELINE_CONFIG_PATH.read_text(encoding="utf-8"))["model_order"]),
        "model_training_performed_by_preflight": False,
    })
    if full_audit:
        check("original_local_data_read_only_audit", validate_all_ai4i_data)
        status = "PASS_LOCAL_AUDIT_NO_FORMAL_SIGNOFF" if not errors else "FAIL"
    else:
        checks["original_local_data_read_only_audit"] = {
            "status": "PENDING_NOT_EXECUTED",
            "reason": "Run --full-audit on the owner machine with original Stage 5/6 artifacts",
        }
        if errors:
            status = "FAIL"

    return {
        "status": status,
        "step": "5.1.1",
        "python_runtime": platform.python_version(),
        "dependency_versions": {
            name: importlib.metadata.version(name)
            for name in ("numpy", "pandas", "scikit-learn", "pytest")
        },
        "feature_contract_version": CONTRACT_VERSION,
        "feature_names": list(FEATURE_COLUMNS),
        "expected_partition_counts": EXPECTED_SPLIT_COUNTS,
        "checks": checks,
        "failed_checks": errors,
        "model_training_performed": False,
        "model_evaluation_performed": False,
        "formal_signoff_granted": False,
        "step_5_1_2_training_authorized": False,
        "project_root": str(PROJECT_ROOT),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full-audit", action="store_true",
                        help="Read-only original-data and protected-Test integrity audit")
    args = parser.parse_args()
    try:
        result = preflight(full_audit=args.full_audit)
    except Exception as exc:
        result = {"status": "FAIL", "error": f"{type(exc).__name__}: {exc}"}
    print(json.dumps(result, indent=2, sort_keys=True, default=str))
    return 1 if result["status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
