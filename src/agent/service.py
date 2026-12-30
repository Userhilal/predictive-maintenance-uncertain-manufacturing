"""Run one agent request, keep its record and describe what is really running."""
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src import groq_settings

from . import guard, planner
from .graph import build
from .llm import POLICY
from .tools import CATALOG, ON_REQUEST

MODES = {
    "LLM_AGENT": "Réponse rédigée avec Groq. Les résultats viennent de ce poste, et chaque phrase est comparée aux résultats qu'elle cite.",
    "DETERMINISTIC": "Orchestration par règles : aucun modèle de langage n'a servi à cette réponse.",
    "DEGRADED": "Le modèle de langage n'a pas répondu correctement. Les règles ont pris le relais.",
}
UNAVAILABLE_MODEL = {
    "FREE_PLAN_NOT_CONFIRMED": "Le plan gratuit Groq doit être confirmé pour activer l'assistance distante.",
    "CREDENTIALS_MISSING": "La clé du compte Groq n'est pas configurée sur le serveur.",
    "MODEL_NOT_AVAILABLE_TO_ACCOUNT": "Le modèle Groq sélectionné est absent du catalogue de ce compte.",
    "MODEL_NOT_CONFIGURED": "Aucun modèle Groq n'est choisi sur le serveur.",
    "PROVIDER_UNAVAILABLE": "Le serveur n'a pas pu consulter le catalogue de Groq.",
    "PAUSED_AFTER_ERROR": "Groq n'a pas répondu correctement. Les envois reprennent dans une minute.",
}
NOT_LOADED = "Une clé Groq est enregistrée sur ce poste, mais ce serveur a démarré sans elle. Relancez la plateforme pour l'activer."
LABELS = {"question": "la question", "record": "les mesures", "vehicle": "le numéro du véhicule", "step": "le pas", "costs": "les coûts",
          "assessment": "les valeurs d'impact", "action": "l'intervention", "reason": "le motif", "plan": "la planification",
          "parent_run": "la demande précédente", "memory": "le contexte de la conversation"}
READINGS = ("product_type", "air_temperature_K", "process_temperature_K", "rotational_speed_rpm", "torque_Nm", "tool_wear_min")
EARLIER = 3  # Previous questions given to the remote model, only those sent with consent.


class Memory(BaseModel):
    """What a conversation keeps, for each activity. It holds references and readings, never a result."""
    model_config = ConfigDict(extra="forbid", strict=True)
    context: Literal["MANUFACTURING", "SCANIA"] | None = None
    diagnosis: int | None = Field(default=None, ge=1)
    readings: dict[Literal[READINGS], float | int | str] = {}
    vehicle: int | None = Field(default=None, ge=0)
    step: float | int | None = None
    evaluation: int | None = Field(default=None, ge=1)
    awaiting_vehicle: bool = False
    ranking: list[int] = Field(default=[], max_length=5)  # The vehicles of the last ranking, for « le premier ».
    earlier: list[str] = Field(default=[], max_length=EARLIER)


class Opened(BaseModel):
    """The case that the person has just opened on another page. It says what « ce diagnostic » means, and gives no instruction."""
    model_config = ConfigDict(extra="forbid", strict=True)
    diagnosis: int | None = Field(default=None, ge=1)
    vehicle: int | None = Field(default=None, ge=0)
    step: float | int | None = None
    evaluation: int | None = Field(default=None, ge=1)


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    question: str = Field(min_length=1, max_length=600)
    parent_run: int | None = Field(default=None, ge=1, lt=10**15)
    context: Literal["MANUFACTURING", "SCANIA"] | None = None
    record: dict[str, Any] | None = None
    diagnosis: int | None = Field(default=None, ge=1)
    image_id: str | None = None
    component: str | None = None
    vehicle: int | None = Field(default=None, ge=0)
    step: float | None = None
    evaluation: int | None = Field(default=None, ge=1)
    costs: dict[str, Any] | None = None
    assessment: dict[str, Any] | None = None
    action: str | None = None
    reason: str | None = None
    plan: dict[str, Any] | None = None
    propose: bool = False
    report: bool = False
    cloud_consent: bool = False
    opened: Opened | None = None
    memory: Memory | None = None  # Sent back by the browser of a visitor, whose conversation is not kept here.


