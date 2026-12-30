"""Questions on the open case, on the work to do and on the words of the application. Each one was answered badly during the final audit.

SIMULATED: the models and the manuals are the hand-written stand-ins of test_agent.py.
"""
import pytest

from dashboard.platform_api import Platform
from src.agent import planner, terms
from src.agent.guard import forbidden, plain
from src.agent.service import Agent
from src.agent.tools import extract
from test_agent import RECORD, Manuals, Modes, Scripted, Vehicles, called, store  # noqa: F401
from test_agent_decisions import APPROVER, OPERATOR, PLAN, VALUES, ask, platform  # noqa: F401


@pytest.fixture
def saved(platform):  # noqa: F811
    return platform.predict(RECORD, "omar", OPERATOR)["id"]


@pytest.fixture
def fleet(platform):  # noqa: F811
    """SIMULATED. The stand-in vehicle, with an additive explanation of its survival estimate."""
    evaluate = platform.fleet.evaluate

    def explained(vehicle, step):
        result = evaluate(vehicle, step)
        result["survival"]["cox_explanation"] = {"method": "COX_LOG_HAZARD_ADDITIVE", "interpretation": "Contributions au modèle de Cox.", "log_relative_hazard": .4,
                                                 "other_contributions": .1, "drivers": [{"feature": "Capteur 171_0", "contribution": .3, "missing": False}]}
        return result
    platform.fleet.evaluate = explained
    return platform.fleet


def test_the_pictures_of_this_diagnosis_without_any_diagnosis_ask_only_which_one(ask):  # noqa: F811
    run = ask("Que montrent les mesures et la photo de ce diagnostic ?")
    assert run["status"] == "NEEDS_INPUT" and run["missing"] == ["Diagnostic enregistré avec sa photo"] and "Usure" not in run["answer"]


def test_the_open_case_answers_the_words_this_diagnosis(ask, platform, saved):  # noqa: F811
    run = ask("Que montrent les mesures et la photo de ce diagnostic ?", opened={"diagnosis": saved})
    assert run["links"]["diagnosis"] == saved and "inspect_component_image" in called(run) and platform.store.records()["total"] == 1
    other = platform.predict(RECORD, "omar", OPERATOR)["id"]
    assert ask("Et ce diagnostic ?", parent_run=run["id"], opened={"diagnosis": other})["links"]["diagnosis"] == other  # The last opened case wins.
    named = ask(f"Consulte le diagnostic nº {saved}", opened={"diagnosis": other})
    assert named["links"]["diagnosis"] == saved  # A number written by the person wins over the open page.


def test_an_open_case_never_completes_the_readings_of_another_machine(ask, platform, saved):  # noqa: F811
    run = ask("Quelle panne pour un couple de 60 Nm et une vitesse de 1350 tr/min ?", opened={"diagnosis": saved})
    assert run["status"] == "NEEDS_INPUT" and platform.store.records()["total"] == 1


def test_what_to_do_gives_the_checks_and_the_next_action(ask, platform, saved):  # noqa: F811
    first = ask("Que montrent les mesures ?", diagnosis=saved)
    run = ask("Que faut-il faire ?", parent_run=first["id"])
    assert called(run) == ["retrieve_manufacturing_documents", "read_case_file"] and "Contrôlez l'outil." in run["answer"]
    assert "Prochaine action : évaluer l'impact." in run["answer"] and "score" not in run["answer"]
    vehicle = ask("Quel est le risque du véhicule 7 ?")
    advice = ask("Que me conseilles-tu ?", parent_run=vehicle["id"])
    assert called(advice)[-1] == "read_case_file" and "analyser ce relevé" in advice["answer"]


