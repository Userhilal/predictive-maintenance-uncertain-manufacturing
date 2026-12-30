"""Send a case to maintenance, to repair-or-purchase, or to a person. Rules live in configs/decision_routing.json."""
import hashlib
import json
from pathlib import Path

from src.manufacturing.fusion import NAMES
from .impact import checked_object
from .options import CRITERIA, check_weights

CONFIG = Path(__file__).resolve().parents[2] / "configs/decision_routing.json"
ROUTES = {"MAINTENANCE": "Aide à la décision de maintenance",
          "REPAIR_OR_PURCHASE": "Aide à la décision réparer ou acheter",
          "HUMAN_REVIEW": "Revue humaine"}
LEVELS = ("LOW", "MODERATE", "HIGH", "CRITICAL")
LEVEL_NAMES = {"LOW": "faible", "MODERATE": "modéré", "HIGH": "élevé", "CRITICAL": "critique"}
SCALES = {"downtime_hours": "Durée d'arrêt", "failure_cost_over_budget": "Coût de la panne rapporté au budget",
          "stopped_machines": "Autres machines arrêtées"}
ACTIONS = {"MAINTENANCE": ("INSPECT", "MAINTAIN", "MONITOR"), "REPAIR_OR_PURCHASE": ("REPAIR", "REPLACE", "INSPECT"),
           "HUMAN_REVIEW": ("INSPECT", "EXPERT_REVIEW")}
PRIORITIES = {"LOW": "LOW", "MODERATE": "MEDIUM", "HIGH": "HIGH", "CRITICAL": "URGENT"}


def load(path=CONFIG):
    """Read the rules and refuse a file whose thresholds contradict each other."""
    data = Path(path).read_bytes()
    rules = json.loads(data)
    impact = rules["impact"]
    if rules["schema"] != "decision-routing-v1" or set(impact) != {"criticality", *SCALES}:
        raise ValueError("The decision rules have an unexpected structure.")
    if set(impact["criticality"]) != {"LOW", "MEDIUM", "HIGH", "CRITICAL"} or set(impact["criticality"].values()) - set(LEVELS):
        raise ValueError("Each criticality needs one impact level.")
    for name in SCALES:
        steps = [impact[name][level] for level in LEVELS[1:]]
        if any(type(n) not in (int, float) or n <= 0 for n in steps) or steps != sorted(set(steps)):
            raise ValueError(f"The thresholds of {name} must be positive and increasing.")
    if rules["repair_or_purchase_from"] not in LEVELS[1:] or not 1 <= rules["minimum_known_criteria"] <= 4:
        raise ValueError("The decision limits are outside the allowed range.")
    evidence = checked_object(rules["evidence"], ("uncertain_prediction_needs_review", "weak_prediction_needs_review",
                                                  "visual_contradiction_needs_review"), "evidence rules")
    if len(evidence) != 3 or any(type(value) is not bool for value in evidence.values()):
        raise ValueError("Each evidence rule must be true or false.")
    check_weights(rules["option_weights"])
    return rules | {"sha256": hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()}


def _number(value):
    return format(round(value, 2), "g").replace(".", ",")


def _span(low, high, unit=""):
    text = _number(low) if low == high else f"{_number(low)} à {_number(high)}"
    return text + unit


def _evidence(prediction, fusion, rules):
    """Reasons that forbid an automatic direction, whatever the impact is."""
    status, chosen = prediction["status"], rules["evidence"]
    detected, uncertain = prediction.get("detected", []), prediction.get("uncertain", [])
    weak = {row["mode"] for row in prediction.get("modes", []) if row.get("reliability") == "LOW"}
    available = status not in ("INSUFFICIENT_INFORMATION", "OUT_OF_DISTRIBUTION")
    visual_state = fusion["state"]

    def named(modes):
        return ", ".join(NAMES[mode] for mode in modes)
    rows = [("MISSING_READINGS", "Mesures complètes", status == "INSUFFICIENT_INFORMATION",
             "Des mesures manquent. Le modèle n'a donné aucune réponse.", "Les six mesures sont renseignées."),
            ("OUTSIDE_DOMAIN", "Domaine du modèle", status == "OUT_OF_DISTRIBUTION",
             "Les mesures sortent du domaine appris par le modèle.", "Les mesures sont dans le domaine appris." if available else
             "Le domaine du modèle ne peut pas être vérifié avec les mesures manquantes."),
            ("UNCERTAIN_PREDICTION", "Accord entre les modèles", bool(uncertain) and chosen["uncertain_prediction_needs_review"],
             f"Les modèles sont en désaccord sur : {named(uncertain)}.",
             "L'accord entre les modèles reste indéterminé pour ces mesures." if not available else
             f"Désaccord sur {named(uncertain)}. La règle de revue est désactivée." if uncertain else
             "Les modèles concordent par rapport aux seuils des modes pris en charge."),
            ("WEAK_PREDICTION", "Fiabilité mesurée", bool(detected) and set(detected) <= weak and chosen["weak_prediction_needs_review"],
             f"Seules des pannes mal reconnues en validation sont prédites : {named(detected)}.",
             "Fiabilité indéterminée pour ce relevé." if not available else
             "Seuls des modes faiblement reconnus sont signalés. La règle de revue est désactivée." if detected and set(detected) <= weak else
             "Au moins une panne prédite est bien reconnue sur le benchmark." if detected else "Aucun mode détecté à évaluer."),
            ("VISUAL_CONTRADICTION", "Accord avec l'image",
             visual_state == "POTENTIAL_CONTRADICTION" and chosen["visual_contradiction_needs_review"],
             "L'image et les mesures présentent un désaccord possible. Vérifiez le composant et la provenance.",
             "Aucune photo fournie pour la comparaison." if visual_state == "TABULAR_ONLY" else
             "Désaccord possible. La règle de revue est désactivée." if visual_state == "POTENTIAL_CONTRADICTION" else
             "La comparaison des deux observations n'est pas concluante." if visual_state != "TABULAR_WITH_VISUAL" else
             "Les observations disponibles sont compatibles pour la comparaison effectuée.")]
    return [{"criterion": name, "label": label, "kind": "EVIDENCE", "status": "TRIGGERED" if hit else "NOT_TRIGGERED",
             "level": None, "text": bad if hit else good} for name, label, hit, bad, good in rows]


