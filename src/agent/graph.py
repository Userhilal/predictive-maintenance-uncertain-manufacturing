"""The agent workflow as a LangGraph state graph.

    guard -> understand -> collect -> analyse -> search_documents -> impact -> route -> prepare -> assess_uncertainty -> respond

Each middle step runs only when the plan needs it. A refusal, an unclear request or missing data goes
straight to `respond`, which returns to the user.
Models, thresholds, facts and refusals stay in Python. The language model may only suggest read-only tools and
write sentences from the facts, which are checked one by one.
"""
import operator
import os
from time import perf_counter
from typing import Annotated, Any, TypedDict

# LangGraph can send traces to a cloud service when these are set. Nothing leaves this computer.
os.environ.update(LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false")

from langgraph.graph import END, START, StateGraph  # noqa: E402
from src.rag.groq import GroqError  # noqa: E402

from . import guard, planner  # noqa: E402
from .tools import Doubt, Toolbox, ToolResult, ask_for, missing_readings  # noqa: E402
from .writing import left_out  # noqa: E402

UNCERTAINTY = {
    "HIGH": "Élevée : une donnée manque, sort du domaine connu, se contredit, ou un modèle n'a pas répondu.",
    "MODERATE": "Modérée : des résultats existent, avec les limites indiquées.",
    "DOCUMENTED": "Documentaire : les passages sont exacts. Vérifiez qu'ils s'appliquent à votre équipement.",
    "NOT_ASSESSED": "Non évaluée : aucun résultat n'a été produit.",
}
SERIOUS = {"MISSING_DATA", "OUT_OF_DISTRIBUTION", "MODEL_DISAGREEMENT", "SOURCES_DISAGREE", "SERVICE_UNAVAILABLE"}
DOCUMENTS = {"MANUFACTURING": "retrieve_manufacturing_documents", "SCANIA": "retrieve_scania_documents"}
IMPORTED = "search_imported_documents"
QUOTED = {*DOCUMENTS.values(), IMPORTED}
SUBMIT = ("prepare_maintenance_proposal", "prepare_intervention_proposal", "generate_diagnostic_report")
READS = ("read_case_file", "read_priorities", "read_intervention_schedule", "check_resources")
COSTS = ("estimate_failure_impact", "compare_repair_or_replacement")
FLEET = ("get_vehicle_history", "predict_vehicle_risk", "explain_vehicle_risk", "estimate_remaining_time", "prepare_maintenance_proposal")
ANALYSIS = ("predict_failure_modes", "simulate_reading", "inspect_component_image", "compare_evidence", "explain_diagnosis", "get_diagnosis", "rank_vehicles", "explain_term", *FLEET)
# How the agent asks for what a tool needs. The other names are listed as they are.
ASKED = {
    "Diagnostic enregistré": "De quel diagnostic s'agit-il ? Donnez son numéro, ou ouvrez-le puis revenez ici.",
    "Diagnostic enregistré avec sa photo": "Une photo se lit avec son diagnostic. Donnez le numéro du diagnostic, ou ouvrez-le puis revenez ici.",
    "Numéro du véhicule": "De quel véhicule s'agit-il ? Donnez son numéro.",
}
# The consent of a request covers the question and the results of the models. Quotations of the manuals, people, stocks, dates and amounts stay here.
SHARED = set(ANALYSIS) - {"prepare_maintenance_proposal", "explain_term"}


def _remote_problem(stage, exc):
    if isinstance(exc, GroqError) and exc.status == 429:
        return f"{stage} : quota Groq atteint"
    if isinstance(exc, GroqError):
        return f"{stage} : service Groq indisponible ou réponse incomplète"
    return f"{stage} : réponse structurée invalide"


def valid(name, value):
    try:
        missing_readings({name: value})
    except ValueError:
        return False
    return True


class State(TypedDict, total=False):
    request: dict[str, Any]
    status: str
    context: str | None
    plan: dict[str, Any]
    todo: list[str]
    record: dict[str, Any]
    pending_readings: dict[str, Any] | None
    vehicle: int | None
    step: float | None
    diagnosis: int | None
    evaluation: int | None
    missing: list[str]
    message: str
    results: Annotated[list[ToolResult], operator.add]
    trace: Annotated[list[dict[str, Any]], operator.add]
    uncertainty: dict[str, Any]
    answer: str
    author: str
    composition: dict[str, Any]
    llm: dict[str, Any]


def build(services, model, actor, user=None):
    """Compile the graph for one request. `services` is (platform, evidence, papers)."""
    box = {}

    def tools(state):
        if state["context"] not in box:
            box[state["context"]] = Toolbox(*services, state["context"], actor, user, remote=model is not None)
        return box[state["context"]]

    def node(function):
        def timed(state):
            started = perf_counter()
            update = function(state) or {}
            note = update.pop("note", "")
            return update | {"trace": [{"node": function.__name__, "ms": round((perf_counter() - started) * 1000), "note": note}]}
        return timed

    def guard_request(state):
        question = state["request"]["question"]
        if guard.injected(question):
            return {"status": "REFUSED", "note": "consigne suspecte", "message":
                    "Cette demande contient une consigne qui cherche à changer mes règles. Je ne l'ai pas suivie. Reformulez votre question."}
        refusal = guard.forbidden(question)
        return {"status": "REFUSED", "message": refusal, "note": "action réservée à une personne"} if refusal else {"status": "RUNNING"}

    def understand(state):
        request = state["request"]
        rules = planner.rules(request)
        plan, llm = rules | {"planner": "RULES"}, {"planned": False, "wrote": False, "problem": None}
        if model is not None and planner.undecided(rules):
            try:
                context, names = model.plan(request["question"], rules["known"], request.get("earlier", ()))
                plan = planner.merge(rules, context, names)
                llm["planned"] = True
            except (GroqError, ValueError, OSError) as exc:
                llm["problem"] = _remote_problem("planification", exc)
        if plan["general"]:  # A definition or a greeting belongs to no activity. The toolbox needs one, and the conversation keeps its own.
            return {"plan": plan, "llm": llm, "context": plan["context"] or "MANUFACTURING", "todo": plan["tools"], "record": {}, "vehicle": rules["vehicle"],
                    "step": rules["step"], "diagnosis": request.get("diagnosis"), "note": "RULES : explain_term"}
        if plan["context"] is None:
            return {"plan": plan, "llm": llm, "context": None, "status": "NEEDS_INPUT", "missing": ["Activité concernée"], "message": (
                plan["clarify"] or "Je réponds sur un diagnostic, un véhicule, les interventions ou les manuels de maintenance. Précisez ce que vous voulez savoir.")}
        return {"plan": plan, "llm": llm, "context": plan["context"], "todo": plan["tools"], "record": rules["record"],
                "vehicle": rules["vehicle"], "step": rules["step"], "diagnosis": request.get("diagnosis"),
                "note": f"{plan['planner']} : {', '.join(plan['tools']) or 'aucun outil'}"}

    def collect(state):
        """Check that each planned tool has its inputs. Ask for what is missing, never fill it in."""
        todo, missing, message, absent = list(state["todo"]), [], state["plan"]["hint"], []
        confirmation = state["plan"]["confirmation"]
        pending = None

        def drop(names, wanted):
            nonlocal todo
            dropped = [name for name in todo if name in names]
            todo = [name for name in todo if name not in names]
            # A tool proposed only by the language model is not worth a question to the user.
            missing.extend(wanted if set(dropped) & set(state["plan"]["required"]) else [])

        if "predict_failure_modes" in todo:
            twice = [name for name in guard.doubled(state["request"]["question"])]
            given = {name: value for name, value in state["record"].items() if name not in twice}
            try:
                absent = missing_readings(given)
            except ValueError as exc:
                absent, message = [], " ".join(filter(None, [message, str(exc)]))
                drop({"predict_failure_modes"}, ["Mesure à corriger"])
                pending = {name: value for name, value in given.items() if valid(name, value)}
            if absent:
                pending = given
                drop({"predict_failure_modes"}, absent)
                drop({"explain_diagnosis"}, [])  # It explains the result that these readings would give.
                message = " ".join(filter(None, [message, ask_for(pending, absent, state["request"].get("unknown"), state["request"].get("unclear", ()),
                                                                     [] if twice else guard.unplaced(state["request"]["question"], pending), twice)]))
        if state["diagnosis"] is None and "predict_failure_modes" not in todo:
            drop({"inspect_component_image", "compare_evidence"}, ["Diagnostic enregistré avec sa photo"])
            if state["context"] == "MANUFACTURING":
                drop({"read_case_file"}, ["Diagnostic enregistré"])
            drop({"explain_diagnosis", "get_diagnosis", "simulate_reading", "route_decision", "prepare_intervention_proposal"}, ["Diagnostic enregistré"])
        wanted = [label for label, name in (("Intervention à proposer", "action"), ("Motif de la proposition", "reason"),
                                            ("Priorité, et date si elle est connue", "plan")) if not state["request"].get(name)]
        if wanted:
            drop({"prepare_intervention_proposal"}, wanted)
        if state["vehicle"] is None:
            drop(set(FLEET), ["Numéro du véhicule"])
        if not state["request"].get("costs"):
            drop(set(COSTS), ["Coûts et durées de chaque action, avec leur source"])
        missing = list(dict.fromkeys(missing))
        if "Diagnostic enregistré avec sa photo" in missing:  # One question is enough for one diagnosis.
            missing = [name for name in missing if name != "Diagnostic enregistré"]
        others = [name for name in missing if name not in {*absent, "Mesure à corriger"}]
        questions = [ASKED[name] for name in others if name in ASKED]
        listed = [name for name in others if name not in ASKED]
        questions += ["Il manque : " + ", ".join(listed).lower() + "."] if listed else []
        message = " ".join(filter(None, [message, *questions]))
        if confirmation:
            message = " ".join(filter(None, [message, *confirmation])) + "."
            missing.extend(confirmation)
        update = {"todo": todo, "missing": missing, "pending_readings": pending, "note": ", ".join(missing)}
        if not todo:
            text = message or "Aucun outil ne correspond à cette demande. Décrivez une machine, un véhicule ou une question de maintenance."
            update |= {"status": "NEEDS_INPUT", "message": text}
        elif message:
            update["message"] = message
        return update

    def analyse(state):
        """Call the prediction models, then the picture, on the same recorded diagnosis."""
        call, todo, update, results = tools(state).call, state["todo"], {}, []
        if "explain_term" in todo:
            results.append(call("explain_term", question=state["request"]["question"]))
        if "predict_failure_modes" in todo:
            result = call("predict_failure_modes", record=state["record"])
            results.append(result)
            if result.status == "OK":
                update["diagnosis"] = result.data["diagnosis"]
            elif result.status == "UNAVAILABLE":  # The historical model answers a narrower question. It is named as such.
                results.append(call("predict_binary_failure", record=state["record"]))
        diagnosis = update.get("diagnosis", state["diagnosis"])
        if "simulate_reading" in todo and diagnosis is not None:
            results.append(call("simulate_reading", diagnosis=diagnosis, changes=state["plan"]["supposed"]))
        if "get_diagnosis" in todo and diagnosis is not None:
            results.append(call("get_diagnosis", diagnosis=diagnosis))
        if "inspect_component_image" in todo and diagnosis is not None:
            request = state["request"]
            results.append(call("inspect_component_image", diagnosis=diagnosis, image_id=request.get("image_id"),
                                component=request.get("component") or "unknown"))
            if results[-1].data.get("visual_status") and "compare_evidence" not in todo:
                todo = [*todo, "compare_evidence"]
        if "compare_evidence" in todo and diagnosis is not None:
            results.append(call("compare_evidence", diagnosis=diagnosis))
        if "explain_diagnosis" in todo:
            results.append(call("explain_diagnosis", diagnosis=diagnosis) if diagnosis is not None else ToolResult(
                tool="explain_diagnosis", status="NO_EVIDENCE", facts=["Aucune explication : le diagnostic n'a pas abouti."]))
        if "rank_vehicles" in todo:
            results.append(call("rank_vehicles"))
        step = state["step"]
        if set(todo) & set(FLEET):
            history = call("get_vehicle_history", vehicle=state["vehicle"])
            results.append(history)
            step = history.data.get("last_step") if step is None else step
            for name in ("predict_vehicle_risk", "explain_vehicle_risk", "estimate_remaining_time"):
                if name in todo and history.status == "OK":
                    results.append(call(name, vehicle=state["vehicle"], step=float(step)))
        return update | {"results": results, "step": step, "note": ", ".join(f"{row.tool}={row.status}" for row in results)}

    def documents(state):
        """The reference documents, then those imported by the users when this person can read at least one."""
        names, platform = [DOCUMENTS[state["context"]]], services[0]
        if platform.library.holds(state["context"], user):
            names.append(IMPORTED)
        recorded = {DOCUMENTS["MANUFACTURING"]: {"diagnosis": state["diagnosis"]}}
        results = [tools(state).call(name, question=state["request"]["question"], **recorded.get(name, {})) for name in names]
        return {"results": results, "note": ", ".join(f"{row.tool}={row.status}" for row in results)}

    def uncertainty(state):
        """Keep each kind of doubt apart, and derive one readable level by a fixed rule."""
        results = state.get("results", [])
        doubts = [doubt for result in results for doubt in result.doubts]
        if state.get("missing"):
            doubts.append(Doubt(kind="MISSING_DATA", message="Non fourni : " + ", ".join(state["missing"]).lower() + "."))
        useful = [row for row in results if row.status == "OK"]
        level = ("NOT_ASSESSED" if not useful else
                 "HIGH" if {doubt.kind for doubt in doubts} & SERIOUS or any(row.status == "ERROR" for row in results) else
                 "DOCUMENTED" if all(row.tool in QUOTED for row in useful) and not doubts else "MODERATE")
        seen = {(doubt.kind, doubt.message): doubt.model_dump() for doubt in doubts}
        return {"uncertainty": {"level": level, "rule": UNCERTAINTY[level], "items": list(seen.values())}, "note": level}

    def impact(state):
        results = [tools(state).call(name, costs=state["request"]["costs"]) for name in COSTS if name in state["todo"]]
        return {"results": results, "note": ", ".join(f"{row.tool}={row.status}" for row in results)}

    def route(state):
        """Read or save the decision case of the diagnosis. Its direction comes from the documented rules."""
        if state["diagnosis"] is None:
            return {"results": [ToolResult(tool="route_decision", status="NO_EVIDENCE", facts=["Aucune orientation : le diagnostic n'a pas abouti."])],
                    "note": "route_decision=NO_EVIDENCE"}
        result = tools(state).call("route_decision", diagnosis=state["diagnosis"], values=state["request"].get("assessment"))
        return {"results": [result], "note": f"route_decision={result.status}"}

    def prepare(state):
        """Submit to the existing Decision Center or freeze a report. A person decides afterwards."""
        call, results, update = tools(state).call, [], {}
        evaluation, diagnosis = state["request"].get("evaluation"), state["diagnosis"]
        if "prepare_maintenance_proposal" in state["todo"] and state["step"] is not None:
            results.append(call("prepare_maintenance_proposal", vehicle=state["vehicle"], step=float(state["step"])))
            evaluation = results[-1].data.get("evaluation", evaluation)
        if "prepare_intervention_proposal" in state["todo"] and diagnosis is not None:
            results.append(call("prepare_intervention_proposal", diagnosis=diagnosis, **{name: state["request"][name] for name in ("action", "reason", "plan")}))
        if "read_case_file" in state["todo"]:
            results.append(call("read_case_file", diagnosis=diagnosis if state["context"] == "MANUFACTURING" else None, vehicle=state["vehicle"],
                                step=None if state["step"] is None else float(state["step"]), evaluation=evaluation))
        if "read_priorities" in state["todo"]:
            results.append(call("read_priorities"))
        if "read_intervention_schedule" in state["todo"]:
            results.append(call("read_intervention_schedule"))
        if "check_resources" in state["todo"]:
            results.append(call("check_resources"))
        if "generate_diagnostic_report" in state["todo"]:
            identifier = diagnosis if state["context"] == "MANUFACTURING" else evaluation or (
                state["vehicle"] is not None and services[0].store.latest_evaluation(state["vehicle"], state["step"]))
            results.append(call("generate_diagnostic_report", kind=state["context"], record_id=identifier) if identifier else ToolResult(
                tool="generate_diagnostic_report", status="NO_EVIDENCE",
                facts=["Aucun rapport créé : il faut d'abord une analyse enregistrée."]))
        return update | {"results": results, "evaluation": evaluation, "note": ", ".join(f"{row.tool}={row.status}" for row in results)}

    def answer(state):
        llm = dict(state.get("llm") or {"planned": False, "wrote": False, "problem": None})
        if any(row.data.get("retrieval_status") == "ANSWERED" for row in state["results"]):
            llm["wrote"] = True  # A cited answer from the public documents, whose quotations are already checked.
        if state["status"] in ("REFUSED", "NEEDS_INPUT"):
            return {"answer": state["message"], "author": "RULES", "llm": llm}
        results = state["results"]
        # A picture is optional, so its absence does not make the answer incomplete.
        judged = [row for row in results if "visual_status" not in row.data or row.data["visual_status"]] or results
        usable = [row for row in results if row.status == "OK"]
        if any(row.tool in QUOTED for row in usable):  # One document source that answers is enough.
            judged = [row for row in judged if row.tool not in QUOTED or row.status != "NO_EVIDENCE"]
        silent = {"get_vehicle_history"}  # Reading the history alone does not answer a risk question.
        status = ("ANSWERED" if usable and all(row.status == "OK" for row in judged) and not state["missing"] else
                  "PARTIAL" if [row for row in usable if row.tool not in silent] or len(usable) == len(results) else
                  "UNAVAILABLE" if any(row.status in ("UNAVAILABLE", "ERROR") for row in results) else
                  "INVALID_INPUT" if any(row.status == "INVALID_INPUT" for row in results) else "INSUFFICIENT_EVIDENCE")
        facts = list(dict.fromkeys(fact for row in results for fact in row.facts))
        # The manuals are not approved for remote processing: their passages stay here, next to their page.
        shared = list(dict.fromkeys(fact for row in usable if row.tool in SHARED for fact in row.facts))
        sentences, rest = [], facts
        if model is not None and llm["problem"] is None and shared:
            try:
                sentences, dropped = model.compose(state["request"]["question"], shared, state["request"].get("earlier", ()))
                llm |= {"wrote": bool(sentences) or llm["wrote"], "dropped": dropped}
                if not sentences:
                    llm["problem"] = "rédaction : aucune phrase conforme aux résultats"
            except (GroqError, ValueError, OSError) as exc:
                llm["problem"] = _remote_problem("rédaction", exc)
            missing = left_out(sentences, shared)  # A result is never hidden behind a sentence without its figures.
            rest = [fact for fact in facts if fact not in shared or fact in missing]
        lines = [row["text"] for row in sentences] + rest + ([state["message"]] if state.get("message") else [])
        return {"answer": " ".join(lines), "author": "GROQ_CHECKED" if sentences else "RULES", "status": status, "llm": llm,
                "composition": {"sentences": [row["text"] for row in sentences], "rest": rest, "message": state.get("message") or ""},
                "note": f"{len(sentences)} phrases de Groq vérifiées" if sentences else "RULES"}

    graph = StateGraph(State)
    for name, function in (("guard", guard_request), ("understand", understand), ("collect", collect), ("analyse", analyse),
                           ("search_documents", documents), ("assess_uncertainty", uncertainty), ("impact", impact),
                           ("route", route), ("prepare", prepare), ("respond", answer)):
        graph.add_node(name, node(function))

    def planned(state, names):
        return bool(set(state["todo"]) & set(names))

    def after_collect(state):
        if state["status"] == "NEEDS_INPUT":
            return "respond"
        if planned(state, ANALYSIS):
            return "analyse"
        return after_analyse(state)

    def after_analyse(state):
        return "search_documents" if planned(state, DOCUMENTS.values()) else after_documents(state)

    def after_documents(state):
        return "impact" if planned(state, COSTS) else after_impact(state)

    def after_impact(state):
        return "route" if planned(state, ("route_decision",)) else after_route(state)

    def after_route(state):
        return "prepare" if planned(state, (*SUBMIT, *READS)) else "assess_uncertainty"

    graph.add_edge(START, "guard")
    graph.add_conditional_edges("guard", lambda s: "respond" if s["status"] == "REFUSED" else "understand", ["respond", "understand"])
    graph.add_conditional_edges("understand", lambda s: "respond" if s["status"] == "NEEDS_INPUT" else "collect", ["respond", "collect"])
    graph.add_conditional_edges("collect", after_collect, ["respond", "analyse", "search_documents", "impact", "route", "prepare", "assess_uncertainty"])
    graph.add_conditional_edges("analyse", after_analyse, ["search_documents", "impact", "route", "prepare", "assess_uncertainty"])
    graph.add_conditional_edges("search_documents", after_documents, ["impact", "route", "prepare", "assess_uncertainty"])
    graph.add_conditional_edges("impact", after_impact, ["route", "prepare", "assess_uncertainty"])
    graph.add_conditional_edges("route", after_route, ["prepare", "assess_uncertainty"])
    graph.add_edge("prepare", "assess_uncertainty")
    graph.add_edge("assess_uncertainty", "respond")
    graph.add_edge("respond", END)
    return graph.compile()
