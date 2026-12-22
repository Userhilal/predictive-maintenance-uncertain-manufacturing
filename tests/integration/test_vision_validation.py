"""Arithmetic of the picture validation, on small made-up arrays. No picture and no model package is needed."""
import json

import numpy as np
import pytest
from PIL import Image

from src import registry
from src.prediction.vision import validate_defects as check
from src.prediction.vision.train_defects import choose


def test_outcomes_follow_the_served_rules():
    scores = np.array([[.1, .7, .2], [.95, .03, .02], [.5, .3, .2], [.1, .45, .45]])  # Column 0 is the normal class.
    result = check.outcomes(np.array([1, 0, 2, 2]), 0, scores, cut=.6, cuts=(.4, .6))
    assert result["anomaly_score"] == pytest.approx([.9, .05, .5, .9])
    assert result["anomaly_flagged"][[0, 2, 3]].tolist() == [1, 0, 1] and np.isnan(result["anomaly_flagged"][1])
    assert result["normal_cleared"][1] == 1 and np.isnan(result["normal_cleared"][[0, 2, 3]]).all()
    assert result["inconclusive"].tolist() == [0, 0, 1, 0]
    assert result["type_shown"].tolist() == [1, 0, 0, 0] and result["type_right_when_shown"][0] == 1


def test_estimate_ignores_cells_that_do_not_apply():
    values = np.array([[1, 0, np.nan, 1], [1, 1, np.nan, 1]])
    result = check.estimate(values, np.arange(4))
    assert result["mean"] == pytest.approx(5 / 6, abs=1e-4) and result["repeats_min_max"] == [pytest.approx(2 / 3, abs=1e-4), 1]
    assert result["95ci"][0] <= result["mean"] <= result["95ci"][1]


def test_nested_scores_never_come_from_the_same_group(monkeypatch):
    monkeypatch.setattr(check, "REPEATS", 2)
    rng = np.random.default_rng(0)
    y, group = np.repeat([0, 1, 2], 20), np.repeat(np.arange(30), 2)
    seen = []

    def spy(x, labels, members, normal, jobs=1):
        seen.append(set(members.tolist()))
        return choose(x, labels, members, normal, jobs)
    monkeypatch.setattr(check, "choose", spy)
    table, predicted, used = check.nested(rng.normal(size=(60, 4)) + y[:, None] * 4, y, group, 0)
    assert len(seen) == len(used) == 10 and all(len(members) == 24 for members in seen)
    assert (predicted == y).mean() > .9 and not np.isnan(table["accuracy"]).any()


def test_edits_and_refusals_are_counted(tmp_path):
    class Inspector:
        def inspect(self, image, sensitivity):
            dark = np.asarray(image).mean() < 100
            return {"status": "NO_VISIBLE_ANOMALY" if dark else "VISIBLE_ANOMALY", "label": None}
    gray = Image.new("RGB", (120, 100), (110, 110, 110))
    report = check.stability(Inspector(), [gray])
    assert report["edits"]["mirrored"] == {"same_answer": 1, "anomaly_reversed": 0, "same_type": 1}
    assert report["edits"]["15_percent_darker"] == {"same_answer": 0, "anomaly_reversed": 1, "same_type": 1}
    gray.save(tmp_path / "a.png")
    assert check.refusals(Inspector(), {"x": tmp_path}) == {"x": {"pictures": 1, "answers": {"VISIBLE_ANOMALY": 1}}}


@pytest.mark.skipif(not check.OUTPUT.exists(), reason="The validation has not been run")
def test_recorded_validation_describes_the_registered_package():
    recorded = json.loads(check.OUTPUT.read_text(encoding="utf-8"))
    assert recorded["served_package_sha256"] == registry.entry("vision_defects")[1]
    assert recorded["pictures"] == 219 and "unverified" in recorded["rights"]
