"""Rule-based planning, and the checks applied to a plan proposed by the language model."""
import re

from . import guard
from .tools import ADVICE, CATALOG

WORDS = {
    "SCANIA": re.compile(r"\b(?:vehicules?|camions?|flotte|scania|composant x|releves?|readouts?|vehicles?|trucks?|fleet|censur\w*|"
                         r"kaplan\w*|survie|survival|landmark|time windows?)\b"),
    "MANUFACTURING": re.compile(r"\b(?:machines?|outils?|forets?|moteurs?|couple|usure|roulements?|fraise\w*|usinage|courroies?|broche|"
                                r"lubri\w*|alignement|vibrations?|thermographie|temperature|equipements?|motors?|bearings?|drill|torque|wear|tools?|"
                                r"puissance|surcharge|dissipation|pieces?|pompes?|pumps?|ventilat\w*|accouplement\w*|coupling\w*|alignment|belts?|"
                                r"nm|rpm|tr/min)\b"),
}
PREDICT = re.compile(r"\b(?:pannes?|defaillances?|diagnosti\w*|predi\w*|risque|failure|que se passe)\b")
# "What is the failure risk of..." asks for a result, although it starts like a question for the manuals.
CHANCE = re.compile(r"\b(?:risques?|probabilites?|chances?|risk|probability)\W+(?:de |d.|of )?(?:une? |a )?(?:pannes?|defaillances?|failure)\b")
PICTURE = re.compile(r"\b(?:photos?|images?|picture)\b")
HOW = re.compile(r"\b(?:comment|pourquoi|procedure|verifi\w*|controler|frequence|quand faut|how|what|why|when|quel\w*|recommand\w*|entreten\w*|"
                 r"lubri\w*|document\w*|manuel\w*)\b")
TIME = re.compile(r"\b(?:temps|combien|quand|duree|survie|restant|avant)\b")
COST = re.compile(r"\b(?:cout\w*|cher|remplac\w*|repar(?:er|ation) ou|rentab\w*|impact|cost|replace)\b")
PROPOSE = re.compile(r"\b(?:propos\w*|soumet\w*|planifi\w*|prepar\w*)\b")
ASK_TO_SUBMIT = re.compile(r"\b(?:soumet\w*|prepar\w*|cre\w*|refai\w*|renouv\w*)\b.{0,35}\b(?:proposition|intervention)\b")
ROUTE = re.compile(r"\b(?:orient\w*|decisions?|que faire|priorite|repar\w* ou (?:achet|remplac)\w*)\b")
SCHEDULE = re.compile(r"\b(?:planning|calendrier|interventions? (?:sont |est |deja )*(?:prevues?|planifiees?|en cours)|conflits? de ressources?)\b")
STOCK = re.compile(r"\b(?:stocks?|pieces? de rechange|disponib\w*|ressources? (?:declarees?|libres?)|quels? techniciens?)\b")
REPORT = re.compile(r"\b(?:rapport|compte rendu|report)\b")
EXPLAIN = re.compile(r"\b(?:expliqu\w*|justifi\w*|contributions?|facteurs?|pourquoi|explain\w*|why|shap)\b")
RANK = re.compile(r"\b(?:plus (?:a risque|risques?|critiques?|urgents?|eleves?)|(?:class|tri|list)\w* (?:les |des )?(?:vehicules|camions)|"
                  r"(?:quels|which) (?:vehicules|camions|vehicles|trucks)\b.*\b(?:risque|seuil|surveiller|inspecter|risk))\b")
WHAT_IF = re.compile(r"\b(?:si (?:je|on|nous)|simul\w*|what if)\b")
CONSULT = re.compile(r"\b(?:diagnostic|resultats?|signaux?|consulte\w*|resume\w*)\b")


