"""The case file: five steps, one next action, and what waits for somebody. The model outputs are written by hand."""
from datetime import datetime, timedelta

import pytest

from src import dossier
from src.manufacturing.fusion import aggregate
from src.store import Store
from test_planning import APPROVER, DAY, MODEL, OPERATOR, PASSWORD, StubModes, VALUES, approve, diagnosis, plan, submit
from dashboard.platform_api import Platform


@pytest.fixture
def platform(tmp_path):
    store = Store(tmp_path / "dossier.sqlite3")
    for user in (APPROVER, OPERATOR):
        store.add_user(user["username"], PASSWORD, user["role"])
    return Platform(store, modes=StubModes())


def states(case):
    return {row["key"]: row["state"] for row in case["steps"]}


def read(platform, identifier):
    return dossier.case(platform.store, "MANUFACTURING", identifier)


def complete(platform, **changes):
    """A saved diagnosis with the fields that a real model writes."""
    row = {"mode": "OSF", "name": "Surcharge mécanique", "status": "DETECTED", "score": .7, "threshold": .5, "contributions": [{"factor": "Couple", "contribution": .2}]}
    prediction = {"status": "FAILURE_DETECTED", "detected": ["OSF"], "uncertain": [], "package_sha256": MODEL, "modes": [row], "reasons": []} | changes
    return platform.store.record_diagnosis({"record": {}, "prediction": prediction, "recommendations": [], "visual": None,
                                            "fusion": aggregate(prediction), "assessment": None}, "omar")


def test_the_five_steps_follow_the_real_state_of_the_case(platform):
    identifier = complete(platform)
    case = read(platform, identifier)
    assert states(case) == {"WATCH": "DONE", "DIAGNOSE": "DONE", "UNDERSTAND": "DONE", "DECIDE": "CURRENT", "ACT": "TODO"}
    assert case["next"] == {"label": "Évaluer l'impact", "page": f"diagnosis/{identifier}/impact"}
    platform.assess(identifier, VALUES, "omar")
    assert read(platform, identifier)["next"]["label"] == "Proposer une intervention"
    proposal = submit(platform, identifier, start=None, hours=None)
    assert read(platform, identifier)["next"] == {"label": "Faire valider la proposition", "page": f"decisions/pending/{proposal}"}
    order = approve(platform, proposal)
    assert read(platform, identifier)["next"] == {"label": "Planifier l'intervention", "page": f"decisions/approved/{proposal}"}
    platform.store.plan(order, 1, plan(), OPERATOR)
    assert read(platform, identifier)["next"]["label"] == "Commencer l'intervention"
    platform.store.advance(order, "IN_PROGRESS", OPERATOR)
    assert read(platform, identifier)["next"]["label"].startswith("Terminer")
    platform.store.advance(order, "DONE", OPERATOR, note="Outil remplacé")
    case = read(platform, identifier)
    assert set(states(case).values()) == {"DONE"} and case["next"]["label"] == "Créer le rapport"
    platform.store.save_report("MANUFACTURING", identifier, {}, "omar")
    assert read(platform, identifier)["next"]["label"] == "Relire le rapport" and read(platform, identifier)["report"]["up_to_date"]


def test_a_report_older_than_the_case_is_announced(platform):
    identifier = complete(platform, status="NO_FAILURE_DETECTED", detected=[], modes=[])
    platform.store.save_report("MANUFACTURING", identifier, {}, "omar")
    platform.assess(identifier, VALUES | {"failures": {}}, "omar")
    case = read(platform, identifier)
    assert case["report"]["up_to_date"] is False and case["next"]["label"] == "Mettre à jour le rapport"


def test_a_reading_outside_the_domain_never_leads_to_a_decision(platform):
    identifier = complete(platform, status="OUT_OF_DISTRIBUTION", detected=[], modes=[], reasons=["Couple hors de la plage."])
    case = read(platform, identifier)
    assert states(case)["DIAGNOSE"] == states(case)["DECIDE"] == "BLOCKED" and "reprendre les mesures" in case["next"]["label"]


def test_another_open_request_on_the_same_equipment_is_named(platform):
    first, second = complete(platform), complete(platform)
    for identifier in (first, second):
        platform.assess(identifier, VALUES, "omar")
    proposal = submit(platform, first)
    assert [row["id"] for row in read(platform, second)["others"]] == [proposal] and read(platform, first)["others"] == []