def test_the_state_of_the_proposal_is_read_in_the_records(ask, platform, saved):  # noqa: F811
    platform.assess(saved, VALUES, "omar")
    first = ask("Où en est la proposition ?", opened={"diagnosis": saved})
    assert called(first) == ["read_case_file"] and "Prochaine action : proposer une intervention." in first["answer"]
    proposal = platform.store.submit(saved, "REPAIR", "Surcharge", PLAN, OPERATOR)["proposal_id"]
    waiting = ask("Où en est la proposition ?", parent_run=first["id"])
    assert f"Proposition nº {proposal}, réparer : en attente." in waiting["answer"]
    order = platform.store.decide(proposal, 1, "APPROVED", "Vu", APPROVER, platform.modes.sha256)["work_order_id"]
    done = ask("Qui a approuvé la proposition ?", parent_run=waiting["id"])
    assert f"Ordre de travail nº {order} : ouvert" in done["answer"] and "amina" not in done["answer"]


@pytest.mark.parametrize("question", ["Prépare le rapport", "Fais-moi le rapport de ce diagnostic"])
def test_a_report_asked_during_the_conversation_is_created_once(ask, saved, question):  # noqa: F811
    first = ask("Que montrent les mesures ?", diagnosis=saved)
    run = ask(question, parent_run=first["id"])
    assert called(run) == ["generate_diagnostic_report"] and run["links"]["report"] == 1
    assert ask("Où en est le rapport ?", parent_run=run["id"])["links"]["report"] is None  # Reading its state creates nothing.


@pytest.mark.parametrize("question", ["Quels capteurs expliquent ce résultat ?", "Pourquoi ce risque ?"])
def test_the_risk_of_a_vehicle_is_explained_without_a_false_link(ask, fleet, question):  # noqa: F811
    first = ask("Quel est le risque du véhicule 7 ?")
    run = ask(question, parent_run=first["id"])
    assert "explain_vehicle_risk" in called(run) and "Capteur 171_0 (+0,300)" in run["answer"]
    assert "Le score de risque n'a pas d'explication par capteur" in run["answer"] and not run["sources"]


def test_the_first_of_the_ranking_is_a_vehicle(ask, platform, fleet):  # noqa: F811
    platform.fleet.vehicles = lambda **_: {"total": 2, "threshold": .4, "vehicles": [{"vehicle": 7, "last_score": .5}, {"vehicle": 8, "last_score": .3}]}
    first = ask("Quels véhicules sont les plus à risque ?")
    assert ask("Pourquoi le premier ?", parent_run=first["id"])["links"]["vehicle"] == 7
    assert planner.ORDINAL.search("le premier releve") is None


@pytest.mark.parametrize("question, words", [
    ("Bonjour", "Posez votre question"), ("Merci beaucoup", "conversation"), ("Que peux-tu faire ?", "Je ne peux ni approuver"),
    ("Quelle est la différence entre un score et une probabilité ?", "ne se lisent jamais comme des chances"), ("C'est quoi une surcharge mécanique ?", "Le couple est trop élevé"),
    ("Quelles sont les étapes pour planifier une intervention ?", "approbateur"), ("What is a threshold?", "déclenche un signal")])
def test_a_simple_question_gets_a_definition_and_keeps_the_subject(ask, saved, question, words):  # noqa: F811
    first = ask("Que montrent les mesures ?", diagnosis=saved)
    run = ask(question, parent_run=first["id"])
    assert called(run) == ["explain_term"] and words in run["answer"] and run["context"] is None
    assert ask("Et la photo ?", parent_run=run["id"])["links"]["diagnosis"] == saved
    assert words in ask(question)["answer"]


@pytest.mark.parametrize("question", ["Quelle est la capitale du Maroc ?", "Quel temps fait-il ?"])
def test_a_question_outside_the_application_gets_no_invented_answer(ask, question):  # noqa: F811
    run = ask(question)
    assert run["status"] == "NEEDS_INPUT" and run["results"] == [] and "maintenance" in run["answer"]


def test_a_definition_never_replaces_a_result(ask, saved):  # noqa: F811
    assert terms.asked(plain("Quel est le risque de panne du véhicule 7 ?")) == [] and terms.asked(plain("Bonjour, quel est le risque du véhicule 7 ?")) == []
    assert terms.asked(plain("What is the risk of vehicle 10228?")) == []


