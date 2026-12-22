"""Read-only audit of what the repository proves about the integrated project.

It reads tracked code, documents and recorded results only. It never opens raw data, model packages
or a protected test file, and it cannot approve a model, an official test, picture rights or a release.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath

ROOT = Path(__file__).resolve().parents[1]
POLICY = "configs/scania_scientific_acceptance_v1.json"
OUTPUT = ROOT / "data/processed/project_integration_readiness_v1"
PENDING = (
    "primary_horizon",
    "approved_inspection_capacity",
    "approved_operational_objective",
    "real_cost_evidence_reference",
    "collaborator_review_reference",
    "selected_model_version",
    "selected_calibrator_version",
    "signed_freeze_sha256",
    "single_use_official_test_evaluator_reference",
)
# Statements that must stay true, each with the file that carries it.
GUARDS = {
    "sources_stay_independent": ("Three_Source_Integration/verify_integration.py",
                                 ("'supervised_multimodal_ready': False", "'verified_timeseries_photo_pairs': 0")),
    "catalog_verification_is_recorded": ("docs/datasets/three-source-integration.md",
                                         ("THREE_SOURCE_CATALOG_VERIFIED_INDEPENDENT_EVIDENCE_ONLY",)),
    "picture_index_stays_closed": ("src/prediction/vision/inference.py",
                                   ("SYNTHETIC_BANK_ONLY", "rag_index_allowed=False", 'rights="UNVERIFIED"')),
    "documents_need_approved_rights": ("src/rag/ingest.py", ("rights_status",)),
    "pictures_are_rejected_by_the_index": ("src/rag/visual_gate.py", ("validate_visual_evidence_contract",)),
    "scania_probability_gate_failure_is_kept": ("scripts/scania_release_readiness.py",
                                                ("NO_CANDIDATE_BEATS_NULL_ON_BOTH_LOSSES",)),
}


def _source(root: Path, path: str) -> tuple[str, str]:
    """Read one tracked code, configuration or document file. Windows treats "/tmp" as relative, so both styles are checked."""
    parts = PureWindowsPath(path).parts
    if (
        not parts or PurePosixPath(path).is_absolute() or PureWindowsPath(path).anchor
        or any(part in (".", "..") for part in parts) or any(part in ("data", "reports") for part in parts)
    ):
        raise ValueError("Unsafe project source path")
    target = root / path
    if any(item.is_symlink() for item in (target, *target.parents[:len(parts)])):
        raise ValueError("Symlink in source path")
    if not target.is_file():
        raise FileNotFoundError(f"Missing required tracked source: {path}")
    if target.stat().st_size > 300_000:
        raise ValueError(f"Unexpectedly large source file: {path}")
    contents = target.read_bytes()
    return contents.decode("utf-8-sig"), hashlib.sha256(contents).hexdigest()


def validate_pending_protocol(policy: object) -> dict:
    """A draft policy is never permission to unlock official test access."""
    if not isinstance(policy, dict) or policy.get("schema") != "scania-acceptance-protocol-v1":
        raise ValueError("Wrong scientific acceptance policy schema")
    if (
        policy.get("approval_status") != "DRAFT_NOT_APPROVED"
        or policy.get("official_test_evaluation_allowed") is not False
        or policy.get("freeze_authorized") is not False
        or set(policy.get("unresolved_decisions", {})) != set(PENDING)
        or any(value is not None for value in policy["unresolved_decisions"].values())
    ):
        raise ValueError(
            "The draft cannot be used as authorization. A separately reviewed, "
            "versioned acceptance and single-use test release process is required."
        )
    return {
        "protocol": policy["schema"],
        "approval_status": "DRAFT_NOT_APPROVED",
        "freeze_authorized": False,
        "official_test_evaluation_allowed": False,
        "unresolved_decisions": list(PENDING),
    }


def assess_repository(root: Path = ROOT) -> dict:
    root, hashes = Path(root).resolve(), {}

    def read(path):
        text, hashes[path] = _source(root, path)
        return text

    guards = {name: all(phrase in read(path) for phrase in phrases) for name, (path, phrases) in GUARDS.items()}
    if not all(guards.values()):
        raise ValueError("An evidence boundary changed, review: " + ", ".join(k for k, ok in guards.items() if not ok))
    policy = validate_pending_protocol(json.loads(read(POLICY)))
    registered = json.loads(read("configs/model_registry.json"))["models"]
    fleet = json.loads(read("docs/modeling/scania_holdout_evaluation.json"))
    acceptance = json.loads(read("docs/acceptance/platform_acceptance.json"))
    if fleet["official_test_opened"] or fleet["official_validation_opened"]:
        raise ValueError("The recorded fleet evaluation opened a protected SCANIA part")
    if fleet["c1_package_sha256"] != registered["scania_c1"]["sha256"]:
        raise ValueError("The recorded fleet evaluation describes another package")
    outcomes = [row["status"] for row in acceptance["scenarios"]]
    return {
        "schema": "project-integration-readiness-v2",
        "status": "RESEARCH_PROTOTYPE_INTEGRATED_NOT_APPROVED_FOR_OPERATION",
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_scope": "Tracked code, documents and recorded results only",
        "source_file_sha256": dict(sorted(hashes.items())),
        "evidence_boundaries": guards,
        "scientific_acceptance": policy,
        "registered_models": {name: row["sha256"] for name, row in registered.items()},
        "recorded_acceptance": {"created_utc": acceptance["created_utc"]} | {
            status: outcomes.count(status) for status in sorted(set(outcomes))},
        "all_three_datasets_represent_same_physical_machine": False,
        "operational_maintenance_application_ready": False,
        "scania_official_test_opened": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    report = assess_repository()
    directory = OUTPUT / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    directory.mkdir(parents=True)
    path = directory / "integration_readiness_report.json"
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({key: report[key] for key in (
        "status", "evidence_boundaries", "registered_models", "recorded_acceptance", "scania_official_test_opened")}, indent=1))
    print("Report:", path)


if __name__ == "__main__":
    main()
