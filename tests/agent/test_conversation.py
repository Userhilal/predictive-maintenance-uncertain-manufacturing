"""Conversations over several turns, the selected diagnosis, and the control of the sentences written by the remote model.

SIMULATED: the models, the pictures and the remote replies are hand-written stand-ins.
"""
import json

import pytest

from dashboard.platform_api import Platform
from src import groq_settings
from src.agent import guard, planner
from src.agent.llm import LanguageModel
from src.agent.service import Agent
from src.agent.writing import left_out, objection, standalone
from test_agent import RECORD, Manuals, Modes, Scripted, Vehicles, called, store, visual  # noqa: F401
from test_agent_decisions import OPERATOR, ask, platform  # noqa: F401

QUESTION = "Que montrent les mesures et la photo de ce diagnostic ?"
ALL = ["get_diagnosis", "inspect_component_image", "compare_evidence"]


class Simulating(Modes):
    """SIMULATED. A torque under 50 Nm removes the predicted overload."""
    def predict(self, record):
        self.detected = ["OSF"] if record["torque_Nm"] >= 50 else []
        return super().predict(record)

    def simulate(self, before, after, vary=None):
        return {"before": self.predict(before), "after": self.predict(after), "limit": "Calcul simulé.", "score_semantics": "Ce score n'est pas une probabilité."}


@pytest.fixture
def visitor(platform):  # noqa: F811
    """A person without an account: the browser sends the memory back, as the page does."""
    def run(question, before=None, **fields):
        memory = {"memory": before["memory"]} if before else {}
        return Agent(platform).ask({"question": question, **memory, **fields}, "visiteur local", None)
    return run


# The selected diagnosis
@pytest.mark.parametrize("left", [{"vehicle": 1234}, {"context": "SCANIA"}, {"vehicle": 7, "step": 5.0, "context": "SCANIA"}, {"record": {"torque_Nm": 60.0}}])
def test_a_value_left_in_the_form_never_replaces_the_selected_diagnosis(ask, platform, left):  # noqa: F811
    """Seen on 2026-12-30: this very question was answered with « Votre demande mélange une machine et un véhicule »."""
    diagnosis = platform.predict(RECORD, "omar")["id"]
    run = ask(QUESTION, diagnosis=diagnosis, **left)
    assert run["context"] == "MANUFACTURING" and called(run) == ALL and run["links"]["diagnosis"] == diagnosis
    assert f"Je m'en suis tenu au diagnostic nº {diagnosis}" in run["answer"] and run["links"]["vehicle"] is None


def test_a_question_on_a_vehicle_with_a_selected_diagnosis_asks_which_one(ask, platform):  # noqa: F811
    diagnosis = platform.predict(RECORD, "omar")["id"]
    for question, subject in (("Quel est le risque du véhicule 7 ?", "le véhicule 7"), ("Quels véhicules sont les plus à risque ?", "la flotte")):
        run = ask(question, diagnosis=diagnosis)
        assert run["status"] == "NEEDS_INPUT" and run["results"] == [] and subject in run["answer"] and f"nº {diagnosis}" in run["answer"]


# Missing readings, given little by little
def test_readings_are_completed_over_several_turns_and_never_supposed(ask, platform):  # noqa: F811
    first = ask("Quelle panne pour un couple de 60 Nm et une vitesse de 1 350 tr/min ?")
    assert first["status"] == "NEEDS_INPUT" and "couple 60 Nm" in first["answer"] and "vitesse de rotation 1350 tr/min" in first["answer"]
    second = ask("Type L, air à 25 °C", parent_run=first["id"])
    assert second["missing"] == ["Température du procédé", "Usure de l'outil"] and "298,15 K" in second["answer"]
    third = ask("Je ne connais pas l'usure", parent_run=second["id"])
    assert third["status"] == "NEEDS_INPUT" and "aucune" in third["answer"] and "298,15 K" in third["answer"]
    aside = ask("Comment lubrifier un roulement ?", parent_run=third["id"])  # Another question does not lose the readings.
    assert called(aside)[0] == "retrieve_manufacturing_documents"
    fourth = ask("procédé 308", parent_run=aside["id"])
    assert fourth["missing"] == ["Usure de l'outil"] and platform.store.records()["total"] == 0
    last = ask("210", parent_run=fourth["id"])
    assert last["status"] == "ANSWERED" and platform.store.prediction(last["links"]["diagnosis"], "MANUFACTURING")["record"] == RECORD | {"air_temperature_K": 298.15}


