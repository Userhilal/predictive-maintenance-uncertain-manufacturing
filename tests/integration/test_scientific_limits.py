"""The hand-written metrics against scikit-learn, and the audit text against its evidence file."""
import json

import numpy as np
import pytest
from sklearn.metrics import average_precision_score, roc_auc_score

from scripts import scientific_limits as limits
from src.registry import ROOT

EVIDENCE = json.loads(limits.OUTPUT.read_text(encoding="utf-8"))
TEXT = " ".join((ROOT / "docs/modeling/scientific_audit.md").read_text(encoding="utf-8").split())


@pytest.mark.parametrize("ties", [False, True])
def test_weighted_metrics_equal_scikit_learn(ties):
    rng = np.random.default_rng(7)
    target, weight = (rng.random(400) < .2).astype(float), rng.random(400)
    score = np.round(rng.random(400) + .3 * target, 1 if ties else 12)
    assert limits.average_precision(target, score, weight) == pytest.approx(average_precision_score(target, score, sample_weight=weight))
    assert limits.ranking(target, score, weight) == pytest.approx(roc_auc_score(target, score, sample_weight=weight))


def test_nothing_was_trained_and_the_test_stayed_closed():
    assert (EVIDENCE["models_trained"], EVIDENCE["recalibrations"], EVIDENCE["protected_test_opened"]) == (0, 0, False)
    recorded = json.loads((ROOT / "docs/modeling/scania_holdout_evaluation.json").read_text(encoding="utf-8"))["c1"]["ranking"]["c1"]
    assert EVIDENCE["scania"]["average_precision"] == recorded["vehicle_ap"]["value"]
    assert EVIDENCE["scania"]["all"]["roc_auc"] == pytest.approx(recorded["vehicle_roc_auc"]["value"], abs=1e-3)


def test_the_audit_text_repeats_the_measured_numbers():
    def shown(value, digits):
        return f"{value:.{digits}f}".replace(".", ",")
    wear, random, fleet = EVIDENCE["tool_wear_failure"], EVIDENCE["random_failure"], EVIDENCE["scania"]
    alert, last, old = fleet["alert_on_5_percent_of_readouts"], fleet["score_against_observed_share"][-1], fleet["by_age_third"][-1]
    for text in (f"une AP de {shown(wear['oracle_average_precision'], 3)} et un F1 de {shown(wear['oracle_best_f1'], 3)}",
                 f"{wear['changes_with_failure']['count']} fois sur {wear['visible_tool_changes']}",
                 f"écart maximal de {shown(random['largest_standardized_gap'], 2)} écart-type, p = {shown(random['permutation_p_value_of_the_largest_gap'], 2)}",
                 f"il vaut {shown(last['mean_score'], 3)} en moyenne pour {shown(last['observed_share'], 3)}",
                 f"mais de {shown(old['roc_auc'], 3)} ({shown(old['roc_auc_95'][0], 3)} à {shown(old['roc_auc_95'][1], 3)})",
                 f"Il signale {alert['repaired_vehicles_flagged_in_their_last_48_steps']['share']:.0%}".replace("%", " %"),
                 f"alerte utile {alert['steps_between_first_useful_alert_and_repair']['50']:.0f} pas avant"):
        assert text in TEXT, text