def rules(request):
    """Read the supplied fields first, then the words of the question. Undecided stays undecided."""
    question, text = request["question"], guard.plain(request["question"])
    record = guard.readings(question) | {key: value for key, value in (request.get("record") or {}).items() if value is not None}
    vehicle = request["vehicle"] if request.get("vehicle") is not None else guard.vehicle(question)
    step = request["step"] if request.get("step") is not None else guard.step(question)
    machine = bool(record or request.get("diagnosis") or request.get("image_id"))
    counts = {name: len(set(pattern.findall(text))) for name, pattern in WORDS.items()}
    mixed = vehicle is not None and machine
    context = request.get("context")
    fixed = context is not None or mixed
    if not fixed:
        if vehicle is not None or machine:
            context, fixed = ("SCANIA" if vehicle is not None else "MANUFACTURING"), True
        elif counts["SCANIA"] != counts["MANUFACTURING"]:
            context = max(counts, key=counts.get)
        elif request.get("costs"):  # A cost comparison names an equipment. It needs no model of either activity.
            context, fixed = "MANUFACTURING", True
        elif request.get("parent_run") is None and not any(counts.values()) and (SCHEDULE.search(text) or STOCK.search(text) or PICTURE.search(text)):
            context = "MANUFACTURING"  # Only a machine has a photo. The plans and the stock are read for both activities.
    if mixed or (context == "SCANIA" and machine) or (context == "MANUFACTURING" and vehicle is not None):
        mixed, context, fixed = True, None, True
    tools = []
    follow_up = request.get("parent_run") is not None
    confirmation = (["Cochez « Soumettre une proposition à un approbateur »"] if follow_up and ASK_TO_SUBMIT.search(text)
                    and not request.get("propose") else [])
    how = bool(HOW.search(text)) and not CHANCE.search(text)
    if context == "MANUFACTURING":
        explain = bool(EXPLAIN.search(text) and (request.get("diagnosis") or record))
        consult = bool(request.get("diagnosis") and CONSULT.search(text) and not
                       (explain or PICTURE.search(text) or ADVICE.search(text) or ROUTE.search(text) or COST.search(text)))
        # A question on method or upkeep, without any reading, goes to the manuals only.
        if record or (PREDICT.search(text) and not how and not request.get("diagnosis")):
            tools.append("predict_failure_modes")
        if explain:
            tools.append("explain_diagnosis")
        if consult:
            tools.append("get_diagnosis")
        if request.get("diagnosis") and not (explain or consult or follow_up):  # Its recorded result comes first, whatever is asked.
            tools += ["get_diagnosis", "compare_evidence"]
        if request.get("image_id") or (PICTURE.search(text) and (request.get("diagnosis") or not how)):
            tools = [name for name in tools if name != "compare_evidence"] + ["inspect_component_image", "compare_evidence"]
        if how and not (explain or consult or (record and PREDICT.search(text))):
            tools.append("retrieve_manufacturing_documents")
        if not tools:  # Without data or a prediction request, the manuals are the only useful source.
            tools.append("retrieve_manufacturing_documents")
    elif context == "SCANIA":
        document_only = follow_up and how and not (PREDICT.search(text) or TIME.search(text))
        if vehicle is not None and not document_only:
            tools += ["get_vehicle_history", "predict_vehicle_risk"] + (["estimate_remaining_time"] if TIME.search(text) else [])
        elif RANK.search(text):
            tools.append("rank_vehicles")
        elif how or not PREDICT.search(text):
            tools.append("retrieve_scania_documents")
        else:
            tools.append("predict_vehicle_risk")
        if request.get("propose") or (not follow_up and PROPOSE.search(text)):
            tools.append("prepare_maintenance_proposal")
    # The direction of a diagnosis has its own rules, and says so when its impact was never assessed. The general comparison needs a full cost form.
    case = context == "MANUFACTURING" and (request.get("assessment") or (
        machine and not request.get("costs") and ROUTE.search(text)) or (
        request.get("diagnosis") and not request.get("costs") and COST.search(text)))
    if case:
        tools = [name for name in tools if not name.startswith("retrieve_")] + ["route_decision"]
    if context == "MANUFACTURING" and (request.get("propose") or (not follow_up and request.get("diagnosis") and PROPOSE.search(text))):
        tools = [name for name in tools if not name.startswith("retrieve_")] + ["prepare_intervention_proposal"]
    if context and SCHEDULE.search(text):
        tools = [name for name in tools if not name.startswith("retrieve_") and (not follow_up or request.get("propose")
                 or PREDICT.search(text) or name not in {"get_vehicle_history", "predict_vehicle_risk"})] + ["read_intervention_schedule"]
    if context and STOCK.search(text):
        tools = [name for name in tools if not name.startswith("retrieve_") and (not follow_up or request.get("propose")
                 or PREDICT.search(text) or name not in {"get_vehicle_history", "predict_vehicle_risk"})] + ["check_resources"]
    if context and not case and (COST.search(text) or request.get("costs")):
        tools += ["estimate_failure_impact", "compare_repair_or_replacement"]
        tools = [name for name in tools if not name.startswith("retrieve_")]
    if context and (request.get("report") or (not follow_up and REPORT.search(text))):
        tools.append("generate_diagnostic_report")
    if confirmation and not (PREDICT.search(text) or how or STOCK.search(text) or SCHEDULE.search(text)):
        tools = [name for name in tools if name not in {"retrieve_manufacturing_documents", "retrieve_scania_documents",
                                                      "get_vehicle_history", "predict_vehicle_risk"}]
    hint = ("Pour changer une mesure et recalculer le score, ouvrez le diagnostic et utilisez la simulation de l'étape Résultats."
            if context == "MANUFACTURING" and request.get("diagnosis") and WHAT_IF.search(text) else "")
    known = [label for label, value in (("mesures", record), ("diagnostic enregistré", request.get("diagnosis")),
                                        ("numéro de véhicule", vehicle is not None), ("coûts", request.get("costs"))) if value]
    return {"context": context, "fixed": fixed, "mixed": mixed, "tools": tools, "required": tools, "record": record,
            "vehicle": vehicle, "step": step, "known": known, "confirmation": confirmation, "hint": hint}


def undecided(plan):
    """Whether the rules leave something for the language model. On the first measurement, a small model
    spoiled more clear requests than it repaired, so a clear request keeps the plan of the rules."""
    return not (plan["mixed"] or plan["confirmation"]) and (plan["context"] is None or not plan["tools"])


def merge(plan, context, names):
    """Apply a proposed plan inside the limits of the rules.

    Supplied data decides the context. The proposal cannot add a tool that writes on request, remove a tool
    the rules need, or mix the two contexts.
    """
    chosen = plan["context"] if plan["fixed"] else context if context != "UNCLEAR" else plan["context"]
    tools = plan["tools"] if chosen == plan["context"] else []
    added = [name for name in names if chosen in CATALOG[name][0] and name not in tools]
    return plan | {"context": chosen, "tools": [*tools, *added], "required": tools or added, "proposed": names, "proposed_context": context,
                   "planner": "LLM"}
