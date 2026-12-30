"""Impact, propagation, repair-or-replace and routing. Every figure here is invented for the test."""
import copy
import json

import pytest

from src.decision_support import routing
from src.decision_support.case import assess
from src.decision_support.options import compare_options
from src.decision_support.propagation import spread

RULES = routing.load()
SPREAD = {"low": 2, "base": 4, "high": 6}


def prediction(status="FAILURE_DETECTED", detected=("OSF",), uncertain=(), weak=()):
    return {"status": status, "detected": list(detected), "uncertain": list(uncertain),
            "modes": [{"mode": mode, "reliability": "LOW" if mode in weak else "HIGH_ON_BENCHMARK"} for mode in (*detected, *uncertain)]}


def payload(**changes):
    return {"equipment_id": "Tour 1", "context": "USER_SCENARIO", "provenance": "hypothèse de test", "currency": "MAD",
            "criticality": "LOW", "failures": {"OSF": {"downtime_hours": 2, "direct_cost": 100}},
            "production_units_per_hour": 10, "downtime_cost_per_hour": 50, "budget": 10000} | changes


def case(found=None, state="TABULAR_ONLY", **changes):
    return assess(found or prediction(), {"state": state}, payload(**changes), RULES)


# Impact
def test_the_impact_follows_the_failures_of_the_diagnosis():
    both = prediction(detected=("HDF", "OSF"))
    result = case(both, failures={"HDF": {"downtime_hours": 2, "direct_cost": 100}, "OSF": {"downtime_hours": 4, "direct_cost": 300}},
                  indirect_cost=50)
    assert result["downtime_hours"] == {"low": 4, "base": 5, "high": 6}
    assert result["impact"]["lost_production_units"] == {"low": 40, "base": 50, "high": 60}
    assert result["impact"]["additional_failure_consequence"] == {"low": 650, "base": 700, "high": 750}
    assert [row["cost"]["base"] for row in result["failures"]] == [200, 500]
    assert result["requires_human_validation"] is True


def test_a_failure_that_the_model_did_not_report_is_refused():
    with pytest.raises(ValueError, match="signalées"):
        case(failures={"HDF": {"downtime_hours": 2}})


def test_missing_values_stay_missing_and_are_named():
    result = case(prediction(detected=("HDF", "OSF")))  # Nothing is known for HDF.
    assert result["downtime_hours"] is None and result["impact"]["additional_failure_consequence"] is None
    assert {"downtime_hours", "direct_cost", "indirect_cost"} <= set(result["missing"])
    assert result["failures"][1]["cost"]["base"] == 200
    assert case()["impact"]["indirect_costs_included"] is False


def test_without_a_predicted_failure_the_case_is_a_labelled_scenario():
    result = case(prediction("NO_FAILURE_DETECTED", ()), failures={"SCENARIO": {"downtime_hours": 100, "direct_cost": 9000}})
    assert result["failures"][0]["status"] == "HYPOTHETICAL"
    assert result["routing"]["route"] == "MAINTENANCE" and "Aucune panne prédite" in result["routing"]["reasons"][0]


# Propagation
LINK = {"source": "Tour 1", "target": "Presse 2", "buffer_hours": 1, "share": 1}


def test_a_buffer_delays_the_next_machine():
    result = spread("Tour 1", (2, 4, 6), [LINK, {"source": "Presse 2", "target": "Four 3", "buffer_hours": 4, "share": .5}],
                    {"Presse 2": {"downtime_cost_per_hour": 100, "production_units_per_hour": 2}, "Four 3": {"downtime_cost_per_hour": 1000}})
    first, second = result["machines"]
    assert first["stopped_hours"] == {"low": 1, "base": 3, "high": 5} and first["cost"]["base"] == 300
    assert second["stopped_hours"] == {"low": 0, "base": 0, "high": .5} and second["path"] == ["Tour 1", "Presse 2", "Four 3"]
    assert result["stopped_machines"] == {"low": 1, "base": 1, "high": 2}
    assert result["total_cost"] == {"low": 100, "base": 300, "high": 1000}


def test_the_longest_path_counts_once():
    links = [LINK, {**LINK, "target": "Four 3", "buffer_hours": 0, "share": .5}, {**LINK, "source": "Presse 2", "target": "Four 3"}]
    four = spread("Tour 1", (4, 4, 4), links)["machines"][-1]
    assert four["machine"] == "Four 3" and four["stopped_hours"]["base"] == 2


