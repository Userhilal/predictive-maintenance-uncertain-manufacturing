"""Run one agent request, keep its record and describe what is really running."""
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import guard, planner
from .graph import build
from .tools import CATALOG, ON_REQUEST

MODES = {
    "LLM_AGENT": "Agent assisté par Groq : il propose le plan ou l'ordre des faits. Les faits et la réponse viennent de ce poste.",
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
LABELS = {"question": "la question", "record": "les mesures", "vehicle": "le numéro du véhicule", "step": "le pas", "costs": "les coûts",
          "assessment": "les valeurs d'impact", "action": "l'intervention", "reason": "le motif", "plan": "la planification",
          "parent_run": "la demande précédente"}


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


def resume_request(request, previous):
    """Recover only contextual references and the readings awaiting completion."""
    known = planner.rules(request)
    context = previous.get("context")
    if (previous["status"] == "REFUSED" or context is None or known["mixed"]
            or known["context"] not in (None, context)):
        return request, []
    links, memory = previous.get("links", {}), previous.get("continuation", {})
    inherited = {}
    if not request["context"]:
        inherited["context"] = context
    if context == "MANUFACTURING" and not request["diagnosis"] and not request["image_id"]:
        if known["record"] and memory.get("pending_readings"):
            inherited["record"] = memory["pending_readings"] | known["record"]
        elif not known["record"] and links.get("diagnosis"):
            inherited["diagnosis"] = links["diagnosis"]
    if context == "SCANIA":
        vehicle = links.get("vehicle")
        if known["vehicle"] is None and vehicle is not None:
            inherited["vehicle"] = vehicle
        if vehicle is not None and known["vehicle"] in (None, vehicle):
            if known["step"] is None and memory.get("step") is not None:
                inherited["step"] = memory["step"]
            if request["evaluation"] is None and known["step"] in (None, memory.get("step")) and links.get("evaluation"):
                inherited["evaluation"] = links["evaluation"]
    return request | inherited, list(inherited)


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
                                  "prepare_maintenance_proposal"), platform.fleet)}
        description = MODES[mode] if mode != "DEGRADED" else UNAVAILABLE_MODEL[model["state"]] + " Les règles locales restent disponibles."
        return {"status": "AGENT_AVAILABLE", "mode": mode, "description": description, "llm": model, "framework": "LangGraph", "tools": [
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
        effective, reused = request.model_dump(), []
        if effective["diagnosis"] is None:
            effective["diagnosis"] = guard.diagnosis(request.question)
        if request.parent_run is not None:
            if not user or user["username"] != actor:
                raise PermissionError("Connectez-vous pour continuer une demande enregistrée.")
            previous = store.agent_run(request.parent_run, actor)
            effective, reused = resume_request(effective, previous)
        # A configured key is not a permission to send the question of a person.
        remote = self.model if request.cloud_consent and self.model is not None and self.model.client is not None else None
        state = build(self.services, remote, actor, user).invoke(
            {"request": effective, "results": [], "trace": [], "missing": []}, {"recursion_limit": 16})
        llm, results = state["llm"], state["results"]
        # What really ran for this request, not what is configured.
        mode = "LLM_AGENT" if llm["planned"] or llm["ordered"] else "DEGRADED" if llm["problem"] else "DETERMINISTIC"
        reasons = list(dict.fromkeys(reason for row in results for reason in row.review))
        run = {
            "question": request.question, "context": state.get("context"), "status": state["status"], "mode": mode, "mode_description": MODES[mode],
            "parent_run": request.parent_run, "reused": reused,
            "answer": state["answer"], "author": state["author"],
            "plan": {key: value for key, value in state.get("plan", {}).items() if key in ("planner", "tools", "proposed", "proposed_context")},
            "llm": llm | {"cloud_consent": request.cloud_consent, "remote_blocked": self.model is not None and remote is None}
            | ({"provider": self.model.provider, "model": self.model.model, "response_policy": "extractive_fact_selection"} if self.model else {}),
            "results": [row.model_dump() for row in results],
            "sources": [source.model_dump() for row in results for source in row.sources][:12],
            "uncertainty": state.get("uncertainty") or {"level": "NOT_ASSESSED", "rule": "Aucun résultat n'a été produit.", "items": []},
            "missing": state["missing"], "human_review": {"required": bool(reasons), "reasons": reasons},
            "links": {"diagnosis": state.get("diagnosis"), "evaluation": state.get("evaluation") or
                      (effective["evaluation"] if "evaluation" in reused else None), "vehicle": state.get("vehicle"),
                      "report": next((row.data["report"] for row in results if row.data.get("report")), None),
                      "proposal": next((row.data["proposal"] for row in results if row.data.get("proposal")), None)},
            "trace": state["trace"], "acted_on_equipment": False}
        verified_step = "step" in reused or any(row.tool == "get_vehicle_history" and row.status == "OK" for row in results)
        continuation = {"step": state.get("step") if verified_step else None}
        if user and state.get("pending_readings"):
            continuation["pending_readings"] = state["pending_readings"]
        identifier = store.record_agent_run(run | {"continuation": continuation}, actor)
        return run | {"id": identifier}


def diagram():
    """The compiled graph as Mermaid text, for the documentation."""
    return build((None, None, None), None, "documentation").get_graph().draw_mermaid()
