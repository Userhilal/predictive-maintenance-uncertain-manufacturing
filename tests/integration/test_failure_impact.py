import pytest

from src.decision_support.impact import compare


def software_case():
    return {"equipment_id": "software-fixture", "context": "USER_SCENARIO", "currency": "EUR",
            "provenance": "software test inputs", "criticality": "HIGH",
            "inputs": {"production_units_per_hour": 10, "failure_downtime_hours": {"low": 2, "base": 3, "high": 4},
                       "downtime_cost_per_hour": 100, "failure_direct_cost": 200,
                       "repair_hours": 2, "replacement_hours": 1, "inspection_slots": 0},
            "actions": {"inspection": {"direct_cost": 0, "duration_hours": 0}, "repair": {"direct_cost": 100},
                        "replacement": {"direct_cost": 500}},
            "policy": {"basis": "LOWEST_PLANNED_COST", "reference": "software rule",
                       "criticality_order": ["CRITICAL", "HIGH", "MEDIUM", "LOW"]}}


def test_scenario_cost_bounds_ranking_and_capacity():
    result = compare(software_case())
    assert result["failure_impact"]["lost_production_units"] == {"low": 20, "base": 30, "high": 40}
    assert result["failure_impact"]["additional_failure_consequence"]["base"] == 500
    assert result["ranking"] == ["repair", "replacement"]
    assert result["ranking_stable_over_ranges"] is True
    assert result["priority_band"] == 2
    assert result["alternatives"][0]["constraints"] == ["NO_INSPECTION_CAPACITY"]
    assert result["operational_action_authorized"] is False


def test_missing_operational_fields_never_supply_defaults():
    payload = software_case()
    payload["inputs"] = {"production_units_per_hour": 1}
    result = compare(payload)
    assert result["status"] == "PARTIAL_OR_INSUFFICIENT_EVIDENCE"
    assert result["failure_impact"]["downtime_cost"] is None
    assert result["ranking"] == []
    assert "failure_downtime_hours" in result["missing_inputs"]


def test_external_probability_must_match_equipment_and_cannot_be_research_risk():
    payload = software_case()
    payload["context"] = "OWNER_OPERATING_INPUT"
    payload["actions"]["repair"]["residual_probability"] = .1
    payload["probability_evidence"] = {"kind": "SCANIA_RESEARCH", "equipment_id": "software-fixture"}
    with pytest.raises(ValueError, match="attestée pour cet équipement"):
        compare(payload)
    payload["probability_evidence"] = {"kind": "OWNER_ATTESTED_CALIBRATED", "equipment_id": "other",
                                       "reference": "fixture", "horizon": "fixture horizon"}
    with pytest.raises(ValueError, match="attestée pour cet équipement"):
        compare(payload)
    payload["probability_evidence"]["equipment_id"] = "software-fixture"
    assert compare(payload)["alternatives"][1]["expected_total"]["base"] == 350