def memory_of(run):
    """The memory of a saved run, including those recorded before it existed."""
    kept = run.get("continuation", {})
    if "memory" in kept:
        return Memory(**kept["memory"])
    links = run.get("links", {})
    return Memory(context=run.get("context"), diagnosis=links.get("diagnosis"), readings=kept.get("pending_readings") or {},
                  vehicle=links.get("vehicle"), step=kept.get("step"), evaluation=links.get("evaluation"))


def turned_to(memory, opened):
    """The memory once a case is opened: it becomes the subject, and what concerned the previous one is forgotten."""
    kept = memory.model_dump()
    if opened.diagnosis:
        kept |= {"context": "MANUFACTURING", "diagnosis": opened.diagnosis, "readings": {}}
    elif opened.vehicle is not None:
        kept |= {"context": "SCANIA", "vehicle": opened.vehicle, "step": opened.step, "evaluation": opened.evaluation, "awaiting_vehicle": False}
    return Memory(**kept)


def resume_request(request, memory, record_of, weak=False):
    """Complete a request with what the conversation already holds. What the person writes now always wins.

    `record_of` reads the readings of a saved diagnosis. `weak` is a case that was only opened: it never completes a set of readings.
    """
    request = request | {"follow_up": True, "earlier": memory.earlier}
    known, text = planner.rules(request), guard.plain(request["question"])
    if known["mixed"] or memory.context is None or known["general"]:
        return request, []
    subject = known["context"] or ("MANUFACTURING" if planner.PICTURE.search(text) else memory.context)
    inherited = {} if known["context"] else {"context": subject}
    if subject == "MANUFACTURING" and not request["diagnosis"] and not request["image_id"]:
        if memory.readings:
            missing = [field for field in READINGS if field not in memory.readings]
            supposes = planner.WHAT_IF.search(text)  # Without any result to simulate, a supposed value is one more value given.
            asks = not supposes and ("?" in text or planner.HOW.search(text))
            given, unclear = ({}, []) if asks else guard.completion(request["question"], missing)
            given |= known["record"]
            unknown = bool(planner.UNKNOWN.search(text))
            # The agent has just asked for readings. A figure it cannot place, or a question about nothing else, brings the same request again.
            lost = not asks and guard.unplaced(request["question"], given)
            idle = asks and not known["fixed"] and not any(pattern.search(text) for pattern in (*planner.WORDS.values(), *planner.OTHER_SUBJECTS))
            if given or unclear or unknown or lost or idle or planner.PREDICT.search(text) and not asks:
                inherited |= {"record": memory.readings | given, "unknown": unknown, "unclear": unclear}
        elif not known["record"] and memory.diagnosis:
            inherited["diagnosis"] = memory.diagnosis
        elif memory.diagnosis and len(known["record"]) < len(READINGS):  # « Et avec un couple de 45 Nm ? »
            if planner.WHAT_IF.search(text):
                inherited["diagnosis"] = memory.diagnosis
            elif not weak:
                inherited |= {"record": record_of(memory.diagnosis) | known["record"], "base": memory.diagnosis}
    if subject == "SCANIA":
        vehicle = known["vehicle"]
        if vehicle is None and memory.awaiting_vehicle and (alone := re.fullmatch(r"\W*(?:le |c'est le |n[o°]? ?|numero )?(\d{1,9})\W*", text)):
            inherited["vehicle"] = vehicle = int(alone[1])
        elif vehicle is None and memory.ranking and (named := planner.ORDINAL.search(text)) and planner.RANKS[named[1]] < len(memory.ranking):
            inherited["vehicle"] = vehicle = memory.ranking[planner.RANKS[named[1]]]
        elif vehicle is None and memory.vehicle is not None and not planner.RANK.search(text):
            inherited["vehicle"] = vehicle = memory.vehicle
        if vehicle is not None and vehicle == memory.vehicle:
            if known["step"] is None and memory.step is not None:
                inherited["step"] = memory.step
            if request["evaluation"] is None and known["step"] in (None, memory.step) and memory.evaluation:
                inherited["evaluation"] = memory.evaluation
    return request | inherited, [name for name in inherited if name not in ("unknown", "unclear")]


