"""Decision case, imported documents and intervention proposals through the agent.

SIMULATED: the models are the hand-written stand-ins of test_agent.py, and every amount is invented.
"""
from datetime import datetime, timedelta

import pytest

pytest.importorskip("langgraph", reason="needs agent_env: uv sync --locked --project agent_env --group dev")

from dashboard.platform_api import Platform  # noqa: E402
from src.agent.service import Agent  # noqa: E402
from src.agent.tools import CATALOG, ON_REQUEST  # noqa: E402
from src.agent.llm import LanguageModel  # noqa: E402

from test_agent import PASSWORD, RECORD, Manuals, Modes, Scripted, Vehicles, called, kinds, store  # noqa: E402, F401

OPERATOR, APPROVER = {"username": "omar", "role": "operator"}, {"username": "amina", "role": "approver"}
VALUES = {"equipment_id": "Tour 1", "context": "USER_SCENARIO", "provenance": "hypothèse de test", "currency": "MAD", "criticality": "MEDIUM",
          "failures": {"OSF": {"downtime_hours": 30, "direct_cost": 1500000}}, "downtime_cost_per_hour": 1000, "budget": 2000000}
PLAN = {"priority": "HIGH", "start": (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%dT08:00"), "hours": 4, "resources": ["Équipe A"],
        "assignee": None, "note": None}


@pytest.fixture
def platform(store):  # noqa: F811
    store.add_user("omar", PASSWORD, "operator")
    return Platform(store, modes=Modes(["OSF"]), documents=Manuals(), fleet=Vehicles())


@pytest.fixture
def ask(platform):
    def run(question, user=OPERATOR, llm=None, **fields):
        model = LanguageModel(llm) if llm else None
        return Agent(platform, model=model).ask({"question": question, **fields}, user["username"] if user else "visiteur local", user)
    return run


def result(run, name):
    return next(row for row in run["results"] if row["tool"] == name)


def test_one_request_predicts_assesses_and_submits_without_approving(ask, platform):
    run = ask("Diagnostic et proposition pour cette machine", record=RECORD, assessment=VALUES, propose=True, action="REPAIR",
              reason="Surcharge répétée", plan=PLAN)
    assert called(run) == ["predict_failure_modes", "route_decision", "prepare_intervention_proposal"] and run["status"] == "ANSWERED"
    assert [row["node"] for row in run["trace"]] == ["guard_request", "understand", "collect", "analyse", "route", "prepare", "uncertainty", "answer"]
    routed = result(run, "route_decision")
    assert routed["data"]["route"] == "REPAIR_OR_PURCHASE" and routed["data"]["operational_action_authorized"] is False
    assert "1530000 MAD" in run["answer"]  # Never 1,53e+06.
    proposal, = platform.store.decision_center()
    assert (proposal["status"], proposal["submitted_by"], proposal["work_order_id"]) == ("PENDING", "omar", None)
    assert run["links"]["proposal"] == proposal["id"] and run["human_review"]["required"]


def test_a_saved_assessment_is_read_again_and_a_missing_one_is_said(ask, platform):
    diagnosis = platform.predict(RECORD, "omar", OPERATOR)["id"]
    run = ask("Quelle orientation pour ce diagnostic ?", diagnosis=diagnosis)
    assert result(run, "route_decision")["status"] == "NO_EVIDENCE" and "Impact et décision" in run["answer"]
    fresh = ask("Quelle orientation pour cette machine ?", record=RECORD)
    assert called(fresh) == ["predict_failure_modes", "route_decision"] and result(fresh, "route_decision")["status"] == "NO_EVIDENCE"
    platform.assess(diagnosis, VALUES, "omar")
    again = ask("Quelle orientation pour ce diagnostic ?", diagnosis=diagnosis)
    assert result(again, "route_decision")["status"] == "OK" and {"ASSUMED_VALUES", "MISSING_DATA"} <= kinds(again)


def test_the_agent_cannot_change_the_analysis_of_a_waiting_or_approved_proposal_for_somebody_else(ask, platform):
    diagnosis = platform.predict(RECORD, "omar", OPERATOR)["id"]
    platform.assess(diagnosis, VALUES, "omar")
    proposal = platform.store.submit(diagnosis, "REPAIR", "x", PLAN, OPERATOR)["proposal_id"]
    changed = VALUES | {"budget": 1}
    visitor = ask("Quelle orientation pour ce diagnostic ?", user=None, diagnosis=diagnosis, assessment=changed)
    assert "Connectez-vous" in result(visitor, "route_decision")["facts"][0]
    assert platform.store.decision_center()[0]["status"] == "PENDING"
    platform.store.decide(proposal, 1, "APPROVED", "Vu", {"username": "amina", "role": "approver"}, platform.modes.sha256)
    author = ask("Quelle orientation pour ce diagnostic ?", diagnosis=diagnosis, assessment=changed)
    assert "déjà approuvée" in result(author, "route_decision")["facts"][0]


def test_a_proposal_needs_an_account_and_complete_choices(ask, platform):
    diagnosis = platform.predict(RECORD, "omar", OPERATOR)["id"]
    platform.assess(diagnosis, VALUES, "omar")
    asked = ask("Prépare une proposition d'intervention", diagnosis=diagnosis)
    assert "Intervention à proposer" in asked["missing"] and "Priorité, et date si elle est connue" in asked["missing"]
    visitor = ask("Prépare une proposition d'intervention", user=None, diagnosis=diagnosis, propose=True, action="REPAIR", reason="x", plan=PLAN)
    assert "Connectez-vous" in result(visitor, "prepare_intervention_proposal")["facts"][0]
    assert platform.store.decision_center() == []


def test_the_language_model_is_never_offered_the_submission(ask, platform):
    assert "prepare_intervention_proposal" in ON_REQUEST and CATALOG["prepare_intervention_proposal"][0] == ("MANUFACTURING",)
    model = Scripted({"context": "MANUFACTURING", "tools": ["prepare_intervention_proposal", "retrieve_manufacturing_documents"]}, {"answer": "x"})
    run = ask("Quel est le risque de panne ?", llm=model)
    assert "prepare_intervention_proposal" not in called(run) and platform.store.decision_center() == []


def test_explain_saved_diagnosis_reads_contributions_without_running_the_model(ask, platform, monkeypatch):
    prediction = platform.modes.predict(RECORD)
    mode = next(row for row in prediction["modes"] if row["mode"] == "OSF")
    mode.update(median_score=.5, contributions=[{"factor": "Couple", "contribution": .4}])
    monkeypatch.setattr(platform.modes, "predict", lambda record: prediction)
    diagnosis = platform.predict(RECORD, "omar", OPERATOR)["id"]

    def must_not_repredict(record):
        pytest.fail("A saved explanation must not run the model again")

    monkeypatch.setattr(platform.modes, "predict", must_not_repredict)
    run = ask("Explique ce diagnostic", diagnosis=diagnosis)
    explanation = result(run, "explain_diagnosis")
    assert called(run) == ["explain_diagnosis"] and run["status"] == "ANSWERED"
    assert explanation["data"]["modes"][0]["contributions"] == mode["contributions"]
    assert "Couple (+0,400)" in run["answer"] and "SCORE_NOT_PROBABILITY" in kinds(run)


def import_document(platform, text, **card):
    identifier = platform.library.declare({"title": "Consigne secrète", "collection": "COMPANY", "owner": "Test", "version": "1",
                                           "rights": "Écrit pour ce test", "confidentiality": "CONFIDENTIAL"} | card, OPERATOR)["document"]
    platform.library.receive(identifier, text.encode(), OPERATOR)
    platform.library.decide(identifier, "APPROVED", "Relu", APPROVER)


def test_imported_documents_are_cited_to_signed_in_people_only(ask, platform):
    import_document(platform, "Contrôler l'alignement de l'accouplement chaque mois avec un comparateur.")
    question = "Comment contrôler l'alignement de l'accouplement ?"
    run = ask(question)
    assert called(run) == ["retrieve_manufacturing_documents", "search_imported_documents"] and run["status"] == "ANSWERED"
    assert "comparateur" in run["sources"][-1]["text"] and run["sources"][-1]["source_reference"].startswith("/api/documents/file?id=")
    assert "Consigne secrète" not in run["answer"]
    assert called(ask(question, user=None)) == ["retrieve_manufacturing_documents"]
    assert "search_imported_documents" not in called(ask("Que dit le document sur la flotte de véhicules ?", context="SCANIA"))


def test_the_text_of_a_document_never_reaches_the_language_model(ask, platform):
    import_document(platform, "Contrôler l'alignement de l'accouplement chaque mois avec un comparateur.")
    model = Scripted({"answer": "x"})
    ask("Comment contrôler l'alignement de l'accouplement ?", llm=model)
    assert model.seen == []


def test_the_schedule_lists_only_the_asked_activity(ask, platform):
    for _ in range(2):
        diagnosis = platform.predict(RECORD, "omar", OPERATOR)["id"]
        platform.assess(diagnosis, VALUES, "omar")
        platform.store.submit(diagnosis, "REPAIR", "x", PLAN, OPERATOR)
    platform.evaluate(7, 10.0, "omar")
    run = ask("Montre le planning des interventions", context="MANUFACTURING")
    assert called(run) == ["read_intervention_schedule"]
    assert result(run, "read_intervention_schedule")["data"] == {"pending": 2, "active": 0, "conflicts": 2}
    assert result(ask("Montre le planning des interventions", context="SCANIA"), "read_intervention_schedule")["data"]["pending"] == 1


def test_the_agent_reads_the_declared_stock_and_never_supposes_one(ask, platform):
    question = "Quelles pièces de rechange sont en stock pour cette machine ?"
    nothing = ask(question, context="MANUFACTURING")
    assert called(nothing) == ["check_resources"] and result(nothing, "check_resources")["status"] == "NO_EVIDENCE"
    platform.store.save_resource("Roulement 6205", "PART", 0, None, 0, OPERATOR)
    run = ask(question, context="MANUFACTURING")
    assert "Roulement 6205 : 0 en stock" in run["answer"] and result(run, "check_resources")["data"] == {"declared": 1, "short": ["Roulement 6205"]}
    visitor = ask(question, user=None, context="MANUFACTURING")
    assert "Connectez-vous" in result(visitor, "check_resources")["facts"][0] and "6205" not in visitor["answer"]