def _impact(figures, rules):
    """One line per impact criterion, with the level of its low and high bounds."""
    def level(scale, value):
        return max((i for i, name in enumerate(LEVELS) if i and value >= scale[name]), default=0)
    rows, criticality = [], figures.get("criticality")
    known = None if criticality is None else LEVELS.index(rules["impact"]["criticality"][criticality])
    rows.append(("criticality", "Criticité déclarée", None if known is None else (known, known), "Fournie par l'utilisateur."))
    for name, label in SCALES.items():
        value, scale = figures.get(name), rules["impact"][name]
        unit = {"downtime_hours": " h", "failure_cost_over_budget": " fois le budget"}.get(name, "")
        rows.append((name, label, value and (level(scale, value["low"]), level(scale, value["high"])),
                     value and _span(value["low"], value["high"], unit) + ". Seuils : " + ", ".join(
                         f"{LEVEL_NAMES[key]} dès {_number(scale[key])}" for key in LEVELS[1:]) + "."))
    return [{"criterion": name, "label": label, "kind": "IMPACT", "status": "UNKNOWN" if span is None else "KNOWN",
             "level": None if span is None else {"low": LEVELS[span[0]], "high": LEVELS[span[1]]},
             "text": "Valeur absente ou impossible à calculer avec les données saisies." if span is None else text}
            for name, label, span, text in rows]


def route(prediction, fusion, figures, rules):
    """Choose one direction and list every rule that was read, including those that changed nothing."""
    evidence, impact = _evidence(prediction, fusion, rules), _impact(figures, rules)
    known = [row["level"] for row in impact if row["level"]]
    low, high = (max((LEVELS.index(row[key]) for row in known), default=None) for key in ("low", "high"))
    limit, blocking = LEVELS.index(rules["repair_or_purchase_from"]), [row for row in evidence if row["status"] == "TRIGGERED"]
    if blocking:
        direction, reasons = "HUMAN_REVIEW", [row["text"] for row in blocking]
    elif prediction["status"] == "NO_FAILURE_DETECTED":
        direction, reasons = "MAINTENANCE", ["Aucune panne prédite. La surveillance habituelle suffit, sauf avis contraire d'un technicien."]
    elif low is not None and low >= limit:
        causes = [row["label"].lower() for row in impact if row["level"] and LEVELS.index(row["level"]["low"]) >= limit]
        direction, reasons = "REPAIR_OR_PURCHASE", [f"Impact {LEVEL_NAMES[LEVELS[low]]} : {', '.join(causes)}. La dépense mérite une comparaison formelle."]
    elif high is not None and high >= limit:
        causes = [row["label"].lower() for row in impact if row["level"] and LEVELS.index(row["level"]["high"]) >= limit]
        direction, reasons = "HUMAN_REVIEW", [f"Les intervalles saisis franchissent un seuil : {', '.join(causes)}. Précisez les valeurs ou décidez avec un responsable."]
    elif len(known) < rules["minimum_known_criteria"]:
        direction, reasons = "HUMAN_REVIEW", [f"{len(known)} critère d'impact connu sur 4, {rules['minimum_known_criteria']} au moins sont nécessaires."
                                              if len(known) == 1 else "Aucun critère d'impact n'est connu."]
    else:
        direction, reasons = "MAINTENANCE", [f"Impact {LEVEL_NAMES[LEVELS[high]]} sur les {len(known)} critères connus. Une intervention de maintenance suffit."]
    sure = LEVELS[low] if low is not None and low == high else None
    unsettled = (direction == "HUMAN_REVIEW" or len(known) != len(impact) or sure is None
                 or prediction.get("uncertain") or fusion["state"] == "POTENTIAL_CONTRADICTION")
    if not known or prediction["status"] in ("INSUFFICIENT_INFORMATION", "OUT_OF_DISTRIBUTION"):
        confidence = "INDETERMINATE"
    else:
        confidence = "LIMITED" if unsettled else "CONSISTENT"
    return {"route": direction, "label": ROUTES[direction], "reasons": reasons, "criteria": evidence + impact,
            "evidence_assessment": {"status": confidence, "known_impact_criteria": len(known), "total_impact_criteria": len(impact),
                                    "review_criteria": [item["criterion"] for item in blocking]},
            "impact_level": sure, "impact_range": None if low is None else {"low": LEVELS[low], "high": LEVELS[high]},
            "actions": list(ACTIONS[direction]),
            # The planner starts from the higher bound: an unclear case is not put at the back of the queue.
            "suggested_priority": PRIORITIES[LEVELS[high]] if high is not None else None,
            "rules": {key: rules[key] for key in ("version", "status", "sha256")},
            "requires_human_validation": True, "operational_action_authorized": False}


__all__ = ["ACTIONS", "CRITERIA", "LEVELS", "ROUTES", "load", "route"]