def remember(memory, request, state, consent):
    """The memory after this request. The subject of the other activity is kept for a later question."""
    kept, context, results = memory.model_dump(), state.get("context"), state["results"]
    if consent and state["status"] != "REFUSED":
        kept["earlier"] = [*memory.earlier, request["question"]][-EARLIER:]
    if context is None or state.get("plan", {}).get("general"):
        return Memory(**kept)
    kept["ranking"] = next((row.data["vehicles"] for row in results if row.tool == "rank_vehicles" and row.status == "OK"), kept["ranking"])
    kept["context"] = context
    if context == "MANUFACTURING":
        if state.get("diagnosis"):
            kept |= {"diagnosis": state["diagnosis"], "readings": {}}
        elif state.get("pending_readings"):
            kept["readings"] = state["pending_readings"]
    else:
        kept["awaiting_vehicle"] = state.get("vehicle") is None and "Numéro du véhicule" in state["missing"]
        if state.get("vehicle") is not None:
            if any(row.tool == "get_vehicle_history" and row.status == "INVALID_INPUT" for row in results):
                return Memory(**kept)  # A number that names no vehicle does not become the subject of the conversation.
            read = any(row.tool == "get_vehicle_history" and row.status == "OK" for row in results)
            same = state["vehicle"] == memory.vehicle
            kept |= {"vehicle": state["vehicle"], "step": state.get("step") if read or same and state.get("step") == memory.step else None,
                     "evaluation": state.get("evaluation") or (request["evaluation"] if same else None)}
    return Memory(**kept)


