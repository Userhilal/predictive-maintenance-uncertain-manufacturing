"""Independent source contracts for the local academic dashboard."""
import csv
import re
from pathlib import Path

from src.decision_support.review import review_ai4i

ROOT = Path(__file__).resolve().parents[2]
PHOTO_INDEX = ROOT / "AI4I_Kaggle_corrected/ai4i_kaggle_canonical_photo_index.csv"
CASE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
PHOTO_ID = re.compile(r"[0-9a-f]{64}")
AI4I_FIELDS = ("air_temperature_K", "process_temperature_K", "rotational_speed_rpm",
               "torque_Nm", "tool_wear_min")


class Evidence:
    def __init__(self, ai4i=None, *, ai4i_integrity_sha256=None):
        if (ai4i is None) != (ai4i_integrity_sha256 is None):
            raise ValueError("AI4I predictor and trusted integrity pin must be supplied together")
        self.ai4i = ai4i
        self.ai4i_integrity_sha256 = ai4i_integrity_sha256

    @classmethod
    def from_package(cls, directory, trusted_sha256):
        from src.prediction.ai4i.inference import Predictor

        return cls(Predictor(directory, trusted_sha256), ai4i_integrity_sha256=trusted_sha256)

    def status(self):
        return {
            "ai4i": {
                "status": "ACADEMIC_INFERENCE_AVAILABLE" if self.ai4i else "MODEL_PACKAGE_UNAVAILABLE",
                "target": "Binary Machine failure on the publisher-synthetic AI4I benchmark",
                "model": "ai4i-rf-sigmoid-v1.0.0",
                "five_mode_status": "NO_VERIFIED_MODE_CLASSIFIER",
                "native_flags": ["TWF", "HDF", "PWF", "OSF", "RNF"],
                "protected_test": "BLOCKED_PENDING_REQUIRED_APPROVAL",
            },
            "scania": {
                "status": "RELEASE_BLOCKED",
                "target": "Time to recorded Component X repair proxy",
                "horizons": [6, 12, 24, 48],
                "unit": "anonymized time steps",
                "release_check": {"passing_candidates": 0, "compared_candidates": 4},
                "uncertainty": "Exploratory validation only. Calibration freeze is blocked.",
                "protected_test": "UNOPENED_FOR_MODEL_EVALUATION",
                "provenance": "docs/modeling/scania_one_shot_release_gates.md",
            },
            "vision": {
                "status": "CATALOG_METADATA_ONLY",
                "target": "Original Kaggle image provenance lookup",
                "analysis": "TECHNICAL_DEMO_ONLY",
                "image_rights": "UNVERIFIED",
            },
            "rag": {
                "status": "BLOCKED_NO_APPROVED_CORPUS",
                "target": "Retrieval from authentic approved documents",
                "citations": [],
            },
            "decision_support": {
                "status": "HUMAN_REVIEW_ONLY",
                "production_impact": "BLOCKED_MISSING_OPERATING_EVIDENCE",
                "repair_or_purchase": "BLOCKED_MISSING_APPROVED_POLICY_AND_COSTS",
                "operational_action_authorized": False,
            },
        }

    def predict_ai4i(self, payload):
        if not isinstance(payload, dict) or set(payload) != {"context_id", "record"}:
            raise ValueError("Provide exactly an AI4I context_id and record")
        context = payload["context_id"]
        if not isinstance(context, str) or not context.startswith("ai4i:") or not CASE_ID.fullmatch(context[5:]):
            raise ValueError("Use an ai4i: context ID with 1–64 letters, digits, dots, underscores or hyphens")
        record = payload["record"]
        if not isinstance(record, dict) or set(record) != {"product_type", *AI4I_FIELDS}:
            raise ValueError("Provide only the six physical AI4I input fields")
        if self.ai4i is None:
            return {"source": "AI4I", "context_id": context, "status": "MODEL_PACKAGE_UNAVAILABLE"}
        prediction = self.ai4i.predict(record)
        return {
            "source": "AI4I",
            "context_id": context,
            "status": prediction["status"],
            "prediction": prediction,
            "provenance": {"integrity_sha256": self.ai4i_integrity_sha256},
            "review": review_ai4i(prediction),
        }

    def visual_reference(self, image_id):
        if not isinstance(image_id, str) or not PHOTO_ID.fullmatch(image_id):
            raise ValueError("Provide the exact lowercase SHA-256 image ID from the Kaggle catalog")
        with PHOTO_INDEX.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                if row["image_id"] == image_id:
                    return {
                        "source": "Kaggle",
                        "context_id": f"vision:{image_id}",
                        "status": "CATALOG_METADATA_ONLY",
                        "original_reference": row["canonical_original_reference"],
                        "original_folder_labels": row["original_kaggle_classes"],
                        "review_disposition": row["review_disposition"],
                        "reuse_rights": row["reuse_rights"],
                        "verified_failure_label": row["verified_ai4i_failure_label"],
                        "image_bytes_available": False,
                        "rag_index_allowed": False,
                        "provenance": PHOTO_INDEX.relative_to(ROOT).as_posix(),
                    }
        return {"source": "Kaggle", "context_id": f"vision:{image_id}", "status": "REFERENCE_NOT_FOUND"}