def test_a_temperature_without_a_unit_is_asked_again(ask):  # noqa: F811
    first = ask("Quelle panne pour cette machine, type L, 1350 tr/min, 60 Nm, procédé 308 K, usure 210 min ?")
    second = ask("25", parent_run=first["id"])
    assert second["status"] == "NEEDS_INPUT" and "Précisez l'unité" in second["answer"] and second["missing"] == ["Température de l'air"]
    assert ask("25 °C", parent_run=second["id"])["status"] == "ANSWERED"


def test_a_corrected_reading_replaces_the_previous_one(ask, platform):  # noqa: F811
    first = ask("Quelle panne pour un couple de 60 Nm et une vitesse de 1350 tr/min ?")
    second = ask("Le couple est de 45 Nm, type M, air 298 K, procédé 308 K, usure 10 min", parent_run=first["id"])
    assert platform.store.prediction(second["links"]["diagnosis"], "MANUFACTURING")["record"]["torque_Nm"] == 45


def test_a_new_reading_after_a_diagnosis_keeps_the_others_and_a_supposed_one_is_only_simulated(store):  # noqa: F811
    store.add_user("omar", "only-for-unit-tests", "operator")
    service = Platform(store, modes=Simulating(), documents=Manuals())

    def ask(question, **fields):  # noqa: F811
        return Agent(service).ask({"question": question, **fields}, "omar", OPERATOR)
    first = ask("Quelle panne ?", record=RECORD)
    supposed = ask("Et si je réduis le couple à 45 Nm ?", parent_run=first["id"])
    assert called(supposed) == ["simulate_reading"] and "rien n'est enregistré" in supposed["answer"] and store.records()["total"] == 1
    assert "score enregistré 0,900, score simulé 0,100" in supposed["answer"] and "non prédit" in supposed["answer"]
    measured = ask("Le couple mesuré est maintenant de 45 Nm", parent_run=supposed["id"])
    assert called(measured) == ["predict_failure_modes"] and store.records()["total"] == 2
    assert store.prediction(measured["links"]["diagnosis"], "MANUFACTURING")["record"] == RECORD | {"torque_Nm": 45.0}


# Two subjects in one conversation
def test_the_subject_changes_and_comes_back(ask, platform):  # noqa: F811
    machine = ask("Quelle panne ?", record=RECORD)
    fleet = ask("Quel est le risque du véhicule 7 ?", parent_run=machine["id"])
    assert fleet["context"] == "SCANIA" and fleet["links"]["diagnosis"] is None
    time = ask("Et le temps restant ?", parent_run=fleet["id"])
    assert "estimate_remaining_time" in called(time) and time["links"]["vehicle"] == 7
    back = ask("Et la photo de la machine ?", parent_run=time["id"])
    assert back["context"] == "MANUFACTURING" and back["links"]["diagnosis"] == machine["links"]["diagnosis"] and back["links"]["vehicle"] is None
    again = ask("Est-ce que le véhicule dépasse le seuil ?", parent_run=back["id"])
    assert again["context"] == "SCANIA" and again["links"]["vehicle"] == 7


def test_the_number_of_the_vehicle_may_come_alone(ask):  # noqa: F811
    first = ask("Quel est le risque de ce camion ?")
    assert first["status"] == "NEEDS_INPUT" and "De quel véhicule" in first["answer"]
    assert ask("7", parent_run=first["id"])["links"]["vehicle"] == 7


def test_a_visitor_has_a_conversation_that_is_not_recorded(visitor, platform):
    first = visitor("Quelle panne pour un couple de 60 Nm et une vitesse de 1350 tr/min ?")
    second = visitor("Type L, air 298 K, procédé 308 K, usure 210 min", first)
    assert second["status"] == "ANSWERED"
    third = visitor("Et la photo ?", second)
    assert third["links"]["diagnosis"] == second["links"]["diagnosis"]
    with platform.store._open() as db:
        saved = [json.loads(row[0]) for row in db.execute("SELECT payload FROM agent_runs")]
    assert len(saved) == 3 and all(run["continuation"] == {} and "memory" not in run for run in saved)
    with pytest.raises(ValueError, match="contexte de la conversation"):
        visitor("Et la photo ?", memory={"diagnosis": "1"})