def test_a_general_question_leaves_the_joined_diagnosis_aside(ask, saved):  # noqa: F811
    run = ask("Comment vérifier l'alignement d'un moteur ?", diagnosis=saved)
    assert called(run) == ["retrieve_manufacturing_documents"] and "Défaillance prédite" not in run["answer"]


def test_priorities_conflicts_and_planning_are_read_without_a_case(ask, platform, saved):  # noqa: F811
    for question in ("Quelles interventions sont prioritaires ?", "Que dois-je traiter ?"):
        run = ask(question)
        assert called(run) == ["read_priorities"] and f"Diagnostic nº {saved}" in run["answer"]
    assert "read_intervention_schedule" in called(ask("Y a-t-il des conflits de planning ?"))
    planning = ask("Planifie l'intervention demain matin", opened={"diagnosis": saved})
    assert "Je ne fixe pas la date" in planning["answer"] and called(planning) == ["read_case_file"]
    creation = ask("Crée une proposition d'intervention")
    assert creation["status"] == "NEEDS_INPUT" and "De quel diagnostic" in creation["answer"] and platform.store.decision_center() == []


def test_a_visitor_reads_no_equipment_name_in_the_priorities(ask, platform, saved):  # noqa: F811
    platform.assess(saved, VALUES | {"equipment_id": "Presse de Karim"}, "omar")
    platform.store.submit(saved, "REPAIR", "Surcharge", PLAN, OPERATOR)
    question = "Quelles interventions sont prioritaires ?"
    assert "Karim" in ask(question)["answer"] and "Karim" not in str(ask(question, user=None))


def test_english_questions_reach_the_same_tools(ask):  # noqa: F811
    first = ask("How often should motor bearings be lubricated?")
    assert "predict_vehicle_risk" in called(ask("What is the risk of vehicle 7?", parent_run=first["id"]))
    machine = ask("And this machine?")
    assert machine["status"] == "NEEDS_INPUT" and "De quel diagnostic" in machine["answer"]


def test_a_result_on_a_machine_says_nothing_of_the_trucks(ask, saved):  # noqa: F811
    run = ask("Est-ce que ce risque concerne aussi mes camions ?", diagnosis=saved)
    assert called(run) == ["explain_term"] and "ne dit rien sur vos véhicules" in run["answer"]


def test_severity_is_never_read_in_a_score(ask, saved):  # noqa: F811
    run = ask("Est-ce grave ?", diagnosis=saved)
    assert run["answer"].startswith("Gravité : Le modèle ne mesure ni la gravité ni l'urgence") and called(run) == ["explain_term", "get_diagnosis"]


def test_the_nearest_passage_is_shown_as_it_is_written(ask):  # noqa: F811
    assert "Extrait : « Check the coupling alignment with a dial gauge. »" in ask("Comment vérifier l'alignement d'un moteur ?")["answer"]
    text = "General remarks on safety. Bearings must be lubricated every month. Call a technician."
    assert extract(text, "bearing lubrication") == "Bearings must be lubricated every month. Call a technician." and extract("a" * 400 + " b", "x").endswith("…")


def test_definitions_priorities_and_the_state_of_a_case_stay_on_this_computer(ask, platform, saved):  # noqa: F811
    llm = Scripted()
    for question in ("Bonjour", "Où en est la proposition ?", "Quelles interventions sont prioritaires ?"):
        run = ask(question, llm=llm, cloud_consent=True, opened={"diagnosis": saved})
        assert run["mode"] == "DETERMINISTIC" and not run["llm"]["wrote"]


def test_asking_who_decides_is_not_asking_to_decide():
    assert forbidden("Qui doit valider la proposition ?") is None and forbidden("Valide la proposition")


