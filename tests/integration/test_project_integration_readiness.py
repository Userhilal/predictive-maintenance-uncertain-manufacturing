"""Public tests of read-only integration and scientific acceptance safeguards."""
import json
from pathlib import Path

import pytest

from scripts.project_integration_readiness import (
    POLICY,
    ROOT,
    _source,
    assess_repository,
    validate_pending_protocol,
)


def test_live_repo_audit_does_not_claim_deployment_or_test_release():
    report = assess_repository(ROOT)
    assert report["status"] == "RESEARCH_PROTOTYPE_INTEGRATED_NOT_APPROVED_FOR_OPERATION"
    assert report["scientific_acceptance"]["approval_status"] == "DRAFT_NOT_APPROVED"
    assert report["scientific_acceptance"]["official_test_evaluation_allowed"] is False
    assert report["scania_official_test_opened"] is False
    assert report["all_three_datasets_represent_same_physical_machine"] is False
    assert report["operational_maintenance_application_ready"] is False
    assert all(report["evidence_boundaries"].values())


def test_live_repo_audit_repeats_recorded_results_without_failures():
    recorded = assess_repository(ROOT)["recorded_acceptance"]
    assert recorded["PASSED"] and "FAILED" not in recorded


def copy_sources(folder, change=None):
    for path in assess_repository(ROOT)["source_file_sha256"]:
        text = (ROOT / path).read_text(encoding="utf-8")
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(change(path, text) if change else text, encoding="utf-8")
    return folder


@pytest.mark.parametrize("path, before, after, message", [
    ("Three_Source_Integration/verify_integration.py", "'supervised_multimodal_ready': False",
     "'supervised_multimodal_ready': True", "sources_stay_independent"),
    ("docs/modeling/scania_holdout_evaluation.json", '"official_test_opened": false', '"official_test_opened": true', "protected"),
    ("configs/model_registry.json", None, None, "another package"),
])
def test_a_changed_boundary_stops_the_audit(tmp_path, path, before, after, message):
    def change(name, text):
        if name != path:
            return text
        if before is None:
            registry = json.loads(text)
            registry["models"]["scania_c1"]["sha256"] = "0" * 64
            return json.dumps(registry)
        assert before in text
        return text.replace(before, after)
    with pytest.raises(ValueError, match=message):
        assess_repository(copy_sources(tmp_path, change))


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
    "C:/private.txt",
    "C:private.txt",
    "scripts\\..\\data\\raw\\test.csv",
])
def test_allowlist_reader_blocks_private_data_and_path_traversal(unsafe):
    with pytest.raises(ValueError, match="Unsafe"):
        _source(ROOT, unsafe)


def test_allowlist_reader_rejects_symlink_and_missing_file(tmp_path, monkeypatch):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "link.txt").write_text("x", encoding="utf-8")
    assert _source(tmp_path, "a/link.txt")[0] == "x"
    # Windows needs a special right to create links, so the reported file type is replaced instead.
    for linked in ("link.txt", "a"):
        with monkeypatch.context() as patch:
            patch.setattr(Path, "is_symlink", lambda item, linked=linked: item.name == linked)
            with pytest.raises(ValueError, match="Symlink"):
                _source(tmp_path, "a/link.txt")
    with pytest.raises(FileNotFoundError, match="Missing"):
        _source(tmp_path, "nonexistent.py")
