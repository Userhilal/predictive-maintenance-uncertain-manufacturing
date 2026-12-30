"""Tools of the maintenance agent: checked inputs, existing services, structured results.

Every tool calls code the application already uses. None computes a new score, and none can approve,
create a work order or act on equipment.
"""
import logging
import re
from datetime import datetime
from time import perf_counter
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from src.manufacturing.interpretation import XAI_SCOPE

from src.decision_support import impact
from src.manufacturing.fusion import CLASS_NAMES, COMPONENTS, NAMES
from src.manufacturing.predict import LABELS, UNITS, shown, validate
from src.registry import Unavailable
from src.decision_support.labels import IMPACT_FIELDS, OPTION_NAMES, OWNER_INPUT, VERDICTS
from src.reports import words
from src.store import ACTIONS, Conflict
from src.telemetry import place
from src import dossier
from . import guard, terms

Context = Literal["MANUFACTURING", "SCANIA"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Readings(Input):
    record: dict[str, Any]


class Picture(Input):
    diagnosis: int = Field(ge=1)
    image_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    component: Literal["cutting_tool", "mechanical_part", "unknown"] = "unknown"


class Diagnosis(Input):
    diagnosis: int = Field(ge=1)


class Change(Diagnosis):
    changes: dict[str, Any]


class Question(Input):
    question: str = Field(min_length=1, max_length=600)


class Search(Question):
    diagnosis: int | None = Field(default=None, ge=1)


class Vehicle(Input):
    vehicle: int = Field(ge=0)


class Observation(Vehicle):
    step: float


class Costs(Input):
    costs: dict[str, Any]


class Case(Diagnosis):
    values: dict[str, Any] | None = None


class Intervention(Diagnosis):
    action: Literal["INSPECT", "MONITOR", "MAINTAIN", "REPAIR", "REPLACE", "EXPERT_REVIEW"]
    reason: str = Field(min_length=1, max_length=500)
    plan: dict[str, Any]


class File(Input):
    diagnosis: int | None = Field(default=None, ge=1)
    vehicle: int | None = Field(default=None, ge=0)
    step: float | None = None
    evaluation: int | None = Field(default=None, ge=1)


class Nothing(Input):
    pass


class Report(Input):
    kind: Literal["MANUFACTURING", "SCANIA"]
    record_id: int = Field(ge=1)


class Source(BaseModel):
    title: str
    page: int
    source_reference: str
    text: str
    exact_quote: bool


class Doubt(BaseModel):
    """One reason to be careful. The kinds stay separate: they do not mean the same thing."""
    kind: Literal["EXPLANATION_SCOPE", "SCORE_NOT_PROBABILITY", "NOT_CALIBRATED", "CALIBRATED_ON_BENCHMARK_ONLY", "MODEL_DISAGREEMENT",
                  "WEAK_MODEL", "MISSING_DATA", "OUT_OF_DISTRIBUTION", "NO_DOCUMENT_EVIDENCE", "VISUAL_AMBIGUITY", "RECOGNISED_TEXT",
                  "SOURCES_DISAGREE", "SEVERITY_UNKNOWN", "SERVICE_UNAVAILABLE", "ASSUMED_VALUES"]
    message: str


class ToolResult(BaseModel):
    tool: str
    status: Literal["OK", "NO_EVIDENCE", "UNAVAILABLE", "INVALID_INPUT", "ERROR"]
    facts: list[str] = []
    sources: list[Source] = []
    doubts: list[Doubt] = []
    review: list[str] = []
    data: dict[str, Any] = {}
    calibrated: bool = False
    duration_ms: int = 0


EVERYTHING = re.compile(r"\b(?:(?:analyse|synthese|bilan|dossier|rapport|resume) (?:complete?|detaillee?|globale?)|tout ce que|en detail|synthese|bilan)\b")
ADVICE = re.compile(r"\b(?:recommand\w*|conseil\w*|preconis\w*|que (?:verifier|controler|(?:faut[- ]il |dois[- ]je |doit[- ]on )?faire)|what (?:should|do) (?:i|we) do|suggere\w*|prochaines? (?:etapes?|actions?))\b")


def advice(diagnosis):
    """The manual pages attached to a diagnosis, the checks they recommend, and the failures without a page."""
    rows = diagnosis["recommendations"]
    sources = [Source(title=item["title"], page=item["page"], source_reference=item["source_reference"],
                      text=item["quote"], exact_quote=True) for row in rows for item in row["evidence"]]
    checks = [f"{NAMES[row['mode']]} : {item['statement']}" for row in rows
              for item in row["evidence"] if item["role"] in ("inspection", "measurement")]
    doubts = [Doubt(kind="NO_DOCUMENT_EVIDENCE", message=f"{NAMES[row['mode']]} : {row['message']}")
              for row in rows if not row["evidence"]]
    return sources, checks, doubts


def need(service, message):
    if service is None:
        raise Unavailable(message)
    return service


# Tool name: contexts, input schema, whether it writes a record, French purpose shown to the user and the planner.
CATALOG = {
    "predict_failure_modes": (("MANUFACTURING",), Readings, True, "prédire les pannes d'une machine à partir de ses six mesures"),
    "predict_binary_failure": (("MANUFACTURING",), Readings, False, "modèle historique : panne ou absence de panne, sans dire laquelle"),
    "inspect_component_image": (("MANUFACTURING",), Picture, True, "lire l'analyse de la photo d'une pièce"),
    "compare_evidence": (("MANUFACTURING",), Diagnosis, False, "comparer les mesures et la photo"),
    "get_diagnosis": (("MANUFACTURING",), Diagnosis, False, "lire le résultat d'un diagnostic enregistré"),
    "explain_diagnosis": (("MANUFACTURING",), Diagnosis, False, "expliquer le score avec les contributions des mesures enregistrées"),
    "simulate_reading": (("MANUFACTURING",), Change, False, "recalculer les scores d'un diagnostic avec une mesure supposée, sans rien enregistrer"),
    "retrieve_manufacturing_documents": (("MANUFACTURING",), Search, False, "chercher dans les manuels de maintenance"),
    "rank_vehicles": (("SCANIA",), Nothing, False, "classer les véhicules par score de risque"),
    "get_vehicle_history": (("SCANIA",), Vehicle, False, "lire l'historique d'un véhicule"),
    "predict_vehicle_risk": (("SCANIA",), Observation, False, "lire le score de risque d'un véhicule"),
    "explain_vehicle_risk": (("SCANIA",), Observation, False, "lire ce qui fait varier l'estimation de survie d'un véhicule, capteur par capteur"),
    "estimate_remaining_time": (("SCANIA",), Observation, False, "estimer le temps avant une réparation enregistrée"),
    "retrieve_scania_documents": (("SCANIA",), Question, False, "chercher dans les documents sur les données de flotte"),
    "estimate_failure_impact": (("MANUFACTURING", "SCANIA"), Costs, False, "calculer l'impact d'une panne avec les valeurs de l'utilisateur"),
    "compare_repair_or_replacement": (("MANUFACTURING", "SCANIA"), Costs, False, "comparer réparer et remplacer avec les coûts de l'utilisateur"),
    "prepare_maintenance_proposal": (("SCANIA",), Observation, True, "enregistrer l'analyse d'un véhicule et soumettre une proposition à un approbateur"),
    "search_imported_documents": (("MANUFACTURING", "SCANIA"), Question, False, "chercher dans les documents importés et approuvés"),
    "route_decision": (("MANUFACTURING",), Case, True, "évaluer l'impact d'un diagnostic et l'orienter : maintenance, réparer ou acheter, revue humaine"),
    "read_case_file": (("MANUFACTURING", "SCANIA"), File, False, "lire l'avancement d'un dossier : étape en cours, proposition, ordre de travail, rapport et prochaine action"),
    "read_priorities": (("MANUFACTURING", "SCANIA"), Nothing, False, "lire ce qui attend une personne, le plus pressant d'abord"),
    "explain_term": (("MANUFACTURING", "SCANIA"), Question, False, "expliquer un terme ou une démarche de l'application"),
    "read_intervention_schedule": (("MANUFACTURING", "SCANIA"), Nothing, False, "lire les interventions prévues et les conflits de ressources"),
    "check_resources": (("MANUFACTURING", "SCANIA"), Nothing, False, "lire les personnes, les outils et le stock de pièces déclarés"),
    "prepare_intervention_proposal": (("MANUFACTURING",), Intervention, True, "soumettre une intervention planifiée à un approbateur"),
    "generate_diagnostic_report": (("MANUFACTURING", "SCANIA"), Report, True, "créer le rapport d'une analyse enregistrée"),
}
# Written only when the person asked for it in words or with the page's own control.
ON_REQUEST = ("prepare_maintenance_proposal", "prepare_intervention_proposal", "generate_diagnostic_report")


class Toolbox:
    """The tools of one request. `context` limits what can be called, whatever was planned."""

    def __init__(self, platform, evidence, papers, context, actor, user=None, remote=False):
        """`remote` is the consent of the person for this request."""
        self.platform, self.evidence, self.papers, self.remote = platform, evidence, papers, remote
        self.context, self.actor, self.user, self._evaluated = context, actor, user, {}

    def call(self, name, **arguments):
        started = perf_counter()
        try:
            if name not in CATALOG or self.context not in CATALOG[name][0]:
                raise PermissionError("Cet outil n'est pas autorisé dans ce contexte.")
            checked = CATALOG[name][1](**arguments)
            result = getattr(self, "_" + name)(**checked.model_dump())
        except ValidationError as exc:
            fields = ", ".join(str(error["loc"][0]) if error["loc"] else "valeur" for error in exc.errors())
            result = ToolResult(tool=name, status="INVALID_INPUT", facts=[f"Entrée refusée : {fields}."])
        except Unavailable as exc:
            result = ToolResult(tool=name, status="UNAVAILABLE", facts=[str(exc)], doubts=[
                Doubt(kind="SERVICE_UNAVAILABLE", message=str(exc))])
        except (ValueError, PermissionError, Conflict) as exc:
            result = ToolResult(tool=name, status="INVALID_INPUT", facts=[str(exc)])
        except Exception as exc:  # A failing tool must not end the run, nor show internal details.
            logging.getLogger(__name__).error("Tool %s failed (%s, %s)", name, type(exc).__name__, place(exc))
            result = ToolResult(tool=name, status="ERROR", facts=["Cet outil a échoué. Aucun résultat n'a été produit."],
                                review=["Un outil a échoué : l'analyse est incomplète."])
        result.duration_ms = round((perf_counter() - started) * 1000)
        return result

    # Industrial equipment
    def _predict_failure_modes(self, record):
        need(self.platform.modes, "Le modèle de diagnostic industriel n'est pas installé sur cet ordinateur.")
        diagnosis = self.platform.predict(record, self.actor, self.user)
        prediction = diagnosis["prediction"]
        facts, doubts, review = [words(prediction["status"]) + "."], [], []
        for mode in prediction["modes"]:
            if mode["status"] in ("DETECTED", "UNCERTAIN"):
                facts.append(f"{mode['name']} : {words(mode['status']).lower()}, score {shown(mode['score'], '.3f')} "
                             f"pour un seuil de {shown(mode['threshold'], '.3f')}.")
                if mode.get("reliability") == "LOW":
                    doubts.append(Doubt(kind="WEAK_MODEL", message=f"{mode['name']} : {mode['limitation']}"))
            if mode["status"] == "UNCERTAIN":
                doubts.append(Doubt(kind="MODEL_DISAGREEMENT", message=f"{mode['name']} : {mode['members_above_threshold']} versions "
                                                                       f"du modèle sur {mode['members']} dépassent le seuil."))
        unsupported = [mode["name"] for mode in prediction["modes"] if mode["status"] == "UNSUPPORTED"]
        if unsupported:
            facts.append("Non pris en charge, faute de modèle : " + ", ".join(unsupported).lower() + ".")
        if prediction["status"] == "OUT_OF_DISTRIBUTION":
            facts += prediction["reasons"]
            doubts += [Doubt(kind="OUT_OF_DISTRIBUTION", message=reason) for reason in prediction["reasons"]]
            review.append("Les mesures sortent du domaine du modèle.")
        else:
            doubts.append(Doubt(kind="SCORE_NOT_PROBABILITY", message=prediction["score_semantics"]))
        if prediction["detected"] or prediction.get("uncertain"):
            review.append("Une défaillance est prédite ou incertaine.")
            doubts.append(Doubt(kind="SEVERITY_UNKNOWN", message="Le modèle ne mesure ni la gravité ni l'urgence d'une panne."))
        sources, checks, undocumented = advice(diagnosis)
        if any(mode.get("contributions") for mode in prediction["modes"]):
            doubts.append(Doubt(kind="EXPLANATION_SCOPE", message=XAI_SCOPE))
        return ToolResult(tool="predict_failure_modes", status="OK", facts=facts, sources=sources, doubts=doubts + undocumented, review=review,
                          data={"diagnosis": diagnosis["id"], "prediction_status": prediction["status"], "detected": prediction["detected"],
                                "uncertain": prediction.get("uncertain", []), "documented_checks": checks,
                                "package_sha256": prediction["package_sha256"]})

    def _predict_binary_failure(self, record):
        need(self.evidence and self.evidence.ai4i, "Le modèle binaire historique n'est pas configuré.")
        answer = self.evidence.predict_ai4i({"context_id": "ai4i:agent", "record": record})
        prediction, signal = answer["prediction"], answer["prediction"]["selective_decision"]
        warnings = [str(row) for row in prediction["support_warnings"]]
        outcome = {"ALERT": "alerte", "REVIEW": "zone de revue", "NORMAL": "aucune alerte"}[signal]
        doubts = [Doubt(kind="CALIBRATED_ON_BENCHMARK_ONLY", message="Cette probabilité est calibrée sur un banc d'essai simulé, "
                                                                     "pas sur une machine d'usine.")]
        doubts += [Doubt(kind="OUT_OF_DISTRIBUTION", message="Une mesure sort de la plage d'entraînement.")] if warnings else []
        return ToolResult(
            tool="predict_binary_failure", status="OK", calibrated=True, doubts=doubts,
            facts=[f"Modèle binaire historique : {outcome}.",
                   f"Probabilité de panne calibrée sur le banc d'essai : {shown(prediction['calibrated_failure_probability'], '.1%')}, "
                   f"pour un seuil de {shown(prediction['decision_threshold'], '.0%')}.",
                   "Ce modèle ne dit pas quelle panne est en cause."],
            review=[] if signal == "NORMAL" and not warnings else ["Le modèle binaire demande une confirmation technique."],
            data={"signal": signal, "support_warnings": warnings, "model_version": prediction["model_version"],
                  "integrity_sha256": answer["provenance"]["integrity_sha256"]})

    def _inspect_component_image(self, diagnosis, image_id, component):
        if image_id:
            record = self.platform.catalog({"diagnosis": diagnosis, "image_id": image_id, "component": component}, self.actor)
        else:
            record = self.platform.store.prediction(diagnosis, "MANUFACTURING")
        visual = record["visual"]
        if visual is None:
            return ToolResult(tool="inspect_component_image", status="NO_EVIDENCE",
                              facts=["Aucune photo n'est jointe à ce diagnostic. Elle est facultative."], data={"visual_status": None})
        unclear = visual["status"] in ("POOR_QUALITY", "INCONCLUSIVE", "UNSUPPORTED_IMAGE")
        label = f" Type visible : {CLASS_NAMES[visual['label']]}." if visual["label"] else ""
        score = visual.get("anomaly_score")
        measured = [f"Score d'anomalie de la photo : {shown(score, '.3f')} sur 1. Ce score n'est pas une probabilité."] if score is not None and not unclear else []
        if visual.get("picture_role") in ("CATALOG_TRAINING_PICTURE", "NEAR_TRAINING_PICTURE"):
            measured.append("Cette photo a servi à l'entraînement du modèle : son résultat ne prouve pas sa qualité sur une nouvelle photo.")
        return ToolResult(
            tool="inspect_component_image", status="NO_EVIDENCE" if unclear else "OK",
            facts=[f"Photo : {words(visual['status']).lower()}.{label} Composant déclaré : {COMPONENTS[visual['component']].lower()}.", *measured],
            doubts=[Doubt(kind="VISUAL_AMBIGUITY", message=visual["message"] if unclear else
                          "Une ressemblance visuelle ne prouve pas la cause d'une panne.")],
            review=["La photo montre une anomalie visible."] if visual["status"] == "VISIBLE_ANOMALY" else [],
            data={"visual_status": visual["status"], "label": visual["label"], "image_sha256": visual["image_sha256"]})

    def _compare_evidence(self, diagnosis):
        fusion = self.platform.store.prediction(diagnosis, "MANUFACTURING")["fusion"]
        conflict = fusion["state"] == "POTENTIAL_CONTRADICTION"
        alone = fusion["state"] == "TABULAR_ONLY"
        return ToolResult(
            tool="compare_evidence", status="OK",
            facts=["Ce résultat repose sur les seules mesures."] if alone else [words(fusion["state"]) + ".", *fusion["notes"]],
            doubts=[Doubt(kind="SOURCES_DISAGREE", message="Les mesures et la photo se contredisent.")] if conflict else [],
            review=["Une personne qualifiée doit inspecter la machine."] if fusion["human_inspection_recommended"] else [],
            data={"state": fusion["state"], "combined_score": None})

    def _explain_diagnosis(self, diagnosis):
        prediction = self.platform.store.prediction(diagnosis, "MANUFACTURING")["prediction"]
        available = [{"mode": row["mode"], "name": row["name"], "score": row["score"],
                      "threshold": row["threshold"], "median_score": row["median_score"], "contributions": row["contributions"]}
                     for row in prediction["modes"] if row.get("contributions")]
        if not available:
            outside = prediction["status"] == "OUT_OF_DISTRIBUTION"
            message = ("Aucune explication de score retenue hors du domaine du modèle." if outside else
                       "Ce diagnostic ne contient pas de contributions calculées.")
            return ToolResult(tool="explain_diagnosis", status="NO_EVIDENCE", facts=[message],
                              doubts=[Doubt(kind="OUT_OF_DISTRIBUTION" if outside else "MISSING_DATA", message=message)],
                              review=["Un expert doit examiner les mesures hors du domaine du modèle."] if outside else [])
        facts, alerts = [], [row for row in available if row["score"] >= row["threshold"]]
        for row in sorted(alerts or available, key=lambda row: -row["score"] / row["threshold"]):  # The strongest result first, and only the alerts when there are some.
            weights = sorted((factor for factor in row["contributions"] if factor["contribution"] != 0), key=lambda factor: -abs(factor["contribution"]))
            leaders = [factor for factor in weights if abs(factor["contribution"]) >= abs(weights[0]["contribution"]) / 2]  # Two factors of the same weight are both named.
            effect = (f" Contribution{'s principales' if len(leaders) > 1 else ' principale'} : "
                      + ", ".join(f"{factor['factor']} ({shown(factor['contribution'], '+.3f')})" for factor in leaders) + "." if leaders else " Contributions nulles.")
            facts.append(f"{row['name']} : score {shown(row['score'], '.3f')} pour un seuil de {shown(row['threshold'], '.3f')}, score de référence {shown(row['median_score'], '.3f')}." + effect)
        facts.append("Les contributions de Shapley répartissent l'écart entre ce score et le score de référence, calculé aux médianes. "
                     "Elles décrivent le modèle et ne démontrent pas la cause d'une défaillance.")
        return ToolResult(tool="explain_diagnosis", status="OK", facts=facts,
                          doubts=[Doubt(kind="SCORE_NOT_PROBABILITY", message=prediction["score_semantics"])],
                          data={"diagnosis": diagnosis, "method": "Valeurs exactes de Shapley", "modes": available,
                                "package_sha256": prediction["package_sha256"]})

    def _get_diagnosis(self, diagnosis):
        saved = self.platform.store.prediction(diagnosis, "MANUFACTURING")
        prediction = saved["prediction"]
        modes = [f"{row['name']} : {words(row['status']).lower()}, score {shown(row['score'], '.3f')} pour un seuil de "
                 f"{shown(row['threshold'], '.3f')}. Ce score n'est pas une probabilité." for row in prediction["modes"]
                 if row["status"] in ("DETECTED", "UNCERTAIN")]
        for row in prediction["modes"]:  # The recorded explanation is the only link between a reading and a score.
            leaders = [factor for factor in row.get("contributions") or [] if factor["contribution"] > 0][:2]
            if row["status"] in ("DETECTED", "UNCERTAIN") and leaders:
                modes.append(f"Mesures qui augmentent le plus le score « {row['name'].lower()} » : " + ", ".join(
                    f"{factor['factor'].lower()} ({shown(factor['contribution'], '+.3f')})" for factor in leaders) + ". Elles décrivent le modèle, pas la cause.")
        for status, title in (("NOT_DETECTED", "Non prédit"), ("ABSTAINED", "Sans réponse"), ("UNSUPPORTED", "Sans modèle")):
            names = [row["name"].lower() for row in prediction["modes"] if row["status"] == status]
            modes += [f"{title} : {', '.join(names)}."] if names else []
        modes += [described(saved["record"])] if saved.get("record") else []
        modes += prediction["reasons"]
        outside = prediction["status"] == "OUT_OF_DISTRIBUTION"
        doubts = ([Doubt(kind="OUT_OF_DISTRIBUTION", message=reason) for reason in prediction["reasons"]] if outside
                  else [Doubt(kind="SCORE_NOT_PROBABILITY", message=prediction["score_semantics"])])
        return ToolResult(tool="get_diagnosis", status="OK", facts=[f"Diagnostic nº {diagnosis}. {words(prediction['status'])}.", *modes],
                          doubts=doubts, review=["Une personne qualifiée doit examiner le diagnostic."]
                          if outside or prediction["detected"] or prediction.get("uncertain") else [],
                          data={"diagnosis": diagnosis, "prediction_status": prediction["status"], "package_sha256": prediction["package_sha256"]})

    def _simulate_reading(self, diagnosis, changes):
        """The same model with supposed readings. Nothing is recorded, and the facts say that the values are supposed."""
        modes = need(self.platform.modes, "Le modèle de diagnostic industriel n'est pas installé sur cet ordinateur.")
        before = self.platform.store.prediction(diagnosis, "MANUFACTURING")["record"]
        result = modes.simulate(before, before | changes)
        fields = ", ".join(f"{LABELS[name].lower()} {quantity(name, before[name])} remplacé par {quantity(name, value)}" for name, value in changes.items())
        facts = [f"Simulation à partir du diagnostic nº {diagnosis}, rien n'est enregistré : {fields}."]
        after = {row["mode"]: row for row in result["after"]["modes"]}
        for row in result["before"]["modes"]:
            new = after.get(row["mode"])
            if row["score"] is None or not new or new["score"] is None:
                continue
            if "DETECTED" in (row["status"], new["status"]) or "UNCERTAIN" in (row["status"], new["status"]):
                facts.append(f"{row['name']} : score enregistré {shown(row['score'], '.3f')}, score simulé {shown(new['score'], '.3f')}, "
                             f"seuil {shown(new['threshold'], '.3f')}. Résultat simulé : {words(new['status']).lower()}.")
        outside = result["after"]["status"] == "OUT_OF_DISTRIBUTION"
        facts += result["after"]["reasons"] if outside else [f"Résultat simulé d'ensemble : {words(result['after']['status']).lower()}."]
        return ToolResult(tool="simulate_reading", status="OK", facts=facts, doubts=[
            Doubt(kind="ASSUMED_VALUES", message=result["limit"]), Doubt(kind="SCORE_NOT_PROBABILITY", message=result["score_semantics"])],
            review=["La valeur simulée sort du domaine du modèle."] if outside else [], data={"diagnosis": diagnosis, "changes": changes, "recorded": False})

    def _documents(self, name, answer, question):
        found = [row for row in answer["evidence"] if not guard.injected(row["snippet"])]
        cited = {row["chunk_id"] for row in answer["citations"]}
        sources = [Source(title=row["title"], page=row["page"], source_reference=row["source_reference"], text=row["snippet"],
                          exact_quote=False) for row in sorted(found, key=lambda row: row["chunk_id"] not in cited)]
        if not sources:
            message = "Les documents approuvés ne répondent pas à cette question."
            return ToolResult(tool=name, status="NO_EVIDENCE", facts=[message],
                              doubts=[Doubt(kind="NO_DOCUMENT_EVIDENCE", message=message)])
        pages = "1 passage trouvé" if len(sources) == 1 else f"{len(sources)} passages trouvés"
        reviewed = [answer["answer"]] if answer["status"] in ("VERIFIED_REFERENCE_ANSWER", "ANSWERED") else []
        nearest = f"{sources[0].title.split(' — ')[0]}, p. {sources[0].page}"
        return ToolResult(tool=name, status="OK", facts=[*reviewed, f"{pages} dans les documents approuvés. Le premier : {nearest}.",
                                                         *([] if reviewed else [f"Extrait : « {extract(sources[0].text, answer.get('translated_query') or question)} »"])],
                          sources=sources, data={"retrieval_status": answer["status"], "withheld": len(answer["evidence"]) - len(found)})

    def _retrieve_manufacturing_documents(self, question, diagnosis):
        """Search the manuals. For advice on a recorded diagnosis, its own reviewed pages come first."""
        name = "retrieve_manufacturing_documents"
        documents = need(self.platform.documents, "L'index des manuels industriels n'est pas construit sur cet ordinateur.")
        plain = guard.plain(question)
        if diagnosis is not None and (ADVICE.search(plain) or EVERYTHING.search(plain)):
            sources, checks, doubts = advice(self.platform.store.prediction(diagnosis, "MANUFACTURING"))
            if sources:
                quotes = len({(source.title, source.page, source.text) for source in sources})
                return ToolResult(tool=name, status="OK", sources=sources, doubts=doubts, data={"diagnosis": diagnosis}, facts=[
                    f"Extraits des manuels liés aux pannes de ce diagnostic : {quotes}.", *checks])
        answer = documents.query(question)
        result = self._documents(name, answer, question)
        if answer.get("retrieval_warning"):
            result.doubts.append(Doubt(kind="SERVICE_UNAVAILABLE", message=answer["retrieval_warning"]))
        if answer.get("retrieval", {}).get("experimental"):
            result.doubts.append(Doubt(kind="SCORE_NOT_PROBABILITY", message=
                "Le classement documentaire multilingue est expérimental ; ses scores ne sont pas des probabilités de pertinence."))
        if answer.get("retrieval"):
            result.data["retrieval"] = answer["retrieval"]
        return result

    # Fleet
    def _fleet(self):
        return need(self.platform.fleet, "Le modèle de surveillance de flotte n'est pas installé sur cet ordinateur.")

    def _evaluation(self, vehicle, step):
        key = vehicle, step
        if key not in self._evaluated:
            self._evaluated[key] = self._fleet().evaluate(vehicle, step)
        return self._evaluated[key]

    def _rank_vehicles(self):
        """The same order as the fleet page: the score of the last readout of each vehicle."""
        found = self._fleet().vehicles(limit=5, by_risk=True)
        limit = found["threshold"]
        return ToolResult(tool="rank_vehicles", status="OK", facts=[
            f"Scores les plus élevés au dernier relevé, sur {found['total']} véhicules, pour un seuil de revue de {shown(limit, '.4f')} : " +
            " ; ".join(f"véhicule {row['vehicle']}, {shown(row['last_score'], '.4f')}" for row in found["vehicles"]) + "."],
            doubts=[Doubt(kind="SCORE_NOT_PROBABILITY", message="Ce score classe les véhicules. Ce n'est pas une probabilité.")],
            review=["Au moins un véhicule atteint le seuil de revue."] if any(row["last_score"] >= limit for row in found["vehicles"]) else [],
            data={"vehicles": [row["vehicle"] for row in found["vehicles"]]})

    def _get_vehicle_history(self, vehicle):
        history = self._fleet().history(vehicle)
        steps, scores = history["steps"], history["risk_scores"]
        return ToolResult(tool="get_vehicle_history", status="OK", facts=[
            f"Véhicule {vehicle} : {len(steps)} relevés, du pas {shown(steps[0])} au pas {shown(steps[-1])}.",
            f"Le score de risque dépasse le seuil sur {sum(score >= history['threshold'] for score in scores)} relevés."],
            data={"vehicle": vehicle, "last_step": steps[-1], "readouts": len(steps),
                  "recorded_events": len(self.platform.store.history(vehicle))})

    def _predict_vehicle_risk(self, vehicle, step):
        result = self._evaluation(vehicle, step)
        risk, measured = result["risk"], result["risk"]["policy_evaluation"]
        doubts = [Doubt(kind="SCORE_NOT_PROBABILITY", message="Ce score classe les véhicules. Ce n'est pas une probabilité."),
                  Doubt(kind="WEAK_MODEL", message=f"Sur d'autres véhicules, {measured['true_positives']} signalés sur "
                                                   f"{measured['flagged_known']} ont eu une réparation.")]
        doubts += [Doubt(kind="OUT_OF_DISTRIBUTION" if "écarts-types" in text else "MISSING_DATA", message=text) for text in result["warnings"]]
        elevated = risk["level"] == "REVIEW"
        if elevated:
            doubts.append(Doubt(kind="SEVERITY_UNKNOWN", message="Le score ne mesure ni la gravité ni l'urgence."))
        return ToolResult(tool="predict_vehicle_risk", status="OK", doubts=doubts, facts=[
            f"Véhicule {vehicle}, pas {shown(result['observation_step'])} : score de risque {shown(risk['score'], '.4f')} "
            f"pour un seuil de revue de {shown(risk['threshold'], '.4f')}. {words(risk['level'])}."],
            review=["Le score de risque atteint le seuil de revue."] if elevated else [],
            data={"vehicle": vehicle, "step": result["observation_step"], "level": risk["level"], "score": risk["score"],
                  "threshold": risk["threshold"], "package_sha256": result["provenance"]["c1_package_sha256"]})

    def _explain_vehicle_risk(self, vehicle, step):
        """The risk score has no explanation by sensor. The Cox estimate has one, and it is named as such."""
        result = self._evaluation(vehicle, step)
        cox = result["survival"].get("cox_explanation")
        limit = "Le score de risque n'a pas d'explication par capteur : le modèle qui le calcule n'en fournit pas."
        if not cox or result["survival"]["extrapolated"]:
            return ToolResult(tool="explain_vehicle_risk", status="NO_EVIDENCE", facts=[limit + " L'estimation de survie n'est pas utilisable pour ce relevé."],
                              doubts=[Doubt(kind="MISSING_DATA", message=limit)])
        rows = [f"{row['feature']}{' (valeur manquante)' if row['missing'] else ''} ({shown(row['contribution'], '+.3f')})" for row in cox["drivers"]]
        return ToolResult(tool="explain_vehicle_risk", status="OK", facts=[
            limit, "Entrées qui font le plus varier l'estimation de survie de Cox : " + ", ".join(rows) + ". Une valeur positive avance la réparation estimée."],
            doubts=[Doubt(kind="EXPLANATION_SCOPE", message=cox["interpretation"])], data={"method": cox["method"], "drivers": cox["drivers"]})

    def _estimate_remaining_time(self, vehicle, step):
        result = self._evaluation(vehicle, step)
        left, survival = result["remaining_time"], result["survival"]
        doubts = [Doubt(kind="NOT_CALIBRATED", message="Ces estimations ne sont pas calibrées : aucun candidat n'a passé le contrôle. "
                        "Les quantiles ne sont pas un intervalle de confiance ; leur couverture individuelle n'est pas validée.")]
        last = survival["horizons"][-1]
        doubts.append(Doubt(kind="MODEL_DISAGREEMENT", message=(
            f"À {last['horizon']} pas, les deux modèles donnent {shown(last['cox_ph'], '.1%')} et {shown(last['weibull_aft'], '.1%')}, non calibrés.")))
        if survival["extrapolated"]:
            message = "Entrées inhabituelles : l'estimation est extrapolée et ne doit pas être utilisée."
            return ToolResult(tool="estimate_remaining_time", status="NO_EVIDENCE", facts=[message], review=[message],
                              doubts=[*doubts, Doubt(kind="OUT_OF_DISTRIBUTION", message=message)], data={"extrapolated": True})
        if left["beyond_observed_follow_up"]:
            doubts.append(Doubt(kind="OUT_OF_DISTRIBUTION", message="Une borne dépasse la plus longue durée observée."))
        return ToolResult(tool="estimate_remaining_time", status="OK", doubts=doubts, facts=[
            f"Temps médian avant une réparation enregistrée : {left['median']:.0f} pas, "
            f"entre {left['q10']:.0f} et {left['q90']:.0f} pas pour les quantiles à 10 et 90 %.",
            "Ce n'est pas un temps avant une panne physique."],
            data={name: left[name] for name in ("q10", "median", "q90", "calibrated")})

    def _retrieve_scania_documents(self, question):
        papers = need(self.papers, "L'index des documents de flotte n'est pas construit sur cet ordinateur.")
        return self._documents("retrieve_scania_documents", papers.query(question, use_cloud=self.remote), question)

    def _search_imported_documents(self, question):
        """Passages of the documents this person may read. Their titles and text never reach the language model."""
        answer = self.platform.library.query(question, self.context, self.user)
        sources = [Source(title=f"{row['title']} ({row['version']})", page=row["page"], source_reference=row["source_reference"],
                          text=row["snippet"], exact_quote=not row["recognised_text"]) for row in answer["evidence"]]
        if not sources:
            return ToolResult(tool="search_imported_documents", status="NO_EVIDENCE", facts=[answer["answer"]], doubts=[
                Doubt(kind="NO_DOCUMENT_EVIDENCE", message=answer["answer"])])
        count = "1 passage trouvé" if len(sources) == 1 else f"{len(sources)} passages trouvés"
        recognised = [row for row in answer["evidence"] if row["recognised_text"]]
        return ToolResult(tool="search_imported_documents", status="OK", sources=sources, facts=[f"{count} dans vos documents importés."],
                          doubts=[Doubt(kind="RECOGNISED_TEXT", message="Un passage vient d'une page numérisée. Comparez-le à l'original.")]
                          if recognised else [], data={"documents": sorted({row["document_id"] for row in answer["evidence"]})})

    # Decision case of a diagnosis
    def _route_decision(self, diagnosis, values):
        """Read the saved assessment, or save the one supplied. The rules decide the direction, never the language model."""
        case = (self.platform.assess(diagnosis, values, self.actor) if values else
                self.platform.store.prediction(diagnosis, "MANUFACTURING")).get("assessment")
        if case and case.get("context") == OWNER_INPUT and not self.user:
            raise PermissionError("Connectez-vous pour consulter cette évaluation d'impact d'exploitation.")
        if case is None:
            message = "L'impact de ce diagnostic n'est pas évalué. Renseignez l'étape « Impact et décision »."
            return ToolResult(tool="route_decision", status="NO_EVIDENCE", facts=[message], doubts=[Doubt(kind="MISSING_DATA", message=message)])
        direction, currency = case["routing"], case["currency"]
        cost, reached, economics = case["impact"]["additional_failure_consequence"], case["propagation"]["stopped_machines"], case["economics"]
        facts = [f"Orientation : {direction['label'].lower()}.", *direction["reasons"]]
        if cost:
            facts.append(f"Coût si les pannes signalées se produisent : {impact.figure(cost['base'], '')} {currency}, "
                         f"de {impact.figure(cost['low'], '')} à {impact.figure(cost['high'], '')}.")
        if reached:
            facts.append(f"Autres machines arrêtées : {reached['low']} à {reached['high']}." if reached["low"] != reached["high"]
                         else f"Autres machines arrêtées : {reached['low']}.")
        if economics:
            preferred = f" Option préférable : {OPTION_NAMES[economics['preferred']].lower()}." if economics["preferred"] else ""
            facts.append(VERDICTS[economics["verdict"]] + preferred)
        doubts = [Doubt(kind="ASSUMED_VALUES", message="Ce calcul repose uniquement sur les valeurs saisies par une personne.")]
        if case["missing"]:
            doubts.append(Doubt(kind="MISSING_DATA", message="Valeurs d'impact non fournies : " + ", ".join(
                IMPACT_FIELDS[name] for name in case["missing"]) + "."))
        return ToolResult(tool="route_decision", status="OK", facts=facts, doubts=doubts, review=["Une personne doit valider cette orientation."],
                          data={"route": direction["route"], "impact_range": direction["impact_range"], "suggested_priority": direction["suggested_priority"],
                                "verdict": economics and economics["verdict"], "preferred": economics and economics["preferred"],
                                "rules": direction["rules"], "operational_action_authorized": False})

    def _explain_term(self, question):
        ready = {"MANUFACTURING": self.platform.modes, "SCANIA": self.platform.fleet}
        purposes = ["lire un diagnostic, l'expliquer et simuler une autre mesure"] * bool(ready["MANUFACTURING"]) + [
            "lire le risque d'un véhicule et classer la flotte"] * bool(ready["SCANIA"]) + ["chercher dans les manuels"] * bool(self.platform.documents) + [
            "suivre un dossier, les priorités, le planning et le stock", "préparer une proposition ou un rapport à votre demande"]
        keys, facts = terms.explained(guard.plain(question), purposes)
        return ToolResult(tool="explain_term", status="OK" if facts else "NO_EVIDENCE", facts=facts or ["Ce terme n'est pas défini dans l'application."], data={"terms": keys})

    def _read_case_file(self, diagnosis, vehicle, step, evaluation):
        """The same case file as the page: src/dossier.py decides the steps and the next action, not the agent."""
        store = self.platform.store
        identifier = diagnosis if self.context == "MANUFACTURING" else evaluation or store.latest_evaluation(vehicle, step)
        if identifier is None:
            page = {"label": "Analyser ce relevé", "page": f"fleet/{vehicle}"}
            return ToolResult(tool="read_case_file", status="OK", data={"next": page}, facts=[
                f"Le véhicule {vehicle} n'a pas encore d'analyse enregistrée. Prochaine action : ouvrir le véhicule et analyser ce relevé. Une proposition est créée si le score atteint le seuil de revue."])
        case = dossier.case(store, self.context, identifier, bool(self.user))
        step_now = next((row for row in case["steps"] if row["state"] in ("CURRENT", "BLOCKED")), None)
        facts = [f"{case['title']}. " + (f"Étape en cours, {step_now['label'].lower()} : {step_now['detail'][:1].lower()}{step_now['detail'][1:]}." if step_now else "Toutes les étapes utiles sont terminées.")]
        if case["impact"]:
            facts.append(f"Orientation enregistrée : {case['impact']['route'].lower()}.")
        if case["proposal"]:
            row = case["proposal"]
            facts.append(f"Proposition nº {row['id']}, {row['name'][:1].lower()}{row['name'][1:]} : {words(row['status']).lower()}."
                         + ("" if row["status"] == "PENDING" else " Le nom de la personne qui a décidé se lit dans l'historique du dossier."))
        if case["order"]:
            row = case["order"]
            facts.append(f"Ordre de travail nº {row['id']} : {words(row['status']).lower()}" + (f", prévu le {datetime.fromisoformat(row['start']):%d/%m/%Y à %H:%M}." if row["start"] else ", sans date."))
        facts += [f"Une autre demande est ouverte sur le même équipement : proposition nº {row['id']}." for row in case["others"][:3]]
        if case["report"]:
            facts.append(f"Rapport nº {case['report']['id']} : " + ("à jour." if case["report"]["up_to_date"] else "plus ancien que le dossier."))
        facts.append(f"Prochaine action : {case['next']['label'][:1].lower()}{case['next']['label'][1:]}.")
        return ToolResult(tool="read_case_file", status="OK", facts=facts, data={"next": case["next"], "steps": {row["key"]: row["state"] for row in case["steps"]}},
                          review=["Une décision sur ce dossier appartient à une personne."] if case["signalled"] else [])

    def _read_priorities(self):
        """What waits for somebody, for both activities. The order is the written rule of src/dossier.py."""
        rows = dossier.attention(self.platform.store)
        if not rows:
            return ToolResult(tool="read_priorities", status="OK", facts=["Rien n'attend : aucune proposition à valider, aucun retard, aucun conflit et aucun impact à évaluer."], data={"waiting": 0})
        named = [f"{row['title'] if self.user or row['kind'] == 'NO_IMPACT' or row['context'] == 'SCANIA' else 'Équipement'} : {row['detail'][:1].lower()}{row['detail'][1:]}." for row in rows[:5]]
        more = [f"{len(rows) - 5} autres points attendent aussi."] if len(rows) > 6 else ["Un autre point attend aussi."] if len(rows) == 6 else []
        return ToolResult(tool="read_priorities", status="OK", data={"waiting": len(rows), "next": {"label": "Ouvrir le premier", "page": rows[0]["page"]}}, facts=[
            "Ordre appliqué : retards, conflits, stocks insuffisants, propositions à valider, ordres sans date, puis impacts à évaluer.", *named, *more])

    def _read_intervention_schedule(self):
        saved = self.platform.store.decision_center()
        rows = [row for row in saved if row["context"] == self.context]
        waiting = [row for row in rows if row["status"] == "PENDING"]
        active = [row for row in rows if row["work_order_status"] in ("OPEN", "IN_PROGRESS", "ON_HOLD")]
        dated = sorted(((row["work_order_plan"]["start"], row) for row in active if (row["work_order_plan"] or {}).get("start")), key=lambda item: item[0])
        facts = [f"Propositions en attente : {len(waiting)}. Ordres de travail actifs : {len(active)}, dont {len(dated)} avec une date."]
        facts += [f"Ordre nº {row['work_order_id']}, {row['equipment'] if self.user else 'équipement'} : "
                  f"le {datetime.fromisoformat(start):%d/%m/%Y à %H:%M}." for start, row in dated[:5]]
        others = [row for row in saved if row["context"] != self.context and row["work_order_status"] in ("OPEN", "IN_PROGRESS", "ON_HOLD")]
        asked = sum(row["context"] != self.context and row["status"] == "PENDING" for row in saved)
        pending = f", {asked} proposition{'s' if asked > 1 else ''} en attente" if asked else ""
        elsewhere = [f"Dans l'autre activité, {'flotte' if self.context == 'MANUFACTURING' else 'industrie'} : {len(others)} "
                     f"ordre{'s' if len(others) > 1 else ''} de travail actif{'s' if len(others) > 1 else ''}{pending}."] if others or asked else []
        clashes = sorted({row["work_order_id"] or row["id"] for row in [*waiting, *active] if row["conflicts"]})
        busy = [f"{'ordre' if row['work_order_id'] else 'proposition'} nº {row['work_order_id'] or row['id']} ({', '.join(sorted({name for item in row['conflicts'] for name in item['resources']}))})"
                for row in [*waiting, *active] if row["conflicts"]] if self.user else []
        facts.append("Aucun conflit de ressources." if not clashes else "Conflit, la même ressource est demandée au même moment : " + ", ".join(busy) + "." if busy else
                     f"{len(clashes)} interventions demandent la même ressource au même moment.")
        return ToolResult(tool="read_intervention_schedule", status="OK" if rows else "NO_EVIDENCE",
                          facts=[*(facts if rows else ["Aucune intervention n'est enregistrée pour cette activité." if elsewhere else
                                                       "Aucune intervention n'est enregistrée."]), *elsewhere],
                          review=[f"{len(clashes)} interventions demandent la même ressource au même moment."] if clashes else [],
                          data={"pending": len(waiting), "active": len(active), "conflicts": len(clashes)})

    def _check_resources(self):
        """What people declared, and what the active plans already hold. Nothing is supposed about working hours."""
        if not self.user:
            raise PermissionError("Connectez-vous pour voir les ressources.")
        rows = self.platform.store.resources()
        if not rows:
            message = "Aucune ressource n'est déclarée. Ajoutez-les dans le Centre de décisions, onglet Ressources."
            return ToolResult(tool="check_resources", status="NO_EVIDENCE", facts=[message], doubts=[Doubt(kind="MISSING_DATA", message=message)])
        facts = [f"{row['name']} : {row['left']} en stock après les plans en cours, sur {row['quantity']}." if row["kind"] == "PART" else
                 f"{row['name']} : {len(row['needed_by'])} intervention{'s' if len(row['needed_by']) > 1 else ''} en cours ou prévue"
                 f"{'s' if len(row['needed_by']) > 1 else ''}, pour {row['quantity']} disponible{'s' if row['quantity'] > 1 else ''}." for row in rows[:12]]
        short = [row["name"] for row in rows if row["kind"] == "PART" and row["left"] <= 0]
        return ToolResult(tool="check_resources", status="OK", facts=facts,
                          doubts=[Doubt(kind="ASSUMED_VALUES", message="Ces quantités ont été saisies par une personne. Vérifiez-les sur place.")],
                          review=[f"Plus de stock libre : {', '.join(short)}."] if short else [],
                          data={"declared": len(rows), "short": short})

    def _prepare_intervention_proposal(self, diagnosis, action, reason, plan):
        """Submit to the Decision Center under the name of the signed-in person. Somebody else approves."""
        result = self.platform.store.submit(diagnosis, action, reason, plan, self.user)
        return ToolResult(tool="prepare_intervention_proposal", status="OK",
                          facts=[f"Proposition nº {result['proposal_id']} : {ACTIONS[action].lower()}. Statut : en attente."],
                          review=["Un approbateur, autre que vous, doit accepter ou refuser cette proposition."],
                          data={"proposal": result["proposal_id"], "proposal_status": "PENDING"})

    # Costs, proposal and report
    def _estimate_failure_impact(self, costs):
        if costs.get("context") == OWNER_INPUT and not self.user:
            raise PermissionError("Connectez-vous pour calculer un impact d'exploitation.")
        result = impact.compare(costs)
        facts = [f"{label} : {impact.figure(value['base'], '')}{unit}, de {impact.figure(value['low'], '')} à {impact.figure(value['high'], '')}."
                 for key, label, unit in (("lost_production_units", "Unités perdues en cas de panne", ""),
                                          ("additional_failure_consequence", "Coût d'une panne", " " + result["currency"]))
                 if (value := result["failure_impact"][key])]
        return self._costs("estimate_failure_impact", result, facts or ["Les valeurs fournies ne suffisent pas à calculer l'impact d'une panne."],
                           bool(facts))

    def _compare_repair_or_replacement(self, costs):
        if costs.get("context") == OWNER_INPUT and not self.user:
            raise PermissionError("Connectez-vous pour comparer des coûts d'exploitation.")
        result = impact.compare(costs)
        facts = [f"{impact.ACTION_NAMES[row['action']].capitalize()} : coût planifié {impact.figure(row['planned_cost']['base'], '')} {result['currency']}."
                 for row in result["alternatives"] if row["planned_cost"]]
        if result["ranking"]:
            facts.append(f"Selon votre règle, l'action la moins coûteuse est : {impact.ACTION_NAMES[result['ranking'][0]]}."
                         + ("" if result["ranking_stable_over_ranges"] else " Ce classement change selon les bornes saisies."))
        else:
            facts.append("Aucun classement : il manque des valeurs, une règle de comparaison ou une seconde action possible.")
        return self._costs("compare_repair_or_replacement", result, facts, bool(result["ranking"]))

    @staticmethod
    def _costs(name, result, facts, usable):
        return ToolResult(tool=name, status="OK" if usable else "NO_EVIDENCE", facts=facts, doubts=[
            Doubt(kind="ASSUMED_VALUES", message="Ce calcul repose uniquement sur les valeurs que vous avez saisies.")],
            review=["Un choix de réparation ou de remplacement exige une validation technique."],
            data={key: result[key] for key in ("status", "ranking", "ranking_stable_over_ranges", "missing_inputs", "operational_action_authorized")})

    def _prepare_maintenance_proposal(self, vehicle, step):
        self._fleet()
        result = self.platform.evaluate(vehicle, step, self.actor)
        proposal = result["recorded_proposal"]
        if proposal is None:
            reason = ("un relevé plus récent a déjà été analysé" if result["older_than_latest"] else "le score est sous le seuil de revue")
            return ToolResult(tool="prepare_maintenance_proposal", status="NO_EVIDENCE", data={"evaluation": result["id"], "proposal": None},
                              facts=[f"Aucune proposition : {reason}."])
        return ToolResult(tool="prepare_maintenance_proposal", status="OK",
                          facts=[f"Proposition nº {proposal['id']} : inspecter le composant. Statut : {words(proposal['status']).lower()}."],
                          review=["Un approbateur doit accepter ou refuser cette proposition."] if proposal["status"] == "PENDING" else [],
                          data={"evaluation": result["id"], "proposal": proposal["id"], "proposal_status": proposal["status"]})

    def _generate_diagnostic_report(self, kind, record_id):
        if kind != self.context:
            raise PermissionError("Ce rapport appartient à l'autre activité.")
        report = self.platform.report(kind, record_id, self.actor)
        return ToolResult(tool="generate_diagnostic_report", status="OK", facts=[f"Rapport nº {report} créé."], data={"report": report})


def extract(text, question, longest=320):
    """The part of a passage that shares the most words with the question. It is copied, never rewritten."""
    wanted = {word[:6] for word in re.findall(r"[a-z]{4,}", guard.plain(question))}
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", " ".join(text.split()))
    best = max(range(len(sentences)), key=lambda i: len(wanted & {word[:6] for word in re.findall(r"[a-z]{4,}", guard.plain(sentences[i]))}))
    chosen = sentences[best]
    for following in sentences[best + 1:]:
        if len(chosen) + len(following) >= longest:
            break
        chosen += " " + following
    return chosen if len(chosen) <= longest else chosen[:longest].rsplit(" ", 1)[0] + "…"


def quantity(field, value):
    return f"{shown(value)} {UNITS[field]}" if field in UNITS else str(value)


def described(record):
    """The readings in one sentence, as they were given."""
    return "Mesures : " + ", ".join(f"{LABELS[field].lower()} {quantity(field, record[field])}" for field in LABELS if record.get(field) is not None) + "."


def ask_for(record, absent, unknown=False, unclear=(), unplaced=(), twice=()):
    """Ask for the missing readings, and say what is already kept. Nothing is filled in."""
    kept = [f"{LABELS[field].lower()} {quantity(field, record[field])}" for field in LABELS if record.get(field) is not None]
    names = [LABELS[field].lower() + (" (L, M ou H)" if field == "product_type" else " (en kelvins ou en °C)" if field.endswith("_K") else f" (en {UNITS[field]})")
             for field in LABELS if LABELS[field] in absent]
    text = f"J'ai noté : {', '.join(kept)}. " if kept else ""
    text += f"Pour lancer le diagnostic, il me manque : {', '.join(names)}."
    if twice:
        text += f" Vous donnez deux valeurs pour : {', '.join(LABELS[field].lower() for field in twice)}. Laquelle faut-il garder ?"
    if unplaced and not unclear:
        text += f" Je n'ai pas su à quelle mesure rattacher : {' ; '.join(unplaced)}. Nommez-la, par exemple « température de l'air 298 K »."
    if unclear:
        text += f" Précisez l'unité, kelvins ou °C, pour : {', '.join(LABELS[field].lower() for field in unclear)}."
    return text + (" Sans ces valeurs, le modèle ne peut pas répondre et je n'en suppose aucune. Je garde le reste : complétez quand vous les aurez."
                   if unknown else " Répondez ici, en une ou plusieurs fois.")


def missing_readings(record):
    """French names of the readings still to supply. Raises when a supplied value is invalid."""
    return [LABELS[field] for field in validate(record)]