def test_an_unknown_cost_hides_the_total_and_names_the_machine():
    result = spread("Tour 1", (4, 4, 4), [LINK])
    assert result["total_cost"] is None and result["without_cost"] == ["Presse 2"]
    assert spread("Tour 1", (1, 1, 1), [LINK])["total_cost"]["base"] == 0  # The buffer absorbs the stop.


@pytest.mark.parametrize("links, message", [
    ([LINK, {**LINK, "source": "Presse 2", "target": "Tour 1"}], "boucle"),
    ([LINK, LINK], "double"),
    ([{**LINK, "target": "Tour 1"}], "même machine"),
    ([{**LINK, "share": 1.2}], "limites"),
    ([{**LINK, "buffer_hours": None}], "réserve"),
    ([{**LINK, "source": "Autre"}], "Aucun lien ne part"),
])
def test_impossible_links_are_refused(links, message):
    with pytest.raises(ValueError, match=message):
        spread("Tour 1", (4, 4, 4), links)


# Repair or replace
REPAIR = {"direct_cost": 1000, "duration_hours": 10, "lead_time_days": 0, "expected_months": 12,
          "feasibility": "CONFIRMED", "feasibility_reference": "devis 12", "supplier": "Atelier A", "supplier_status": "CONFIRMED"}
NEW = {**REPAIR, "direct_cost": 9000, "duration_hours": 20, "lead_time_days": 30, "expected_months": 120, "waiting_stops_production": False}


def options(repair=None, replacement=None, **settings):
    return compare_options({"repair": {**REPAIR, **(repair or {})}, "replacement": {**NEW, **(replacement or {})}},
                           **{"hourly_cost": (10, 10, 10), "budget": (20000, 20000, 20000), "weights": RULES["option_weights"], **settings})


def test_a_weighted_choice_needs_separate_ranges():
    result = options()
    assert (result["verdict"], result["preferred"], result["stable"]) == ("BETTER_SCORE", "repair", True)
    # 0,4 × 1100/9200 + 0,3 × 10/20 + 0,1 × 0/30 + 0,2 × (1 − 12/120)
    assert result["scores"]["repair"]["base"] == pytest.approx(.378, abs=.001)
    close = options(replacement={"direct_cost": {"low": 500, "base": 9000, "high": 20000}, "duration_hours": {"low": 1, "base": 20, "high": 40}})
    assert close["verdict"] == "TOO_CLOSE" and close["preferred"] is None


def test_an_option_better_everywhere_is_dominant():
    result = options(replacement={"expected_months": 6})
    assert (result["verdict"], result["preferred"]) == ("DOMINANT_OPTION", "repair")


@pytest.mark.parametrize("change, blocker", [
    ({"feasibility": "IMPOSSIBLE"}, "NOT_FEASIBLE"), ({"supplier_status": "UNAVAILABLE"}, "SUPPLIER_UNAVAILABLE"),
    ({"direct_cost": 30000}, "OVER_BUDGET"), ({"duration_hours": 90}, "DOWNTIME_LIMIT_EXCEEDED")])
def test_an_impossible_option_is_set_aside_with_its_reason(change, blocker):
    result = options(replacement=change, limit=(48, 48, 48))
    assert blocker in result["options"][1]["blockers"]
    assert (result["verdict"], result["preferred"]) == ("ONLY_POSSIBLE_OPTION", "repair")


def test_unconfirmed_suppliers_and_missing_values_are_visible():
    result = options(replacement={"supplier": None, "supplier_status": "HYPOTHETICAL", "expected_months": None})
    assert result["verdict"] == "INSUFFICIENT_DATA" and result["preferred"] is None
    assert "SUPPLIER_HYPOTHETICAL" in result["options"][1]["warnings"] and "expected_months" in result["options"][1]["missing"]


def test_waiting_for_a_part_counts_only_when_it_stops_the_machine():
    waiting = options(replacement={"waiting_stops_production": True}, day=(8, 8, 8))["options"][1]
    assert waiting["downtime_hours"]["base"] == 20 + 30 * 8
    unknown = options(replacement={"waiting_stops_production": None})["options"][1]
    assert unknown["downtime_hours"] is None and "waiting_stops_production" in unknown["missing"]
    assert options(replacement={"lead_time_days": None, "waiting_stops_production": None})["options"][1]["planned_cost"] is None


@pytest.mark.parametrize("change", [{"feasibility_reference": None}, {"supplier": None}, {"supplier_status": "SURE"}, {"price": 3}])
def test_a_confirmed_claim_needs_its_proof(change):
    with pytest.raises(ValueError):
        options(repair=change)


