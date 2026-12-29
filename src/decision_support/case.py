"""Impact, propagation, repair-or-replace comparison and routing for one manufacturing diagnosis.

Every figure comes from the user. A missing value stays missing: it is named, never replaced.
"""
from src.manufacturing.fusion import NAMES
from . import routing
from .impact import add, checked_object, compare, multiply, quantity, show
from .options import compare_options
from .propagation import spread

FIELDS = ("equipment_id", "context", "provenance", "currency", "criticality", "failures", "production_units_per_hour",
          "downtime_cost_per_hour", "indirect_cost", "operating_hours_per_day", "budget", "max_downtime_hours", "options",
          "weights", "links", "machines")
SCENARIO = "SCENARIO"
COMBINATION = ("Plusieurs pannes réparées ensemble durent au moins autant que la plus longue et au plus la somme des durées. "
               "La valeur centrale est à mi-chemin. Les coûts directs s'additionnent.")
CONDITION = "Conséquences si les pannes signalées se produisent. Ce n'est pas un coût attendu : aucune probabilité calibrée n'existe."


def _levels(value):
    return None if value is None else tuple(value[key] for key in ("low", "base", "high"))


def _failures(prediction, supplied, rate, hourly):
    """One line per failure flagged by the diagnosis, then their joint stop and direct cost."""
    flagged = prediction.get("detected", []) + prediction.get("uncertain", []) or [SCENARIO]
    checked_object(supplied, flagged, "pannes. Seules les pannes signalées par le diagnostic sont acceptées")
    rows, hours, costs = [], [], []
    for mode in flagged:
        name, values = NAMES.get(mode, "Panne hypothétique"), checked_object(supplied.get(mode, {}), ("downtime_hours", "direct_cost"), mode)
        stop, direct = quantity(values.get("downtime_hours"), f"arrêt ({name})"), quantity(values.get("direct_cost"), f"coût direct ({name})")
        hours.append(stop)
        costs.append(direct)
        lost = multiply(stop, hourly)
        rows.append({"mode": mode, "name": name, "status": "HYPOTHETICAL" if mode == SCENARIO else
                     "DETECTED" if mode in prediction["detected"] else "UNCERTAIN",
                     "downtime_hours": show(stop, 3), "direct_cost": show(direct), "downtime_cost": show(lost),
                     "lost_production_units": show(multiply(stop, rate), 3), "cost": show(add(lost, direct))})
    stop = direct = None
    if all(value is not None for value in hours):
        longest, total = tuple(map(max, *hours, (0, 0, 0))), tuple(map(sum, zip(*hours, strict=True)))
        stop = longest[0], (longest[1] + total[1]) / 2, total[2]
    if all(value is not None for value in costs):
        direct = tuple(map(sum, zip(*costs, strict=True)))
    return rows, stop, direct


def assess(prediction, fusion, payload, rules=None):
    checked_object(payload, FIELDS, "évaluation de l'impact")
    rules = rules or routing.load()
    rate = quantity(payload.get("production_units_per_hour"), "unités par heure")
    hourly = quantity(payload.get("downtime_cost_per_hour"), "coût d'une heure d'arrêt")
    day = quantity(payload.get("operating_hours_per_day"), "heures de production par jour", maximum=24)
    budget, limit = quantity(payload.get("budget"), "budget"), quantity(payload.get("max_downtime_hours"), "arrêt maximal")
    supplied = payload.get("failures")
    rows, stop, direct = _failures(prediction, {} if supplied is None else supplied, rate, hourly)
    impact = compare({**{key: payload.get(key) for key in ("equipment_id", "context", "provenance", "currency", "criticality")},
                      "inputs": {"production_units_per_hour": show(rate, 6), "failure_downtime_hours": show(stop, 6),
                                 "downtime_cost_per_hour": show(hourly, 6), "failure_direct_cost": show(direct, 6),
                                 "failure_indirect_cost": payload.get("indirect_cost")}})
    spreading = spread(impact["equipment_id"], stop, payload.get("links"), payload.get("machines"))
    own = _levels(impact["failure_impact"]["additional_failure_consequence"])
    total = own if spreading["status"] == "NO_LINK_DECLARED" else add(own, _levels(spreading["total_cost"]))
    ratio = None
    if total and budget and budget[0] > 0:
        ratio = {"low": total[0] / budget[2], "high": total[2] / budget[0]}
    options = payload.get("options")
    if options is not None:
        checked_object(options, ("repair", "replacement"), "options d'intervention")
    economics = compare_options(options, hourly_cost=hourly, day=day, budget=budget, limit=limit,
                                weights=payload.get("weights") or rules["option_weights"]) if options else None
    if economics:
        economics["weights_source"] = "USER" if payload.get("weights") else "DEFAULT_RULES"
    stopped = spreading["stopped_machines"]
    direction = routing.route(prediction, fusion, {
        "criticality": impact["criticality"], "downtime_hours": show(stop, 3), "failure_cost_over_budget": ratio,
        "stopped_machines": stopped}, rules)
    missing = [key for key, value in (("production_units_per_hour", rate), ("downtime_cost_per_hour", hourly),
                                      ("downtime_hours", stop), ("direct_cost", direct), ("indirect_cost", payload.get("indirect_cost")),
                                      ("criticality", impact["criticality"]), ("budget", budget)) if value is None]
    return {"inputs": payload, **{key: impact[key] for key in ("equipment_id", "context", "provenance", "currency", "criticality")},
            "budget": show(budget), "failures": rows, "downtime_hours": show(stop, 3),
            "impact": impact["failure_impact"] | {"direct_cost": show(direct), "indirect_cost": show(quantity(payload.get("indirect_cost"), "coûts indirects")),
                                                  "total_with_propagation": show(total)},
            "missing": missing, "propagation": spreading, "economics": economics, "routing": direction,
            "rules": {"combination": COMBINATION, "condition": CONDITION}, "requires_human_validation": True}
