"""Repair or replace, on several criteria, from the user's own estimates and their ranges."""
from .impact import add, checked_object, multiply, quantity, show, text_field

OPTIONS = {"repair": "Réparer", "replacement": "Remplacer"}
CRITERIA = {"planned_cost": ("coût total planifié", True), "downtime_hours": ("temps d'arrêt", True),
            "lead_time_days": ("délai d'approvisionnement", True), "expected_months": ("durée de service attendue", False)}
FEASIBILITY = ("CONFIRMED", "UNCONFIRMED", "IMPOSSIBLE")
SUPPLIER = ("CONFIRMED", "HYPOTHETICAL", "UNAVAILABLE", "NOT_PROVIDED")
FIELDS = ("direct_cost", "duration_hours", "lead_time_days", "expected_months", "feasibility", "feasibility_reference",
          "supplier", "supplier_status", "waiting_stops_production")


def check_weights(value):
    value = checked_object(value, CRITERIA, "poids des critères")
    if set(value) != set(CRITERIA) or any(type(n) not in (int, float) or not 0 <= n <= 1 for n in value.values()) or not .999 <= sum(value.values()) <= 1.001:
        raise ValueError("Donnez un poids entre 0 et 1 à chaque critère. Leur somme doit faire 1.")
    return value


def _choice(value, allowed, default, label):
    if value is None:
        return default
    if value not in allowed:
        raise ValueError(f"Valeur inconnue : {label}.")
    return value


def _option(name, row, hourly_cost, day, budget, limit):
    label = OPTIONS[name].lower()
    checked_object(row, FIELDS, label)
    direct, duration = quantity(row.get("direct_cost"), f"coût ({label})"), quantity(row.get("duration_hours"), f"durée ({label})")
    lead, months = quantity(row.get("lead_time_days"), f"délai ({label})"), quantity(row.get("expected_months"), f"durée de service ({label})")
    feasibility = _choice(row.get("feasibility"), FEASIBILITY, "UNCONFIRMED", f"faisabilité ({label})")
    supplier = _choice(row.get("supplier_status"), SUPPLIER, "NOT_PROVIDED", f"fournisseur ({label})")
    waiting = row.get("waiting_stops_production")
    if waiting not in (None, True, False):
        raise ValueError(f"Indiquez si la machine s'arrête pendant l'attente ({label}).")
    proof = text_field(row["feasibility_reference"], f"preuve de faisabilité ({label})") if row.get("feasibility_reference") else None
    if feasibility == "CONFIRMED" and not proof:
        raise ValueError(f"Une faisabilité confirmée exige sa preuve ({label}).")
    who = text_field(row["supplier"], f"nom du fournisseur ({label})") if row.get("supplier") else None
    if supplier == "CONFIRMED" and not who:
        raise ValueError(f"Un fournisseur confirmé exige son nom ({label}).")

    missing = [key for key, value in (("direct_cost", direct), ("duration_hours", duration), ("lead_time_days", lead),
                                      ("expected_months", months), ("downtime_cost_per_hour", hourly_cost)) if value is None]
    downtime = duration
    if lead is None and waiting is not False:
        downtime = None  # An unknown wait may stop the machine for longer than the work itself.
    elif lead and lead[2] > 0:
        if waiting is None:
            missing.append("waiting_stops_production")
            downtime = None
        elif waiting:
            if day is None:
                missing.append("operating_hours_per_day")
            downtime = add(duration, multiply(lead, day))
    planned = add(direct, multiply(downtime, hourly_cost))
    blockers, warnings = [], []
    if feasibility != "CONFIRMED":
        (blockers if feasibility == "IMPOSSIBLE" else warnings).append("NOT_FEASIBLE" if feasibility == "IMPOSSIBLE" else "FEASIBILITY_UNCONFIRMED")
    if supplier != "CONFIRMED":
        (blockers if supplier == "UNAVAILABLE" else warnings).append("SUPPLIER_" + supplier)
    if budget is None:
        warnings.append("BUDGET_UNKNOWN")
    elif direct:
        if direct[0] > budget[2]:
            blockers.append("OVER_BUDGET")
        elif direct[2] > budget[0]:
            warnings.append("BUDGET_AT_RISK")
    if limit and downtime:
        if downtime[0] > limit[2]:
            blockers.append("DOWNTIME_LIMIT_EXCEEDED")
        elif downtime[2] > limit[0]:
            warnings.append("DOWNTIME_LIMIT_AT_RISK")
    monthly = None if planned is None or months is None or months[0] <= 0 else (planned[0] / months[2], planned[1] / months[1], planned[2] / months[0])
    values = {"planned_cost": planned, "downtime_hours": downtime, "lead_time_days": lead, "expected_months": months}
    return values, {"option": name, "direct_cost": show(direct), **{key: show(value, 3) for key, value in values.items()},
                    "cost_per_month": show(monthly), "feasibility": feasibility, "feasibility_reference": proof, "supplier": who,
                    "supplier_status": supplier, "blockers": blockers, "warnings": warnings, "missing": missing}


def compare_options(rows, *, hourly_cost=None, day=None, budget=None, limit=None, weights=None):
    """State which option is better on each criterion, then overall. Overlapping ranges are never ranked."""
    checked_object(rows, OPTIONS, "options")
    weights, values, table = check_weights(weights), {}, []
    for name in OPTIONS:
        values[name], row = _option(name, rows.get(name) or {}, hourly_cost, day, budget, limit)
        table.append(row)
    criteria = []
    for key, (label, lower) in CRITERIA.items():
        repair, replacement = values["repair"][key], values["replacement"][key]
        better = certain = None
        if repair and replacement:
            better = "EQUAL" if repair == replacement else "repair" if (repair[1] < replacement[1]) == lower else "replacement"
            certain = better == "EQUAL" or repair[2] < replacement[0] or replacement[2] < repair[0]
        criteria.append({"criterion": key, "label": label, "weight": weights[key], "better": better, "certain": certain})
    possible = [row for row in table if not row["blockers"]]
    result = {"options": table, "criteria": criteria, "weights": weights, "scores": None, "preferred": None, "stable": None,
              "method": "Score = somme des poids × valeur rapportée au maximum des deux options. Le plus bas est préférable. "
                        "Si les intervalles des deux scores se chevauchent, aucune option n'est désignée."}
    if len(possible) < 2:
        return result | {"verdict": "ONLY_POSSIBLE_OPTION" if possible else "NO_POSSIBLE_OPTION",
                         "preferred": possible[0]["option"] if possible else None}
    if any(row["better"] is None for row in criteria):
        return result | {"verdict": "INSUFFICIENT_DATA"}
    scores = {}
    for name in OPTIONS:
        total = (0, 0, 0)
        for key, (_, lower) in CRITERIA.items():
            top = max(values[option][key][2] for option in OPTIONS)
            if top:
                low, base, high = (n / top for n in values[name][key])
                total = add(total, tuple(weights[key] * n for n in ((low, base, high) if lower else (1 - high, 1 - base, 1 - low))))
        scores[name] = total
    best, other = sorted(scores, key=lambda name: scores[name][1])
    winners = {row["better"] for row in criteria} - {"EQUAL"}
    dominant = len(winners) == 1 and all(row["certain"] for row in criteria)
    stable = dominant or scores[best][2] < scores[other][0]
    return result | {"scores": {name: show(value, 3) for name, value in scores.items()}, "stable": stable,
                     "preferred": (winners.pop() if dominant else best) if stable else None,
                     "verdict": "DOMINANT_OPTION" if dominant else "BETTER_SCORE" if stable else "TOO_CLOSE"}
