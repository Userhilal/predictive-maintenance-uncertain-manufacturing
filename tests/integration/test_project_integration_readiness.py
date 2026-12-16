"""Public tests of read-only integration and scientific acceptance safeguards."""
import json

import pytest

from scripts.project_integration_readiness import (
    POLICY,
    ROOT,
    _only_placeholder_sources,
    _source,
    assess_repository,
    validate_pending_protocol,
)


def test_live_repo_audit_does_not_claim_deployment_or_test_release():
    report = assess_repository(ROOT)
    assert report["status"] == "INTEGRATED_RELEASE_BLOCKED_REQUIRE_EVIDENCE_AND_OWNER_REVIEW"
    assert report["official_safety"]["scania_model_frozen"] is False
    assert report["official_safety"]["scania_official_test_evaluation_allowed"] is False
    assert report["all_three_datasets_represent_same_physical_machine"] is False
    assert report["operational_maintenance_application_ready"] is False
    assert report["acceptance"]["approval_status"] == "DRAFT_NOT_APPROVED"


def test_independent_catalog_cannot_be_misrepresented_as_machine_join():
    report = assess_repository(ROOT)
    catalog = report["components"]["three_source_catalog"]
    assert "INDEPENDENT_EVIDENCE" not in catalog["status"] or (
        catalog["machine_level_link_verified"] is False
    )
    assert catalog["machine_level_link_verified"] is False
    assert catalog["realtime_unified_model_claim"] is False


def test_scientific_negative_control_remains_explicit():
    report = assess_repository(ROOT)
    assert (
        report["components"]["scania"]["joint_nll_and_brier_over_null_gate"]
        == "FAILED_0_OF_4"
    )
    assert report["components"]["scania"]["physical_remaining_useful_life_verified"] is False


def test_unapproved_vision_and_rag_corpus_remain_blocked():
    report = assess_repository(ROOT)
    assert report["components"]["vision"]["image_rights_for_rag_approved"] is False
    assert report["components"]["rag"]["real_document_retrieval_benchmark_verified"] is False


def test_integration_unit_tests_do_not_count_as_end_to_end_acceptance():
    report = assess_repository(ROOT)
    assert report["components"]["end_to_end"]["full_local_system_evidence_verified"] is False
    assert report["components"]["end_to_end"]["test_source_detected"] is False


def test_draft_acceptance_config_requires_null_decisions():
    text, digest = _source(ROOT, POLICY)
    assert len(digest) == 64
    config = json.loads(text)
    result = validate_pending_protocol(config)
    assert len(result["unresolved_decisions"]) == 9
    assert result["freeze_authorized"] is False
    assert result["official_test_evaluation_allowed"] is False

    modified = json.loads(text)
    modified["unresolved_decisions"]["primary_horizon"] = 24
    with pytest.raises(ValueError, match="draft cannot"):
        validate_pending_protocol(modified)

    modified = json.loads(text)
    modified["official_test_evaluation_allowed"] = True
    with pytest.raises(ValueError, match="draft cannot"):
        validate_pending_protocol(modified)


def test_missing_acceptance_fields_cannot_silently_authorize():
    text, _ = _source(ROOT, POLICY)
    policy = json.loads(text)
    del policy["unresolved_decisions"]["signed_freeze_sha256"]
    with pytest.raises(ValueError, match="draft cannot"):
        validate_pending_protocol(policy)
    with pytest.raises(ValueError, match="schema"):
        validate_pending_protocol({"schema": "unapproved"})


@pytest.mark.parametrize("unsafe", [
    "../data/processed/secret.json",
    "data/raw/test_labels.csv",
    "reports/private.csv",
    "scripts/../data/raw/test.csv",
    "/tmp/private.txt",
])
def test_allowlist_reader_blocks_private_data_and_path_traversal(unsafe):
    with pytest.raises(ValueError, match="Unsafe"):
        _source(ROOT, unsafe)


def test_allowlist_reader_rejects_symlink_and_missing_file(tmp_path):
    (tmp_path / "target.txt").write_text("trusted", encoding="utf-8")
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "link.txt").symlink_to(tmp_path / "target.txt")
    with pytest.raises(ValueError, match="Symlink"):
        _source(tmp_path, "a/link.txt")
    with pytest.raises(FileNotFoundError, match="Missing"):
        _source(tmp_path, "nonexistent.py")


def test_readme_and_placeholder_are_not_application_code(tmp_path):
    for directory in ("dashboard", "src/decision_support"):
        folder = tmp_path / directory
        folder.mkdir(parents=True)
        (folder / "README.md").write_text("Planned feature", encoding="utf-8")
        (folder / ".gitkeep").write_text("", encoding="utf-8")
        assert _only_placeholder_sources(tmp_path, directory) is True
        (folder / "app.py").write_text("x = 1\n", encoding="utf-8")
        assert _only_placeholder_sources(tmp_path, directory) is False