def test_what_waits_is_listed_by_a_written_order_with_its_page(platform):
    unassessed = complete(platform)
    waiting = submit(platform, diagnosis(platform), priority="LOW", resources=[])
    urgent = submit(platform, diagnosis(platform), priority="URGENT", resources=[])
    undated = submit(platform, diagnosis(platform), start=None, hours=None, resources=[])
    approve(platform, undated)
    late = submit(platform, diagnosis(platform), resources=[])
    approve(platform, late)
    rows = dossier.attention(platform.store, datetime.strptime(DAY, "%Y-%m-%d") + timedelta(days=30))
    assert [(row["kind"], row["page"]) for row in rows] == [
        ("LATE", f"decisions/approved/{late}"), ("TO_APPROVE", f"decisions/pending/{urgent}"), ("TO_APPROVE", f"decisions/pending/{waiting}"),
        ("NO_DATE", f"decisions/approved/{undated}"), ("NO_IMPACT", f"diagnosis/{unassessed}/impact")]


def test_the_overview_counts_the_saved_records(platform):
    assert dossier.overview(platform.store)["attention"] == []
    submit(platform, diagnosis(platform))
    figures = dossier.overview(platform.store)
    assert figures["proposals"] == {"PENDING": 1} and figures["attention_total"] == 1 and figures["fleet"] is None and len(figures["recent"]) == 1


def test_a_visitor_does_not_read_the_operating_values(platform):
    identifier = complete(platform)
    platform.assess(identifier, VALUES | {"context": "OWNER_OPERATING_INPUT"}, "omar")
    assert "cost" not in dossier.case(platform.store, "MANUFACTURING", identifier, signed_in=False)["impact"]
    assert dossier.case(platform.store, "MANUFACTURING", identifier)["impact"]["cost"]


def test_a_clash_comes_before_the_start_of_the_intervention(platform):
    first, second = complete(platform), complete(platform)
    for identifier in (first, second):
        platform.assess(identifier, VALUES | {"equipment_id": f"Machine {identifier}"}, "omar")
    orders = [approve(platform, submit(platform, identifier)) for identifier in (first, second)]
    assert len(orders) == 2
    case = read(platform, first)
    assert case["next"]["label"] == "Régler le conflit de planning" and case["order"]["conflicts"] == 1


def test_a_decision_shows_its_scores_its_cost_and_what_is_missing(platform):
    from src.decision_support.labels import OWNER_INPUT
    from src.reports import masked

    identifier = complete(platform)
    platform.assess(identifier, VALUES, "omar")
    submit(platform, identifier)
    row = platform.store.decision_center(identifier)[0]
    saved = platform.store.prediction(identifier, "MANUFACTURING")["assessment"]
    assert row["signals"] == [{"mode": "OSF", "status": "DETECTED", "score": .7, "threshold": .5, "reliability": None}]
    assert row["estimate"] == {"context": saved["context"], "currency": saved["currency"], "cost": saved["impact"]["additional_failure_consequence"], "missing": len(saved["missing"])}
    assert masked({"estimate": row["estimate"] | {"context": OWNER_INPUT}}) == {"estimate": {"restricted": True}}


def test_every_step_with_a_record_has_its_page(platform):
    identifier = complete(platform)
    pages = [step["page"] for step in read(platform, identifier)["steps"]]
    assert pages == [f"diagnosis/{identifier}/{part}" for part in ("measures", "results", "results", "impact")] + [None]


def test_a_report_is_dated_by_the_order_of_the_log_and_not_by_the_clock(platform, monkeypatch):
    """Two events of the same millisecond carry the same time: an old report was then announced as up to date."""
    monkeypatch.setattr("src.store.now", lambda: "2026-12-30T10:00:00.000+00:00")
    identifier = complete(platform, status="NO_FAILURE_DETECTED", detected=[], modes=[])
    platform.store.save_report("MANUFACTURING", identifier, {}, "omar")
    assert read(platform, identifier)["report"]["up_to_date"] is True
    platform.assess(identifier, VALUES | {"failures": {}}, "omar")
    assert read(platform, identifier)["report"]["up_to_date"] is False
    platform.store.save_report("MANUFACTURING", identifier, {}, "omar")
    assert read(platform, identifier)["report"]["up_to_date"] is True
