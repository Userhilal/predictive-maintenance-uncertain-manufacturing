"""Compare owner inputs and explicitly identified planning scenarios."""
import math
import re

ACTIONS = ("inspection", "monitoring", "repair", "replacement", "expert_escalation")
INPUTS = (
    "production_units_per_hour", "failure_downtime_hours", "downtime_cost_per_hour",
    "failure_direct_cost", "failure_indirect_cost", "inspection_slots", "repair_hours", "replacement_hours",
)
ACTION_NAMES = {"inspection": "inspection", "monitoring": "surveillance", "repair": "réparation",
                "replacement": "remplacement", "expert_escalation": "avis d'expert"}
FIELD_NAMES = {"production_units_per_hour": "unités par heure", "failure_downtime_hours": "arrêt en cas de panne",
               "downtime_cost_per_hour": "coût d'une heure d'arrêt", "failure_direct_cost": "coût direct de la panne",
               "failure_indirect_cost": "coûts indirects de la panne",
               "inspection_slots": "créneaux d'inspection"}
FORMULAS = {
    "lost_production_units": "unités par heure × heures d'arrêt",
    "downtime_cost": "coût d'une heure d'arrêt × heures d'arrêt",
    "additional_failure_consequence": "coût de l'arrêt + coût direct + coûts indirects fournis",
    "planned_cost": "coût direct de l'action + coût de son arrêt",
    "expected_total": "coût planifié + probabilité résiduelle × conséquence de la panne",
}


def checked_object(value, allowed, label):
    if not isinstance(value, dict) or set(value) - set(allowed):
        raise ValueError(f"Champs invalides : {label}.")
    return value


def text_field(value, label):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 200 or any(ord(c) < 32 for c in value):
        raise ValueError(f"Renseignez : {label}.")
    return value.strip()


def quantity(value, label, *, maximum=1e12):
    if value is None:
        return None
    levels = checked_object(value, ("low", "base", "high"), label) if isinstance(value, dict) else {
        key: value for key in ("low", "base", "high")
    }
    if set(levels) != {"low", "base", "high"} or any(
        type(n) not in (int, float) or not 0 <= n <= maximum or not math.isfinite(n) for n in levels.values()
    ):
        raise ValueError(f"Valeur hors limites : {label}.")
    numbers = tuple(levels[key] for key in ("low", "base", "high"))
    if not numbers[0] <= numbers[1] <= numbers[2]:
        raise ValueError(f"{label} : respectez borne basse ≤ valeur ≤ borne haute.")
    return numbers


def combine(left, right, operation):
    if left is None or right is None:
        return None
    return tuple(operation(a, b) for a, b in zip(left, right, strict=True))


def show(levels, decimals=2):
    if levels is None:
        return None
    return {key: round(val, decimals) for key, val in zip(("low", "base", "high"), levels, strict=True)}


def figure(value, separator="\u202f"):
    """An amount in French, never in scientific notation."""
    text = f"{value:,.2f}".rstrip("0").rstrip(".")
    return text.replace(",", separator).replace(".", ",")


def add(left, right):
    return combine(left, right, lambda a, b: a + b)


def multiply(left, right):
    return combine(left, right, lambda a, b: a * b)