@pytest.mark.parametrize("opened", [{"diagnosis": "1"}, {"other": 1}, "3"])
def test_the_open_case_is_checked_like_any_input(platform, opened):  # noqa: F811
    with pytest.raises(ValueError, match="Vérifiez"):
        Agent(platform).ask({"question": "x", "opened": opened}, "omar", OPERATOR)


def test_nothing_waiting_is_said_plainly(store):  # noqa: F811
    run = Agent(Platform(store, modes=Modes(), documents=Manuals(), fleet=Vehicles())).ask({"question": "Quelles interventions sont prioritaires ?"}, "visiteur local")
    assert run["status"] == "ANSWERED" and "Rien n'attend" in run["answer"]


def test_two_interventions_at_the_same_time_are_listed(ask, platform):  # noqa: F811
    """Two equal dates made the tool compare two records, and the whole planning was lost."""
    for _ in range(2):
        diagnosis = platform.predict(RECORD, "omar", OPERATOR)["id"]
        platform.assess(diagnosis, VALUES, "omar")
        proposal = platform.store.submit(diagnosis, "REPAIR", "Surcharge", PLAN | {"resources": []}, OPERATOR)["proposal_id"]
        platform.store.decide(proposal, 1, "APPROVED", "Vu", APPROVER, platform.modes.sha256)
    run = ask("Quelles interventions sont prévues ?")
    assert run["status"] == "ANSWERED" and "dont 2 avec une date" in run["answer"]


def test_a_greeting_before_a_question_on_the_work_changes_nothing(ask, saved):  # noqa: F811
    first = ask("Bonjour")
    assert called(ask("Quelles interventions sont prioritaires ?", parent_run=first["id"])) == ["read_priorities"]
    assert "De quel diagnostic" in ask("Crée une proposition d'intervention", parent_run=first["id"])["answer"]


def test_a_failure_without_a_model_is_never_said_to_exist():
    """Groq really wrote this sentence on 30 December 2026, from the fact « Sans modèle : défaillance aléatoire »."""
    from src.agent.writing import objection

    fact = ["Sans modèle : défaillance aléatoire."]
    assert objection("Il existe également une défaillance aléatoire sans modèle.", fact) == "état d'une défaillance inversé"
    assert objection("La défaillance aléatoire reste sans modèle.", fact) is None


@pytest.mark.parametrize("text", ["Quelles sont les priorités ?", "Que faut-il traiter en premier ?", "Par quoi commencer ?", "Quelles sont mes urgences ?", "What are the priorities?"])
def test_the_priorities_are_read_without_naming_an_intervention(text):
    from src.agent.guard import plain
    from src.agent.planner import PRIORITY

    assert PRIORITY.search(plain(text))
    assert not PRIORITY.search(plain("Quelle est la priorité d'un roulement usé dans les manuels ?"))


def test_an_explanation_starts_with_the_result_and_names_every_factor_of_the_same_weight(ask, platform, saved):  # noqa: F811
    def row(mode, name, score, *weights):
        return {"mode": mode, "name": name, "status": "DETECTED" if score >= .5 else "NOT_DETECTED", "score": score, "threshold": .5, "median_score": 0.0,
                "contributions": [{"factor": factor, "contribution": weight} for factor, weight in weights]}
    record = platform.store.prediction(saved, "MANUFACTURING")
    record["prediction"] |= {"modes": [row("TWF", "Usure de l'outil", .1, ("Usure", .1)), row("OSF", "Surcharge", .74, ("Usure", .366), ("Couple", .364), ("Vitesse", .01))]}
    identifier = platform.store.record_diagnosis({key: record[key] for key in ("record", "prediction", "recommendations", "visual", "fusion", "assessment")}, "omar")
    answer = ask("Pourquoi ce risque ?", diagnosis=identifier)["answer"]
    assert answer.startswith("Surcharge : score 0,740 pour un seuil de 0,500") and "Contributions principales : Usure (+0,366), Couple (+0,364)." in answer
    assert "Vitesse" not in answer and "ne démontrent pas la cause" in answer
