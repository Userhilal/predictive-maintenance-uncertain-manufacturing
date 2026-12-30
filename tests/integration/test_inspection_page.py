"""The picture step: what the page says about a picture, its score and the pictures the model has never seen."""
import io
import json
from pathlib import Path

import pytest
from PIL import Image

from dashboard.platform_api import Platform
from src import registry, reports
from src.store import Store

ASSETS = Path(__file__).resolve().parents[2] / "dashboard"
PAGE, STEPS, PICTURE, ADMIN = ((ASSETS / name).read_text(encoding="utf-8") for name in ("index.html", "diagnosis.js", "inspection.js", "admin.js"))
PREDICTION = {"status": "NO_FAILURE_DETECTED", "detected": [], "modes": [], "package_sha256": "p" * 64}


class Inspector:
    """Hand-written result: only the choice of the origin is tested."""
    def __init__(self, similarity):
        self.similarity, self.package = similarity, {"data": {"test_image_sha256": []}}

    def inspect(self, image):
        return {"status": "NO_VISIBLE_ANOMALY", "label": None, "message": "Fixture.", "scope_similarity": self.similarity, "anomaly_score": .2}


@pytest.mark.parametrize(("similarity", "role"), [(None, "NEW_PICTURE"), (.95, "NEW_PICTURE"), (.951, "NEAR_TRAINING_PICTURE")])
def test_a_resized_copy_of_a_training_picture_is_not_called_new(tmp_path, similarity, role):
    store, data = Store(tmp_path / "p.sqlite3"), io.BytesIO()
    Image.new("RGB", (300, 300), "gray").save(data, "PNG")
    identifier = store.record_diagnosis({"record": {}, "prediction": PREDICTION, "recommendations": [], "visual": None}, "visiteur")
    visual = Platform(store, inspector=Inspector(similarity)).inspect(identifier, "mechanical_part", data.getvalue(), "image/png", "upload", "visiteur")["visual"]
    assert visual["picture_role"] == role and visual["anomaly_score"] == .2
    assert role in reports.ORIGINS and (role == "NEW_PICTURE" or f"{role}:" in PICTURE)


def test_the_failure_list_is_uniform_and_the_reliability_is_in_the_evaluation():
    for text in ("Prédiction peu fiable", "Aucun modèle disponible"):
        assert text not in PAGE + STEPS
    assert all(f'id="i-{code}"' in PAGE for code in ("twf", "hdf", "pwf", "osf", "rnf"))
    assert "Prédiction indisponible" in STEPS and "À confirmer" in STEPS and "#admin/evaluation" in STEPS
    assert "Fiabilité faible" in ADMIN and "Sans modèle" in ADMIN


def test_the_score_is_never_presented_as_a_probability():
    assert "sur 1, pas une probabilité" in PICTURE
    assert "L'image ne modifie pas ce résultat" in PICTURE and "elle ne localise pas un défaut" in PICTURE


def test_the_unseen_picture_report_agrees_with_its_own_rows():
    report = json.loads((registry.ROOT / "docs/modeling/vision_unseen_pictures.json").read_text(encoding="utf-8"))
    fresh = [row for row in report["rows"] if not row["duplicate"]]
    assert report["package_sha256"] == registry.entry("vision_defects")[1]
    assert report["pictures"] == len(report["rows"]) and report["duplicates"] == len(report["rows"]) - len(fresh)
    assert sum(report["answers"].values()) == len(fresh)
    assert all(row["closest_corpus_picture"]["cosine"] <= .95 and row["closest_corpus_picture"]["phash_bits"] > 6 for row in fresh)
    named = [row for row in fresh if row["truth"] == "DAMAGE_NAMED_IN_THE_CAPTION"]
    assert report["damage_named_and_flagged"] == sum(row["result"]["status"] == "VISIBLE_ANOMALY" for row in named)