def test_a_whole_file_uses_the_models_the_picture_the_explanation_and_the_manuals(ask, platform):  # noqa: F811
    diagnosis = platform.predict(RECORD, "omar")["id"]
    platform.record_visual(diagnosis, visual("VISIBLE_ANOMALY", "Wear") | {"anomaly_score": .91, "picture_role": "CATALOG_TRAINING_PICTURE"}, "cutting_tool", "omar")
    run = ask("Fais une synthèse de ce diagnostic", diagnosis=diagnosis)
    assert called(run)[:5] == [*ALL, "explain_diagnosis", "retrieve_manufacturing_documents"]
    assert "Score d'anomalie de la photo : 0,910" in run["answer"] and "a servi à l'entraînement" in run["answer"] and run["sources"]


def test_the_remote_model_sees_only_the_questions_already_shared(ask, platform):  # noqa: F811
    diagnosis = platform.predict(RECORD, "omar")["id"]
    reply = {"phrases": [{"texte": "Le modèle prédit une surcharge mécanique.", "faits": [1]}]}
    secret = ask("Résume le diagnostic de la presse 823139", diagnosis=diagnosis)
    llm = Scripted(reply, reply)
    shared = ask("Que dit ce diagnostic ?", llm=llm, cloud_consent=True, parent_run=secret["id"])
    ask("Et le résultat ?", llm=llm, cloud_consent=True, parent_run=shared["id"])
    assert "questions_precedentes" not in llm.seen[0] and llm.seen[1]["questions_precedentes"] == ["Que dit ce diagnostic ?"]
    assert "823139" not in json.dumps(llm.seen)


def test_a_default_plan_gives_way_to_the_remote_proposal_but_a_clear_one_does_not():
    vague = planner.rules({"question": "Est-ce inquiétant ?", "diagnosis": 1, "follow_up": True})
    assert vague["tools"] == ["get_diagnosis", "compare_evidence"] and planner.undecided(vague)
    assert planner.merge(vague, "MANUFACTURING", ["explain_diagnosis"])["tools"] == ["explain_diagnosis"]
    assert planner.merge(vague, "MANUFACTURING", [])["tools"] == vague["tools"]
    assert not planner.undecided(planner.rules({"question": QUESTION, "diagnosis": 1}))


def test_a_key_saved_after_the_start_is_explained(platform, monkeypatch, tmp_path):  # noqa: F811
    """The cause of « Règles seules » on 2026-12-30: the server had started twenty minutes before the key was saved."""
    monkeypatch.setattr(groq_settings, "FILE", tmp_path / "groq.json")
    assert not Agent(platform).status()["key_saved_but_not_loaded"]
    groq_settings.FILE.write_text("{}")
    status = Agent(platform).status()
    assert status["key_saved_but_not_loaded"] and "Relancez" in status["description"]
    assert not Agent(platform, model=LanguageModel(object())).status()["key_saved_but_not_loaded"]


# Sentences of the remote model
FACTS = ["Diagnostic nº 1. Défaillance prédite.", "Défaut de dissipation thermique : prédit, score 0,695 pour un seuil de 0,241. Ce score n'est pas une probabilité.",
         "Non prédit : usure de l'outil, surcharge mécanique.", "Sans modèle : défaillance aléatoire.", "Photo : aucune anomalie visible. Composant déclaré : outil de coupe."]


@pytest.mark.parametrize("text", [
    "Le diagnostic nº 1 prédit un défaut de dissipation thermique, avec un score de 0,695 pour un seuil de 0,241.",
    "Ce score dépasse le seuil de 0,241, mais ce n'est pas une probabilité.",
    "L'usure de l'outil et la surcharge mécanique ne sont pas prédites.",
    "Aucun modèle ne couvre la défaillance aléatoire.",
    "La photo ne montre aucune anomalie visible sur l'outil de coupe."])
def test_a_faithful_sentence_is_accepted(text):
    assert objection(text, FACTS) is None


