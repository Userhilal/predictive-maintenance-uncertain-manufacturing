"""Rule-based planning, and the checks applied to a plan proposed by the language model."""
import re

from . import guard, terms
from .tools import ADVICE, CATALOG, EVERYTHING

WORDS = {
    "SCANIA": re.compile(r"\b(?:vehicules?|camions?|flotte|scania|composant x|releves?|readouts?|vehicles?|trucks?|fleet|censur\w*|"
                         r"kaplan\w*|survie|survival|landmark|time windows?)\b"),
    "MANUFACTURING": re.compile(r"\b(?:machines?|outils?|forets?|moteurs?|couple|usure|roulements?|fraise\w*|usinage|courroies?|broche|"
                                r"perceuses?|mandrins?|lubri\w*|alignement|vibrations?|thermographie|temperature|equipements?|motors?|bearings?|drill|torque|wear|tools?|"
                                r"puissance|surcharge|dissipation|pieces?|pompes?|pumps?|ventilat\w*|accouplement\w*|coupling\w*|alignment|belts?|"
                                r"nm|rpm|tr/min)\b"),
}
PREDICT = re.compile(r"\b(?:pannes?|defaillances?|diagnosti\w*|predi\w*|risque|failure|que se passe|risks?|(?:va|vont|risquent? de) (?:\w+ )?(?:lacher|casser|ceder|tomber en panne))\b")
# "What is the failure risk of..." asks for a result, although it starts like a question for the manuals.
CHANCE = re.compile(r"\b(?:risques?|probabilites?|chances?|risk|probability)\W+(?:de |d.|of )?(?:une? |a )?(?:pannes?|defaillances?|failure)\b")
PICTURE = re.compile(r"\b(?:photos?|images?|picture)\b")
HOW = re.compile(r"\b(?:comment|pourquoi|procedure|verifi\w*|controler|frequence|quand faut|how|what|why|when|quel\w*|recommand\w*|entreten\w*|"
                 r"lubri\w*|document\w*|manuel\w*|signifi\w*|veut dire|definition)\b")
TIME = re.compile(r"\b(?:temps|combien|quand|duree|survie|restant|avant)\b")
COST = re.compile(r"\b(?:cout\w*|cher|remplac\w*|repar(?:er|ation) ou|rentab\w*|impact|cost|replace)\b")
PROPOSE = re.compile(r"\b(?:propos\w*|soumet\w*|planifi\w*|prepar\w*)\b")
ASK_TO_SUBMIT = re.compile(r"\b(?:soumet\w*|prepar\w*|cre\w*|refai\w*|renouv\w*)\b.{0,35}\b(?:proposition|intervention)\b")
ROUTE = re.compile(r"\b(?:orient\w*|decisions?|que faire|priorite|repar\w* ou (?:achet|remplac)\w*)\b")
SCHEDULE = re.compile(r"\b(?:planning|conflits?|calendrier|interventions? (?:sont |est |deja )*(?:prevues?|planifiees?|en cours)|conflits? de ressources?)\b")
STOCK = re.compile(r"\b(?:stocks?|magasins?|inventaire|reste[- ]t[- ]il (?:encore |assez )?(?:des|de la|du|d')|combien (?:de |d')(?!pas\b|temps\b|jours?\b|heures?\b)(?:\w+ ){1,3}(?:reste|avons|a[- ]t[- ]on|disponib\w*)|combien de (?:forets?|pieces?|cles?)|pieces? de rechange|disponib\w*|ressources? (?:declarees?|libres?)|quels? techniciens?)\b")
REPORT = re.compile(r"\b(?:rapport|compte rendu|report)\b")
MAKE_REPORT = re.compile(r"\b(?:prepar\w*|cre\w*|gener\w*|fais|faire|edit\w*|etabli\w*|redig\w*|make|write)\b.{0,25}\b(?:rapport|compte rendu|report)\b")
EXPLAIN = re.compile(r"\b(?:expliqu\w*|justifi\w*|contributions?|facteurs?|pourquoi|explain\w*|why|shap)\b")
RANK = re.compile(r"\b(?:plus (?:a risque|risques?|critiques?|urgents?|eleves?)|(?:class|tri|list)\w* (?:les |des )?(?:vehicules|camions)|"
                  r"(?:quels|which) (?:vehicules|camions|vehicles|trucks)\b.*\b(?:risque|seuil|surveiller|inspecter|risk))\b")