class Agent:
    def __init__(self, platform, evidence=None, papers=None, model=None):
        self.services, self.model = (platform, evidence, papers), model

    def status(self):
        model = self.model.status() if self.model else None
        mode = "DETERMINISTIC" if model is None else "LLM_AGENT" if model["available"] else "DEGRADED"
        platform, evidence, papers = self.services
        ready = {"predict_failure_modes": platform.modes, "predict_binary_failure": evidence and evidence.ai4i,
                 "inspect_component_image": platform.inspector, "compare_evidence": platform.modes, "route_decision": platform.modes, "prepare_intervention_proposal": platform.modes,
                 "retrieve_manufacturing_documents": platform.documents, "retrieve_scania_documents": papers,
                 **dict.fromkeys(("rank_vehicles", "get_vehicle_history", "predict_vehicle_risk", "estimate_remaining_time",
                                  "explain_vehicle_risk", "prepare_maintenance_proposal"), platform.fleet)}
        ready["simulate_reading"] = platform.modes
        saved = (model is None or model["state"] == "CREDENTIALS_MISSING") and groq_settings.FILE.is_file()
        description = NOT_LOADED if saved else MODES[mode] if mode != "DEGRADED" else UNAVAILABLE_MODEL[model["state"]] + " Les règles locales restent disponibles."
        return {"status": "AGENT_AVAILABLE", "mode": mode, "description": description, "llm": model, "key_saved_but_not_loaded": saved, "framework": "LangGraph", "tools": [
            {"name": name, "contexts": contexts, "purpose": purpose, "available": ready.get(name, True) is not None,
             "writes_a_record": writes, "only_on_request": name in ON_REQUEST}
            for name, (contexts, _, writes, purpose) in CATALOG.items()]}

    def ask(self, payload, actor, user=None):
        """`user` is the signed-in person, or None. A proposal and an internal document need one."""
        try:
            request = Request(**payload) if isinstance(payload, dict) else None
        except (ValidationError, TypeError) as exc:
            fields = {str(error["loc"][0]) for error in exc.errors() if error["loc"]} if isinstance(exc, ValidationError) else set()
            raise ValueError("Vérifiez " + (", ".join(sorted(LABELS.get(name, name) for name in fields)) or "la demande") + ".") from None
        if request is None or not request.question.strip():
            raise ValueError("Écrivez une question.")
        store = self.services[0].store
        effective, reused, memory = request.model_dump(exclude={"memory", "opened"}), [], request.memory or Memory()
        if effective["diagnosis"] is None:
            effective["diagnosis"] = guard.diagnosis(request.question)
        if request.parent_run is not None:
            if not user or user["username"] != actor:
                raise PermissionError("Connectez-vous pour continuer une demande enregistrée.")
            memory = memory_of(store.agent_run(request.parent_run, actor))
        if request.opened:
            memory = turned_to(memory, request.opened)
        effective["no_subject"] = memory.context is None
        if memory != Memory():
            effective, reused = resume_request(effective, memory, lambda diagnosis: store.prediction(diagnosis, "MANUFACTURING")["record"], bool(request.opened))
        elif effective["diagnosis"]:  # « Diagnostic 3 avec un couple de 45 Nm » is a new prediction from the same readings.
            written = guard.readings(request.question)
            if written and not planner.rules(effective)["mixed"] and not planner.WHAT_IF.search(guard.plain(request.question)):
                base = effective["diagnosis"]
                effective |= {"record": store.prediction(base, "MANUFACTURING")["record"] | written, "diagnosis": None, "base": base, "context": "MANUFACTURING"}
        # A configured key is not a permission to send the question of a person.
        remote = self.model if request.cloud_consent and self.model is not None and self.model.client is not None else None
        state = build(self.services, remote, actor, user).invoke(
            {"request": effective, "results": [], "trace": [], "missing": []}, {"recursion_limit": 16})
        llm, results = state["llm"], state["results"]
        # What really ran for this request, not what is configured.
        mode = "LLM_AGENT" if llm["planned"] or llm["wrote"] else "DEGRADED" if llm["problem"] else "DETERMINISTIC"
        reasons = list(dict.fromkeys(reason for row in results for reason in row.review))
        run = {
            "question": request.question, "context": None if state.get("plan", {}).get("general") else state.get("context"), "status": state["status"], "mode": mode, "mode_description": MODES[mode],
            "parent_run": request.parent_run, "reused": reused,
            "answer": state["answer"], "author": state["author"], "composition": state.get("composition"),
            "plan": {key: value for key, value in state.get("plan", {}).items() if key in ("planner", "tools", "proposed", "proposed_context")},
            "llm": llm | {"cloud_consent": request.cloud_consent, "remote_blocked": self.model is not None and remote is None}
            | ({"provider": self.model.provider, "model": self.model.model, "response_policy": POLICY} if self.model else {}),
            "results": [row.model_dump() for row in results],
            "sources": [source.model_dump() for row in results for source in row.sources][:12],
            "uncertainty": state.get("uncertainty") or {"level": "NOT_ASSESSED", "rule": "Aucun résultat n'a été produit.", "items": []},
            "missing": state["missing"], "human_review": {"required": bool(reasons), "reasons": reasons},
            "links": {"next": next((row.data["next"] for row in results if row.data.get("next")), None), "diagnosis": state.get("diagnosis"), "evaluation": state.get("evaluation") or
                      (effective["evaluation"] if "evaluation" in reused else None), "vehicle": state.get("vehicle"),
                      "report": next((row.data["report"] for row in results if row.data.get("report")), None),
                      "proposal": next((row.data["proposal"] for row in results if row.data.get("proposal")), None)},
            "trace": state["trace"], "acted_on_equipment": False}
        kept = remember(memory, effective, state, remote is not None).model_dump()
        # The visitors share one name, so their conversation stays in their browser and is not recorded.
        identifier = store.record_agent_run(run | {"continuation": {"memory": kept} if user else {}}, actor)
        return run | {"id": identifier, "memory": kept}


def diagram():
    """The compiled graph as Mermaid text, for the documentation."""
    return build((None, None, None), None, "documentation").get_graph().draw_mermaid()