# Routing
@pytest.mark.parametrize("found, state, criterion", [
    (prediction("INSUFFICIENT_INFORMATION", ()), "INSUFFICIENT_EVIDENCE", "MISSING_READINGS"),
    (prediction("OUT_OF_DISTRIBUTION", ()), "INSUFFICIENT_EVIDENCE", "OUTSIDE_DOMAIN"),
    (prediction("UNCERTAIN", (), ("OSF",)), "TABULAR_ONLY", "UNCERTAIN_PREDICTION"),
    (prediction(detected=("TWF",), weak=("TWF",)), "TABULAR_ONLY", "WEAK_PREDICTION"),
    (prediction(), "POTENTIAL_CONTRADICTION", "VISUAL_CONTRADICTION"),
])
def test_weak_evidence_always_goes_to_a_person(found, state, criterion):
    flagged = (found["detected"] + found["uncertain"] or ["SCENARIO"])[0]
    result = case(found, state, criticality="CRITICAL", failures={flagged: {"downtime_hours": 500, "direct_cost": 9000}})["routing"]
    assert result["route"] == "HUMAN_REVIEW"
    assert [row["criterion"] for row in result["criteria"] if row["status"] == "TRIGGERED"] == [criterion]


def test_the_impact_chooses_between_maintenance_and_purchase():
    low = case()["routing"]
    assert (low["route"], low["impact_level"], low["suggested_priority"]) == ("MAINTENANCE", "LOW", "LOW")
    high = case(failures={"OSF": {"downtime_hours": 30, "direct_cost": 100}})["routing"]
    assert (high["route"], high["impact_level"]) == ("REPAIR_OR_PURCHASE", "HIGH") and "durée d'arrêt" in high["reasons"][0]
    assert high["operational_action_authorized"] is False and high["requires_human_validation"] is True


def test_a_range_across_a_threshold_goes_to_a_person():
    result = case(failures={"OSF": {"downtime_hours": {"low": 2, "base": 10, "high": 30}, "direct_cost": 100}})["routing"]
    assert result["route"] == "HUMAN_REVIEW" and "franchissent un seuil" in result["reasons"][0]
    assert result["impact_level"] is None and result["impact_range"] == {"low": "LOW", "high": "HIGH"}


def test_one_low_criterion_is_not_enough_but_one_high_criterion_is():
    unknown = {"failures": {}, "budget": None}
    assert case(criticality="LOW", **unknown)["routing"]["route"] == "HUMAN_REVIEW"
    assert case(criticality=None, **unknown)["routing"]["reasons"] == ["Aucun critère d'impact n'est connu."]
    assert case(criticality="CRITICAL", **unknown)["routing"]["route"] == "REPAIR_OR_PURCHASE"


def test_every_rule_is_listed_and_the_rules_are_identified():
    result = case(links=[LINK], machines={LINK["target"]: {"downtime_cost_per_hour": 50}})["routing"]
    assert len(result["criteria"]) == 9 and {row["status"] for row in result["criteria"]} == {"NOT_TRIGGERED", "KNOWN"}
    assert result["rules"] == {"version": RULES["version"], "status": "ACADEMIC_PROPOSAL", "sha256": RULES["sha256"]}


def test_incomplete_propagation_does_not_count_as_a_known_budget_ratio():
    result = case(links=[LINK])["routing"]
    criterion = next(row for row in result["criteria"] if row["criterion"] == "failure_cost_over_budget")
    assert criterion["status"] == "UNKNOWN" and criterion["level"] is None
    assert result["evidence_assessment"]["status"] == "LIMITED"


def test_no_agreement_is_claimed_when_the_readings_are_missing():
    result = case(prediction("INSUFFICIENT_INFORMATION", ()), "INSUFFICIENT_EVIDENCE", failures={})["routing"]
    details = {row["criterion"]: row["text"] for row in result["criteria"]}
    assert "indéterminé" in details["UNCERTAIN_PREDICTION"]
    assert "ne peut pas" in details["OUTSIDE_DOMAIN"]
    assert result["evidence_assessment"]["status"] == "INDETERMINATE"


def test_contradictory_rules_are_refused(tmp_path):
    original = json.loads(routing.CONFIG.read_text(encoding="utf-8"))
    for change in (lambda r: r["impact"]["downtime_hours"].update(HIGH=100), lambda r: r["impact"].pop("criticality"),
                   lambda r: r["option_weights"].update(planned_cost=.9), lambda r: r["evidence"].update(weak_prediction_needs_review="no"),
                   lambda r: r.update(repair_or_purchase_from="LOW")):
        rules = copy.deepcopy(original)
        change(rules)
        path = tmp_path / "rules.json"
        path.write_text(json.dumps(rules), encoding="utf-8")
        with pytest.raises(ValueError):
            routing.load(path)
