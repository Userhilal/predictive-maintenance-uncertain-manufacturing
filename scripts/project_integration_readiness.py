"""Read-only, source-grounded integration readiness inventory.

This is NOT an end-to-end test and cannot approve a model, RAG corpus, image
rights, dashboard, decision-support policy, or SCANIA/AI4I official test.
It inspects a small allowlisted set of repository source files only. It never
opens raw datasets, local model artifacts, protected test files or documents.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY = "configs/scania_scientific_acceptance_v1.json"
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


def _source(root: Path, path: str) -> tuple[str, str]:
    """Read only an allowlisted relative code/document file inside this repo."""
    candidate = Path(path)
    if (
        candidate.is_absolute() or not candidate.parts or
        any(x in (".", "..") for x in candidate.parts) or
        any(x in ("data", "reports") for x in candidate.parts)
    ):
        raise ValueError("Unsafe project source path")
    target = root / candidate
    if any(p.is_symlink() for p in (root, *list(target.parents)[:-1], target)):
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


def _only_placeholder_sources(root: Path, directory: str) -> bool:
    """Local implementation files, not README and git placeholders."""
    folder = root / directory
    if not folder.is_dir() or folder.is_symlink():
        return True
    executable = (".py", ".js", ".jsx", ".ts", ".tsx", ".html", ".vue", ".svelte")
    for p in folder.iterdir():
        if p.is_symlink():
            raise ValueError(f"Symlink in unimplemented module: {directory}")
        if p.is_file() and p.suffix.lower() in executable:
            return False
    return True


def assess_repository(root: Path = ROOT) -> dict:
    root = Path(root).resolve()
    expected = {
        "three_source_catalog": (
            "Three_Source_Integration/build_integration.py",
            "Three_Source_Integration/verify_integration.py",
            "docs/datasets/three-source-integration.md",
        ),
        "ai4i": (
            "src/prediction/ai4i/inference.py",
            "freezes/ai4i/ai4i-rf-sigmoid-v1.0.0.json",
            "docs/modeling/ai4i_step513_task_g1_release.md",
        ),
        "scania": (
            "scripts/scania_release_readiness.py",
            "scripts/scania_discrimination_audit.py",
            "scripts/scania_paired_ranking_capacity.py",
            "docs/modeling/scania_paired_ranking_capacity.md",
        ),
        "vision": (
            "src/prediction/vision/inference.py",
            "vision_env/integration_checks.py",
            "docs/modeling/vision_v1_v8.md",
        ),
        "rag": (
            "src/rag/ingest.py",
            "src/rag/index.py",
            "src/rag/pipeline.py",
            "src/rag/visual_gate.py",
            "docs/rag/README.md",
        ),
    }
    hashes = {}
    sources = {}
    for component, paths in expected.items():
        loaded = {}
        for path in paths:
            txt, checksum = _source(root, path)
            loaded[path] = txt
            hashes[path] = checksum
        sources[component] = loaded

    catalog = sources["three_source_catalog"]
    vision = sources["vision"]
    rag = sources["rag"]
    scania = sources["scania"]
    assert_checks = {
        "catalog_requires_independent_evidence": (
            "'supervised_multimodal_ready': False" in
            catalog["Three_Source_Integration/verify_integration.py"]
            and "'verified_timeseries_photo_pairs': 0" in
            catalog["Three_Source_Integration/verify_integration.py"]
        ),
        "catalog_owner_local_verification_documented": (
            "THREE_SOURCE_CATALOG_VERIFIED_INDEPENDENT_EVIDENCE_ONLY" in
            catalog["docs/datasets/three-source-integration.md"]
        ),
        "vision_fixture_scope_only": (
            "SYNTHETIC_BANK_ONLY" in vision["src/prediction/vision/inference.py"]
            and "rag_index_allowed=False" in vision["src/prediction/vision/inference.py"]
            and "rights=\"UNVERIFIED\"" in vision["src/prediction/vision/inference.py"]
        ),
        "rag_rights_gate_present": (
            "rights_status" in rag["src/rag/ingest.py"]
            and "validate_visual_evidence_contract" in rag["src/rag/visual_gate.py"]
            and "No authentic approved technical/company corpus" in rag["docs/rag/README.md"]
        ),
        "scania_no_feature_skill_failure_retained": (
            "NO_CANDIDATE_BEATS_NULL_ON_BOTH_LOSSES" in
            scania["scripts/scania_release_readiness.py"]
            and "0/4" in scania["docs/modeling/scania_paired_ranking_capacity.md"]
        ),
    }
    if not all(assert_checks.values()):
        raise ValueError("Required data provenance or evidence boundaries changed; review source")

    policy_text, policy_hash = _source(root, POLICY)
    policy = validate_pending_protocol(json.loads(policy_text))
    hashes[POLICY] = policy_hash
    dashboard_placeholder = _only_placeholder_sources(root, "dashboard")
    decision_placeholder = _only_placeholder_sources(root, "src/decision_support")
    integration_test_dir = root / "tests/integration"
    end_to_end_implemented = (
        integration_test_dir.is_dir()
        and any(x.name.startswith(("test_e2e_", "test_end_to_end_")) and x.suffix == ".py"
                for x in integration_test_dir.iterdir() if x.is_file())
    )
    components = {
        "three_source_catalog": {
            "status": "OWNER_LOCAL_CATALOG_VERIFICATION_DOCUMENTED_NOT_SHARED_MACHINE_JOIN",
            "evidence_type": "source and previously documented owner-local verification",
            "machine_level_link_verified": False,
            "realtime_unified_model_claim": False,
        },
        "ai4i": {
            "status": "INFERENCE_COMPONENT_PRESENT_NO_CROSS_SOURCE_E2E_VERIFICATION",
            "evidence_type": "source and AI4I academic release documentation",
            "same_machine_as_scania_or_images": False,
        },
        "scania": {
            "status": "VALIDATION_RANKING_SIGNAL_FINAL_MODEL_SELECTION_BLOCKED",
            "evidence_type": "source and owner-local validation result documented in PR #91",
            "joint_nll_and_brier_over_null_gate": "FAILED_0_OF_4",
            "physical_remaining_useful_life_verified": False,
        },
        "vision": {
            "status": "FIXTURE_SCOPE_TECHNICAL_REFERENCE_ONLY",
            "evidence_type": "source and technical-demo protocol, not real defect model",
            "real_kaggle_image_defect_validation": False,
            "image_rights_for_rag_approved": False,
        },
        "rag": {
            "status": "RIGHTS_GATED_LEXICAL_SOFTWARE_ONLY_APPROVED_CORPUS_MISSING",
            "evidence_type": "source and documented blocked-corpus protocol",
            "real_document_retrieval_benchmark_verified": False,
        },
        "decision_support": {
            "status": (
                "NOT_IMPLEMENTED_IN_CURRENT_REPO" if decision_placeholder
                else "SOURCE_PRESENT_RUNTIME_E2E_NOT_VERIFIED"
            ),
            "implementation_detected_by_source_file": not decision_placeholder,
            "real_operating_cost_data_verified": False,
        },
        "dashboard": {
            "status": (
                "README_ONLY_NOT_IMPLEMENTED" if dashboard_placeholder
                else "SOURCE_PRESENT_RUNTIME_E2E_NOT_VERIFIED"
            ),
            "implementation_detected_by_source_file": not dashboard_placeholder,
            "live_integration_verified": False,
        },
        "end_to_end": {
            "status": (
                "INTEGRATION_TEST_SOURCE_PRESENT_BUT_NOT_EXECUTED"
                if end_to_end_implemented else "NO_UNIFIED_END_TO_END_TESTS_FOUND"
            ),
            "test_source_detected": bool(end_to_end_implemented),
            "full_local_system_evidence_verified": False,
        },
    }
    return {
        "schema": "project-integration-readiness-v1",
        "status": "INTEGRATED_RELEASE_BLOCKED_REQUIRE_EVIDENCE_AND_OWNER_REVIEW",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_scope": "allowlisted repository code/documentation ONLY; no raw data, artifacts or official test accessed",
        "source_file_sha256": dict(sorted(hashes.items())),
        "source_contract_guards": assert_checks,
        "acceptance": policy,
        "components": components,
        "all_three_datasets_represent_same_physical_machine": False,
        "operational_maintenance_application_ready": False,
        "official_safety": {
            "scania_model_frozen": False,
            "scania_official_test_evaluation_allowed": False,
            "ai4i_official_test_release_proved_by_this_audit": False,
            "automated_release_or_deployment": False,
            "note": (
                "Independent source catalog has previously inspected SCANIA test-split "
                "metadata for provenance. This is not a survival-model official-test "
                "evaluation; this script opens neither partition."
            ),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", default=str(
        ROOT / "data/processed/project_integration_readiness_v1"))
    args = parser.parse_args()
    report = assess_repository(ROOT)
    output_root = Path(args.output_root).expanduser().resolve()
    try:
        rel = output_root.relative_to(ROOT)
        if not rel.as_posix().startswith("data/processed/"):
            raise ValueError("Output must be under ignored data/processed/")
        subprocess.run(
            ["git", "check-ignore", "-q", "--", rel.as_posix()],
            cwd=ROOT, check=True,
        )
    except (ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit("Output must be a Git-ignored project data/processed/ path") from exc
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    directory = output_root / stamp
    directory.mkdir(parents=True, exist_ok=False)
    path = directory / "integration_readiness_report.json"
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("PROJECT_INTEGRATION_READINESS_REPORT", path, flush=True)
    print("STATUS", report["status"], flush=True)
    for key, item in report["components"].items():
        print("COMPONENT", key, item["status"], flush=True)
    print("OFFICIAL_TEST", "BLOCKED", flush=True)


if __name__ == "__main__":
    main()
