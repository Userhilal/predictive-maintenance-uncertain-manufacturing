"""Software contract tests. Fixture scores are never scientific results."""
import csv

import pytest

from src.integration.evidence import AI4I_FIELDS, PHOTO_INDEX, Evidence


RECORD = dict.fromkeys(AI4I_FIELDS, 1.0) | {"product_type": "L"}


class FixturePredictor:
    def __init__(self, signal, warnings):
        self.signal = signal
        self.warnings = warnings

    def predict(self, record):
        assert record == RECORD
        return {
            "status": "FROZEN_ACADEMIC_INFERENCE_COMPONENT_TEST_PENDING",
            "selective_decision": self.signal,
            "support_warnings": self.warnings,
        }


def test_default_release_states():
    statuses = Evidence().status()
    assert statuses["ai4i"]["status"] == "MODEL_PACKAGE_UNAVAILABLE"
    assert statuses["ai4i"]["five_mode_status"] == "NO_VERIFIED_MODE_CLASSIFIER"
    assert statuses["scania"]["release_check"] == {"passing_candidates": 0, "compared_candidates": 4}
    assert statuses["scania"]["protected_test"] == "UNOPENED_FOR_MODEL_EVALUATION"
    assert statuses["rag"]["status"] == "DOCUMENT_INDEX_UNAVAILABLE"
    assert statuses["scania"]["training_audit"]["horizons"][-1]["unknown"] == 5007
    assert statuses["rag"]["citations"] == []
    assert statuses["decision_support"]["operational_action_authorized"] is False


@pytest.mark.parametrize("context", ["scania:truck-27", "vision:reference", "machine-1", "ai4i:"])
def test_rejects_unqualified_or_foreign_context(context):
    with pytest.raises(ValueError, match="Identifiant du cas"):
        Evidence().predict_ai4i({"context_id": context, "record": RECORD})


def test_rejects_outcome_and_cross_source_fields():
    for field in ("TWF", "machine_id", "vehicle_id"):
        with pytest.raises(ValueError, match="physiques AI4I"):
            Evidence().predict_ai4i({"context_id": "ai4i:case", "record": RECORD | {field: True}})


def test_unavailable_model_returns_no_prediction():
    result = Evidence().predict_ai4i({"context_id": "ai4i:case", "record": RECORD})
    assert result == {"source": "AI4I", "context_id": "ai4i:case", "status": "MODEL_PACKAGE_UNAVAILABLE"}


@pytest.mark.parametrize(("signal", "warnings", "expected"), [
    ("NORMAL", [], "NO_BENCHMARK_ALERT"),
    ("REVIEW", [], "REVIEW_REQUIRED"),
    ("ALERT", [], "REVIEW_REQUIRED"),
    ("NORMAL", ["torque_Nm"], "REVIEW_REQUIRED"),
])
def test_routes_frozen_output_to_review_without_action(signal, warnings, expected):
    evidence = Evidence(FixturePredictor(signal, warnings), ai4i_integrity_sha256="0" * 64)
    result = evidence.predict_ai4i({"context_id": "ai4i:case", "record": RECORD})
    assert result["context_id"] == "ai4i:case"
    assert result["provenance"]["integrity_sha256"] == "0" * 64
    assert result["review"]["status"] == expected
    assert result["review"]["reasons"]
    assert result["review"]["human_review_required_for_action"] is True
    assert result["review"]["operational_action_authorized"] is False


def test_original_photo_reference_is_metadata_only():
    with PHOTO_INDEX.open(encoding="utf-8-sig", newline="") as stream:
        first = next(csv.DictReader(stream))
    evidence = Evidence()
    result = evidence.visual_reference(first["image_id"])
    assert result["original_reference"] == first["canonical_original_reference"]
    assert result["reuse_rights"] == "UNVERIFIED"
    assert result["verified_failure_label"] == "UNKNOWN"
    assert result["image_bytes_available"] is False
    assert result["rag_index_allowed"] is False
    assert evidence.visual_reference("0" * 64)["status"] == "REFERENCE_NOT_FOUND"
    with pytest.raises(ValueError, match="SHA-256"):
        evidence.visual_reference("../data")


def test_catalog_search_excludes_quarantined_entries():
    evidence = Evidence()
    found = evidence.find_visual_references("Wear")
    assert found["total"] >= len(found["references"]) > 0
    assert len(found["references"]) <= 20
    for document in found["references"]:
        detail = evidence.visual_reference(document["image_id"])
        assert detail["review_disposition"] == "RETAIN_FOR_EXPLORATORY_REFERENCE"
        assert detail["image_bytes_available"] is False