def compare(payload):
    checked_object(payload, ("equipment_id", "context", "provenance", "currency", "criticality", "inputs", "actions",
                             "policy", "probability_evidence"), "comparaison")
    equipment = text_field(payload.get("equipment_id"), "identifiant de l'équipement")
    context = payload.get("context")
    if context not in ("OWNER_OPERATING_INPUT", "USER_SCENARIO"):
        raise ValueError("Indiquez s'il s'agit de valeurs réelles ou d'hypothèses.")
    reference = text_field(payload.get("provenance"), "source ou référence des hypothèses")
    currency = payload.get("currency")
    if not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("Saisissez un code de devise à trois lettres.")
    criticality = payload.get("criticality")
    if criticality not in (None, "LOW", "MEDIUM", "HIGH", "CRITICAL"):
        raise ValueError("Criticité invalide.")

    supplied = checked_object(payload.get("inputs", {}), INPUTS, "valeurs de fonctionnement")
    values = {key: quantity(supplied.get(key), FIELD_NAMES.get(key, key)) for key in INPUTS}
    slots = supplied.get("inspection_slots")
    if slots is not None and (type(slots) is not int or not 0 <= slots <= 1_000_000):
        raise ValueError("Le nombre de créneaux d'inspection doit être un entier positif ou nul.")
    options = checked_object(payload.get("actions", {}), ACTIONS, "interventions")
    policy = checked_object(payload.get("policy", {}), ("basis", "max_downtime_hours", "criticality_order", "reference",
                                                         "priority_probability_cutoff"),
                            "règle de décision")
    basis = policy.get("basis")
    if basis not in (None, "LOWEST_PLANNED_COST", "LOWEST_EXPECTED_COST"):
        raise ValueError("Règle de comparaison inconnue.")
    if policy:
        text_field(policy.get("reference"), "référence de la règle")
    limit = quantity(policy.get("max_downtime_hours"), "arrêt maximal")
    order = policy.get("criticality_order")
    if order is not None and (not isinstance(order, list) or len(order) != 4
                              or not all(isinstance(item, str) for item in order)
                              or set(order) != {"LOW", "MEDIUM", "HIGH", "CRITICAL"}):
        raise ValueError("Classez chaque criticité une seule fois, de la plus haute à la plus basse.")

    cutoff = policy.get("priority_probability_cutoff")
    if cutoff is not None and (type(cutoff) not in (int, float) or not 0 < cutoff < 1):
        raise ValueError("Le seuil de probabilité doit être entre 0 et 1.")
    probability = checked_object(payload.get("probability_evidence", {}),
                                 ("kind", "equipment_id", "reference", "horizon", "baseline_probability"),
                                 "preuve de probabilité")
    eligible_probability = False
    if probability:
        if (context != "OWNER_OPERATING_INPUT" or probability.get("kind") != "OWNER_ATTESTED_CALIBRATED"
                or probability.get("equipment_id") != equipment):
            raise ValueError("Un coût attendu exige une probabilité calibrée et attestée pour cet équipement.")
        text_field(probability.get("reference"), "référence de la calibration")
        text_field(probability.get("horizon"), "horizon commun des probabilités")
        eligible_probability = True
    baseline = quantity(probability.get("baseline_probability"), "probabilité de référence", maximum=1)
    priority = "RULE_OR_CALIBRATED_EVIDENCE_MISSING"
    if cutoff is not None and baseline is not None:
        if baseline[0] >= cutoff:
            priority = "AT_OR_ABOVE_RULE_THRESHOLD"
        elif baseline[2] < cutoff:
            priority = "BELOW_RULE_THRESHOLD"
        else:
            priority = "UNCERTAINTY_CROSSES_RULE_THRESHOLD"

    rate = values["production_units_per_hour"]
    hourly = values["downtime_cost_per_hour"]
    failure_hours = values["failure_downtime_hours"]
    failure_downtime = multiply(failure_hours, hourly)
    failure_cost, indirect = add(failure_downtime, values["failure_direct_cost"]), values["failure_indirect_cost"]
    if indirect is not None:
        failure_cost = add(failure_cost, indirect)
    rows = []
    for action, parameters in options.items():
        checked_object(parameters, ("direct_cost", "duration_hours", "residual_probability"), action)
        direct = quantity(parameters.get("direct_cost"), f"coût direct ({ACTION_NAMES[action]})")
        fixed = values.get(f"{action}_hours")
        duration = quantity(parameters.get("duration_hours"), f"durée ({ACTION_NAMES[action]})")
        if fixed is not None and duration is not None and fixed != duration:
            raise ValueError(f"Deux durées différentes : {ACTION_NAMES[action]}.")
        duration = fixed if fixed is not None else duration
        risk = quantity(parameters.get("residual_probability"), f"probabilité résiduelle ({ACTION_NAMES[action]})", maximum=1)
        if risk is not None and not eligible_probability:
            raise ValueError("Une probabilité résiduelle exige une calibration attestée et applicable.")
        downtime = multiply(duration, hourly)
        planned = add(direct, downtime)
        expected = add(planned, multiply(risk, failure_cost))
        constraints = []
        if action == "inspection" and (slots is None or slots == 0):
            constraints.append("INSPECTION_CAPACITY_UNCONFIRMED" if slots is None else "NO_INSPECTION_CAPACITY")
        if limit is not None and (duration is None or duration[2] > limit[0]):
            constraints.append("DOWNTIME_LIMIT_UNCONFIRMED" if duration is None else "DOWNTIME_LIMIT_AT_RISK")
        missing = [name for name, value in (("duration_hours", duration), ("direct_cost", direct),
                                           ("downtime_cost_per_hour", hourly)) if value is None]
        if basis == "LOWEST_EXPECTED_COST":
            if risk is None:
                missing.append("residual_probability")
            if failure_cost is None:
                missing.append("additional_failure_consequence")
        rows.append({"action": action, "duration_hours": show(duration, 3), "direct_cost": show(direct),
                     "lost_production_units": show(multiply(rate, duration), 3),
                     "downtime_cost": show(downtime), "planned_cost": show(planned),
                     "expected_total": show(expected), "constraints": constraints, "missing": missing})

    rank_key = {"LOWEST_PLANNED_COST": "planned_cost", "LOWEST_EXPECTED_COST": "expected_total"}.get(basis)
    comparable = [row for row in rows if not row["constraints"]]
    ranking = []
    stable = None
    if rank_key and len(comparable) >= 2 and all(row[rank_key] is not None for row in comparable):
        ordered = sorted(comparable, key=lambda row: (row[rank_key]["base"], row["action"]))
        ranking = [row["action"] for row in ordered]
        stable = all(left[rank_key]["high"] < right[rank_key]["low"] for left, right in zip(ordered, ordered[1:]))
    return {
        "status": "COMPARISON_READY" if ranking else "PARTIAL_OR_INSUFFICIENT_EVIDENCE",
        "equipment_id": equipment, "context": context, "provenance": reference, "currency": currency,
        "criticality": criticality, "priority_band": order.index(criticality) + 1 if order and criticality else None,
        "risk_priority": priority,
        "policy": policy, "probability_evidence": probability,
        "inputs": {key: show(value, 3) for key, value in values.items()},
        "failure_impact": {"lost_production_units": show(multiply(rate, failure_hours), 3),
                           "downtime_cost": show(failure_downtime), "additional_failure_consequence": show(failure_cost),
                           # Never counted as zero in silence: the reader is told that the total leaves them out.
                           "indirect_costs_included": indirect is not None},
        # The duration of an action may be written on its own line instead. It is then given, not missing.
        "missing_inputs": [key for key, value in values.items() if value is None and not any(
            key == row["action"] + "_hours" and row["duration_hours"] is not None for row in rows)],
        "alternatives": rows, "ranking": ranking, "ranking_stable_over_ranges": stable, "formulas": FORMULAS,
        "requires_technical_confirmation": True, "operational_action_authorized": False,
    }