WHAT_IF = re.compile(r"\b(?:et si|si (?:je|on|nous)|simul\w*|what if)\b|"
                     r"\bsi (?:l'|le |la |les )[^?]{0,40}\b(?:pass|baiss|augment|diminu|mont|descend|tomb|devien|deven|etai)\w*")
CONSULT = re.compile(r"\b(?:diagnostic|resultats?|signaux?|consulte\w*|resume\w*|"
                     r"(?:pannes?|defaillances?|anomalies?)\b.{0,20}\b(?:trouvee?s?|detectee?s?|predites?|annoncee?s?|identifiee?s?|signalee?s?|found|detected|predicted))\b")
# A saved case named without its number, and a machine named without any reading.
SAVED = re.compile(r"\b(?:ce|cet|cette|ces|du|au|mon|notre|dernier|this) (?:dernier |derniere )?(?:diagnostic|dossier|diagnosis|analyse)s?\b")
ONE_MACHINE = re.compile(r"\b(?:cette|ma|notre|this) (?:machine|installation)\b")
REFERS = re.compile(r"\b(?:ce|cet|cette|ces|mon|ma|mes|notre|nos|this|these|le diagnostic|le resultat)\b")
# What to do now, the state of the work, and what comes first. The answers are read in the records.
NEXT = re.compile(r"\b(?:que (?:faut[- ]il|dois[- ]je|doit[- ]on|devons[- ]nous) (?:faire|decider)|que faire|quoi faire|que (?:me |nous )?(?:conseilles?|recommandes?|preconises?|suggeres?)[- ]?(?:tu|vous)?|"
                  r"(?:prochaines?|quelle) (?:etapes?|actions?)|quelles? (?:interventions?|reparations?|maintenances?|operations?)\b.{0,20}\b(?:faut|prevoir|faire|envisager|programmer|recommand\w*)|"
                  r"et maintenant|la suite|what (?:should|do) (?:i|we) do|next steps?)\b")
STATE = re.compile(r"\b(?:ou en (?:est|sont|suis)|(?:etat|statut|avancement|suivi) (?:de |du |des |d')\W?(?:la |l'|cette |ce |mon |ma )?(?:proposition|intervention|ordre|dossier|rapport|decision)s?|"
                   r"(?:proposition|intervention|ordre de travail)\b.{0,25}\b(?:approuvee?|validee?|refusee?|acceptee?|terminee?)|qui (?:l'|les )?(?:a|doit|peut) (?:l'|les )?(?:approuve|valide|decide|refuse)\w*|"
                   r"(?:quand|a quelle date)\b.{0,25}\b(?:intervention|reparation prevue|ordre de travail))\b")
WORK = r"(?:interventions?|taches?|dossiers?|travaux|propositions?|ordres?)"
PRIORITY = re.compile(rf"\b(?:qu'est[- ]ce qui (?:est |reste )?(?:le plus |vraiment )?(?:urgent\w*|press\w*|prioritaires?|en retard|en attente)|{WORK}\b.{{0,30}}\b(?:priorit\w*|urgent\w*|en attente|en retard|a traiter)|(?:priorit\w*|urgent\w*)\b.{{0,25}}\b{WORK}|que (?:dois[- ]je|faut[- ]il) (?:traiter|faire en premier)|(?:a )?traiter en premier|par quoi (?:je )?commence\w*|(?:quelles?|mes|nos|vos) (?:sont )?(?:les |mes |nos )?(?:priorites?|urgences?)|what (?:is|are) (?:the |my )?(?:priorit\w+|urgent))\b")
PLAN_IT = re.compile(rf"\b(?:planifi\w*|programme[rz]?|reprogramm\w*|repouss\w*|decal\w*)\b.{{0,30}}\b{WORK}\b")
SENSORS = re.compile(r"\b(?:quels? capteurs?|sensors?)\b")
ORDINAL = re.compile(r"\b(?:le|du|au) (premier|deuxieme|second|troisieme|quatrieme|cinquieme)\b(?! (?:releve|pas|score|seuil|diagnostic|capteur))")
RANKS = {"premier": 0, "deuxieme": 1, "second": 1, "troisieme": 2, "quatrieme": 3, "cinquieme": 4}
NOT_MINE = "Je ne fixe pas la date d'une intervention. Un ordre de travail approuvé se planifie dans le Centre de décisions, qui vérifie les ressources et le stock."
ONE_VEHICLE = re.compile(r"\b(?:ce|mon|notre) (?:vehicule|camion)\b")
UNKNOWN = re.compile(r"\b(?:je (?:ne )?(?:connais|sais|dispose|possede) pas|(?:je n'ai|on n'a|nous n'avons) pas|inconnue?s?|pas (?:mesuree?s?|disponibles?|relevee?s?))\b")
# A question that names one of these has its own subject, even in the middle of a list of readings.
OTHER_SUBJECTS = (SCHEDULE, STOCK, REPORT, COST, PRIORITY, STATE, PICTURE, PLAN_IT, RANK)