@pytest.mark.parametrize("text, reason", [
    ("Le score est de 0,70.", "nombre"), ("Le score 0,695 est une probabilité de panne.", "probabilité"), ("Il y a 69,5 % de chances de panne.", "nombre"),
    ("Le défaut de dissipation thermique n'est pas prédit.", "inversé"), ("Une surcharge mécanique est prédite.", "inversé"),
    ("La défaillance aléatoire est détectée.", "inversé"), ("Aucune défaillance n'est prédite.", "inversé"), ("La photo montre une anomalie visible.", "photo"),
    ("Le score 0,695 reste sous le seuil de 0,241.", "seuil"), ("Un roulement est fissuré.", "affirmation"), ("La machine est en bon état.", "affirmation"),
    ("Le score 0,695 correspond à des mesures compatibles avec la panne.", "affirmation"), ("Le score 0,695 est élevé.", "affirmation"),
    # Written by the real model on 2026-12-30 and accepted by the former list of forbidden words.
    ("L'usure de l'outil et la surcharge mécanique, non prédites, signalent des risques potentiels de défaillance.", ""),
    ("Le score 0,695 est bien supérieur au seuil de 0,241.", "affirmation"), ("La panne est due à l'usure de l'outil.", "affirmation"),
    ("Remplacez immédiatement l'outil.", "affirmation"), ("Trois défaillances sont prédites.", "décompte"), ("Un défaut de puissance est prédit.", "")])
def test_an_unfaithful_sentence_is_refused(text, reason):
    problem = objection(text, FACTS)
    assert problem is not None and reason in problem


def test_a_result_is_never_hidden_behind_a_sentence_without_its_figures():
    """On 2026-12-30, « Le véhicule 10228 présente un risque. » replaced the score and the threshold on the page."""
    facts = ["Score de risque 0,8581 pour un seuil de revue de 0,1140.", "Revue suggérée.", "75 relevés."]
    assert objection("Le véhicule présente un risque.", [*facts, "Véhicule 10228."]) == "score présenté comme un risque établi"
    assert left_out([{"text": "Le score de risque dépasse le seuil et une revue est suggérée.", "facts": [0, 1]}], facts) == [facts[0], facts[2]]
    assert left_out([{"text": "Le score de risque 0,8581 dépasse le seuil de 0,1140.", "facts": [0]}], facts) == facts[1:]
    assert objection("Le score de risque 0,8581 dépasse le seuil de 0,1140.", facts[:1]) is None
    assert objection("Le score de risque 0,8581 reste sous le seuil de 0,1140.", facts[:1])


@pytest.mark.parametrize("text, accepted", [  # Real sentences of the model, 2026-12-30.
    ("Les mesures indiquent qu’il n’y a aucune panne détectée.", True), ("La photo révèle une anomalie visible, avec un score d’anomalie de 0,996 sur 1.", True),
    ("Il n’existe aucun modèle pour cette défaillance, donc elle est considérée comme aléatoire.", False),
    ("L'anomalie visible provient de l'usure de l'outil.", False), ("La machine peut fonctionner.", False)])
def test_real_sentences_keep_their_meaning_or_are_removed(text, accepted):
    facts = ["Aucune défaillance prédite.", "Non prédit : usure de l'outil.", "Sans modèle : défaillance aléatoire.", "Photo : anomalie visible.",
             "Score d'anomalie de la photo : 0,996 sur 1. Ce score n'est pas une probabilité."]
    assert (objection(text, facts) is None) == accepted


def test_a_sentence_does_not_answer_one_that_was_removed():
    assert standalone("Cependant, la photo montre une anomalie.") == "La photo montre une anomalie."
    assert standalone("La photo montre une anomalie.") == "La photo montre une anomalie."


def test_an_uncertain_failure_is_not_called_predicted():
    facts = ["Surcharge mécanique : incertain, score 0,400 pour un seuil de 0,300."]
    assert objection("Une surcharge mécanique est prédite.", facts) and objection("Le résultat est incertain pour la surcharge mécanique.", facts) is None


def test_numbers_and_units_are_read_as_written():
    assert guard.readings("1 350 tr/min") == {"rotational_speed_rpm": 1350.0}
    assert guard.readings("air 25 °C") == {"air_temperature_K": 298.15} and guard.readings("air 25") == {}
    assert guard.completion("Quel est le couple maximal ?", ["torque_Nm"]) == ({}, [])