def direct(text, chosen, vehicle, how, follow_up):
    """The tools for a question on the state of a case or of the work, None for any other question."""
    subject = ["get_diagnosis"] if chosen else ["get_vehicle_history", "predict_vehicle_risk"] if vehicle is not None else []
    if terms.GRAVITY.search(text):
        return ["explain_term", *subject]
    if PLAN_IT.search(text) and not how:
        return ["read_case_file"] if subject else ["read_intervention_schedule"]
    if STATE.search(text):
        return ["read_case_file"] if subject else ["read_priorities", "read_intervention_schedule"]
    if PRIORITY.search(text):
        return ["read_priorities"]
    if NEXT.search(text) and subject and not COST.search(text):
        # The first question on a joined case starts with its recorded result. Later the result is known, and only the advice is new.
        return [*(subject if vehicle is not None or not follow_up else []), *(["retrieve_manufacturing_documents"] if chosen else []), "read_case_file"]
    return None


def rules(request):
    """Read the supplied fields first, then the words of the question. Undecided stays undecided."""
    question, text = request["question"], guard.plain(request["question"])
    written, typed = guard.readings(question), {key: value for key, value in (request.get("record") or {}).items() if value is not None}
    named = guard.vehicle(question)
    vehicle = request["vehicle"] if request.get("vehicle") is not None else named
    step = request["step"] if request.get("step") is not None else guard.step(question)
    counts = {name: len(set(pattern.findall(text))) for name, pattern in WORDS.items()}
    context, chosen, ignored = request.get("context"), request.get("diagnosis"), []
    about_fleet = named is not None or bool(RANK.search(text) and counts["SCANIA"])
    if chosen and not about_fleet:
        # The selected diagnosis is the subject. A value left in the form is set aside, and the answer says so.
        if vehicle is not None:
            ignored.append(f"le véhicule {vehicle}")
            vehicle = step = None
        if typed:
            ignored.append("les mesures saisies dans le formulaire")
            typed = {}
        if context == "SCANIA":
            ignored.append("l'activité « Flotte »")
        context = "MANUFACTURING"
    record = written | typed
    if chosen and WHAT_IF.search(text):  # A supposed value is simulated. It never becomes a recorded reading.
        record = {}
    machine = bool(record or chosen or request.get("image_id"))
    mixed = machine and (vehicle is not None or bool(chosen and about_fleet))
    fixed = context is not None or mixed
    follow_up = bool(request.get("follow_up") or request.get("parent_run") is not None)
    if not fixed:
        if vehicle is not None or machine:
            context, fixed = ("SCANIA" if vehicle is not None else "MANUFACTURING"), True
        elif counts["SCANIA"] != counts["MANUFACTURING"]:
            context = max(counts, key=counts.get)
        elif request.get("costs"):  # A cost comparison names an equipment. It needs no model of either activity.
            context, fixed = "MANUFACTURING", True
        elif (not follow_up or request.get("no_subject")) and not any(counts.values()) and any(pattern.search(text) for pattern in (
                SCHEDULE, STOCK, PICTURE, PRIORITY, STATE, PLAN_IT, ASK_TO_SUBMIT, SAVED, ONE_MACHINE)):
            context = "MANUFACTURING"  # Only a machine has a photo. The plans and the stock are read for both activities.
    if mixed or (context == "SCANIA" and machine) or (context == "MANUFACTURING" and vehicle is not None):
        mixed, context, fixed = True, None, True
    tools, fallback = [], []
    confirmation = (["Cochez « Soumettre une proposition à un approbateur »"] if follow_up and (chosen or context != "MANUFACTURING") and ASK_TO_SUBMIT.search(text)
                    and not request.get("propose") else [])
    how = bool(HOW.search(text)) and not CHANCE.search(text)
    general = [] if mixed or record or written or typed or request.get("image_id") or request.get("propose") or named is not None else terms.asked(text)
    asked = None if mixed or record or request.get("propose") or request.get("assessment") or request.get("costs") else direct(text, chosen, vehicle, how, follow_up)
    if general:
        tools = ["explain_term"]
    elif context and asked:
        tools = asked
    elif context == "MANUFACTURING":
        explain = bool(EXPLAIN.search(text) and (request.get("diagnosis") or record))
        consult = bool(request.get("diagnosis") and CONSULT.search(text) and not
                       (explain or PICTURE.search(text) or ADVICE.search(text) or ROUTE.search(text) or COST.search(text)))
        # « Ce diagnostic » without any: the agent asks which one. It does not ask for six readings.
        unknown_case = bool(not chosen and not record and not request.get("image_id") and (SAVED.search(text) or ONE_MACHINE.search(text) and not how
                            and not (PREDICT.search(text) or PICTURE.search(text) or COST.search(text) or ROUTE.search(text))))
        # A question on method or upkeep, without any reading, goes to the manuals only.
        if record or (PREDICT.search(text) and not (how or chosen or unknown_case or COST.search(text))):
            tools.append("predict_failure_modes")
        supposed = bool(chosen and written and WHAT_IF.search(text))
        everything = bool(chosen and EVERYTHING.search(text))
        if supposed:
            tools.append("simulate_reading")
        if explain and not everything:
            tools.append("explain_diagnosis")
        if consult:
            tools.append("get_diagnosis")
        if everything:  # The whole file of the diagnosis: models, picture, explanation, then its manual pages.
            tools = ["get_diagnosis", "inspect_component_image", "compare_evidence", "explain_diagnosis", "retrieve_manufacturing_documents"]
        elif supposed:
            pass
        elif unknown_case and not PICTURE.search(text):
            tools.append("get_diagnosis")
        elif chosen and how and not (follow_up or REFERS.search(text) or PREDICT.search(text) or ADVICE.search(text) or explain or consult):
            pass  # A general question on method. The joined diagnosis has no part in it.
        elif request.get("diagnosis") and not (explain or consult or follow_up):  # Its recorded result comes first, whatever is asked.
            tools += ["get_diagnosis", "compare_evidence"]
        if not everything and (request.get("image_id") or (PICTURE.search(text) and (request.get("diagnosis") or not how))):
            tools = [name for name in tools if name != "compare_evidence"] + ["inspect_component_image", "compare_evidence"]
        if how and not (explain or consult or everything or supposed or (record and PREDICT.search(text))):
            tools.append("retrieve_manufacturing_documents")
        if not tools:  # Nothing matched: the diagnosis under discussion, or else the manuals.
            fallback = ["get_diagnosis", "compare_evidence"] if chosen else ["retrieve_manufacturing_documents"]
            tools = list(fallback)
    elif context == "SCANIA":
        explain = vehicle is not None and bool(EXPLAIN.search(text) or SENSORS.search(text))
        document_only = follow_up and how and named is None and not (PREDICT.search(text) or TIME.search(text) or explain)
        if vehicle is not None and not document_only:
            tools += ["get_vehicle_history", "predict_vehicle_risk"] + (["explain_vehicle_risk"] if explain else []) + (["estimate_remaining_time"] if TIME.search(text) else [])
        elif RANK.search(text):
            tools.append("rank_vehicles")
        elif ONE_VEHICLE.search(text) and (PREDICT.search(text) or TIME.search(text)):  # One vehicle, whose number is still to be given.
            tools += ["get_vehicle_history", "predict_vehicle_risk"] + (["estimate_remaining_time"] if TIME.search(text) else [])
        elif how or not PREDICT.search(text):
            tools.append("retrieve_scania_documents")
            fallback = [] if how else list(tools)
        else:
            tools.append("predict_vehicle_risk")
        if request.get("propose") or (not follow_up and PROPOSE.search(text)):
            tools.append("prepare_maintenance_proposal")
    # The direction of a diagnosis has its own rules, and says so when its impact was never assessed. The general comparison needs a full cost form.
    settled = bool(general or asked)
    case = context == "MANUFACTURING" and not settled and (request.get("assessment") or (
        machine and not request.get("costs") and ROUTE.search(text)) or (
        request.get("diagnosis") and not request.get("costs") and COST.search(text)))
    if case:
        tools = [name for name in tools if not name.startswith("retrieve_")] + ["route_decision"]
    submits = PROPOSE.search(text) if chosen else ASK_TO_SUBMIT.search(text)
    if context == "MANUFACTURING" and (request.get("propose") or ((not follow_up or not chosen) and not general and submits and asked != ["read_case_file"])):
        tools = [name for name in tools if not name.startswith("retrieve_")] + ["prepare_intervention_proposal"]
    if context and not settled and SCHEDULE.search(text):
        tools = [name for name in tools if not name.startswith("retrieve_") and (not follow_up or request.get("propose")
                 or PREDICT.search(text) or name not in {"get_vehicle_history", "predict_vehicle_risk"})] + ["read_intervention_schedule"]
    if context and not general and STOCK.search(text):
        tools = [name for name in tools if not name.startswith("retrieve_") and (not follow_up or request.get("propose")
                 or PREDICT.search(text) or name not in {"get_vehicle_history", "predict_vehicle_risk"})] + ["check_resources"]
    if context and not (case or settled) and (COST.search(text) or request.get("costs")):
        tools += ["estimate_failure_impact", "compare_repair_or_replacement"]
        tools = [name for name in tools if not name.startswith("retrieve_")]
    if context and (request.get("report") or (not settled and (MAKE_REPORT.search(text) or not follow_up and REPORT.search(text)))):
        if follow_up and MAKE_REPORT.search(text):  # « Prépare le rapport » asks for the report alone, not for the results again.
            tools = [name for name in tools if name in ("predict_failure_modes",)]
        tools.append("generate_diagnostic_report")
    if confirmation and not (PREDICT.search(text) or how or STOCK.search(text) or SCHEDULE.search(text)):
        tools = [name for name in tools if name not in {"retrieve_manufacturing_documents", "retrieve_scania_documents",
                                                      "get_vehicle_history", "predict_vehicle_risk"}]
    hint = ("Pour changer une mesure et recalculer le score, ouvrez le diagnostic et utilisez la simulation de l'étape Résultats."
            if context == "MANUFACTURING" and request.get("diagnosis") and WHAT_IF.search(text) and not written else "")
    if asked and PLAN_IT.search(text) and not general:
        hint = NOT_MINE
    if vehicle is not None and vehicle == named and (others := guard.other_vehicles(question)):
        hint = " ".join(filter(None, [hint, f"Je lis un véhicule à la fois, ici le {vehicle}. Demandez ensuite : véhicule {', véhicule '.join(map(str, others))}."]))
    if ignored:
        hint = " ".join(filter(None, [hint, f"Je m'en suis tenu au diagnostic nº {chosen} : {', '.join(ignored)}, non utilisé pour cette réponse."]))
    known = [label for label, value in (("mesures", record), ("diagnostic enregistré", request.get("diagnosis")),
                                        ("numéro de véhicule", vehicle is not None), ("coûts", request.get("costs"))) if value]
    question_for_the_person = ""
    if mixed and chosen:
        subject = f"le véhicule {named}" if named is not None else "la flotte"
        question_for_the_person = (f"Le diagnostic nº {chosen} est sélectionné, mais votre question porte sur {subject}. Ces données sont indépendantes. "
                                   "Retirez le diagnostic pour interroger la flotte, ou posez votre question sur cette machine.")
    elif mixed:
        question_for_the_person = "Votre demande mélange une machine et un véhicule. Traitez-les séparément : leurs données sont indépendantes."
    elif context is None and all(counts.values()):
        question_for_the_person = ("Votre question parle à la fois d'une machine et de la flotte, dont les données sont indépendantes. "
                                   "Par laquelle voulez-vous commencer ?")
    return {"context": context, "fixed": fixed, "mixed": mixed, "tools": tools, "required": tools, "fallback": [name for name in fallback if name in tools],
            "record": record, "supposed": written if chosen else {}, "vehicle": vehicle, "step": step, "known": known, "confirmation": confirmation,
            "hint": hint, "general": bool(general), "clarify": question_for_the_person}


def undecided(plan):
    """Whether the rules leave something for the language model. On the first measurement, a small model
    spoiled more clear requests than it repaired, so a clear request keeps the plan of the rules."""
    return not (plan["mixed"] or plan["general"] or plan["confirmation"]) and (plan["context"] is None or not plan["tools"] or bool(plan["fallback"]))


def merge(plan, context, names):
    """Apply a proposed plan inside the limits of the rules.

    Supplied data decides the context. The proposal cannot add a tool that writes on request, remove a tool
    the rules need, or mix the two contexts.
    """
    chosen = plan["context"] if plan["fixed"] else context if context != "UNCLEAR" else plan["context"]
    tools = plan["tools"] if chosen == plan["context"] else []
    if any(chosen in CATALOG[name][0] for name in names):  # A default gives way to a proposal for this question.
        tools = [name for name in tools if name not in plan["fallback"]]
    added = [name for name in names if chosen in CATALOG[name][0] and name not in tools]
    return plan | {"context": chosen, "tools": [*tools, *added], "required": tools or added, "proposed": names, "proposed_context": context,
                   "planner": "LLM"}
