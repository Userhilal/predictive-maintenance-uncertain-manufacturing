"""Priority, dates and resources of an intervention. Overlaps are reported, never settled by the software."""
from datetime import datetime, timedelta

from .impact import checked_object, text_field

FIELDS = ("priority", "start", "hours", "resources", "assignee", "note")
PRIORITIES = ("LOW", "MEDIUM", "HIGH", "URGENT")
ACTIVE = ("OPEN", "IN_PROGRESS", "ON_HOLD")


def check(plan, *, now=None, before=None, started=False):
    """Return a clean plan. A date without a duration, or the reverse, cannot be placed in a schedule.

    `before` is the plan in force of a work order. Its own start may be in the past, so that a late or running intervention can
    be extended. A running intervention keeps its start, and a new duration cannot end in the past.
    """
    now, before = now or datetime.now(), before or {}
    plan = checked_object(plan, FIELDS, "planification")
    if plan.get("priority") not in PRIORITIES:
        raise ValueError("Choisissez une priorité.")
    start, hours, resources = plan.get("start"), plan.get("hours"), plan.get("resources") or []
    if (start is None) != (hours is None):
        raise ValueError("Donnez la date de début et la durée ensemble.")
    if start is not None:
        try:
            moment = datetime.strptime(start, "%Y-%m-%dT%H:%M")
        except (TypeError, ValueError):
            raise ValueError("Saisissez une date et une heure de début valides.") from None
        same = start == before.get("start")
        if not same and (moment.date() < now.date() or moment.year > 2100):
            raise ValueError("La date de début est déjà passée ou trop lointaine.")
        if type(hours) not in (int, float) or not 0 < hours <= 2000:
            raise ValueError("La durée doit être comprise entre 0 et 2000 heures.")
        if same and hours != before.get("hours") and moment + timedelta(hours=hours) < now:
            raise ValueError("Avec cette durée, l'intervention serait déjà finie. Indiquez une durée plus longue.")
    if started and before.get("start") and start != before["start"]:
        raise ValueError("Cette intervention a commencé. Gardez son début et changez sa durée.")
    if not isinstance(resources, list) or len(resources) > 10:
        raise ValueError("Indiquez au plus 10 ressources.")
    named = []
    for name in resources:
        name = text_field(name, "nom de la ressource")
        if name.casefold() not in {other.casefold() for other in named}:
            named.append(name)
    optional = {key: text_field(plan[key], label) if plan.get(key) else None
                for key, label in (("assignee", "responsable"), ("note", "remarque"))}
    return {"priority": plan["priority"], "start": start, "hours": hours, "resources": named, **optional}


def _names(plan):
    """The people and resources of a plan, by their name in lower case."""
    return {name.casefold(): name for name in [*plan["resources"], *([plan["assignee"]] if plan["assignee"] else [])]}


def shortages(items, stock):
    """Parts asked by more plans than the declared stock holds, by plan. A part is reserved once by each plan that names it."""
    needs = {}
    for key, plan in items:
        for name in _names(plan):
            if stock.get(name, ("", 0))[0] == "PART":
                needs.setdefault(name, []).append(key)
    found = {}
    for name, keys in needs.items():
        if len(keys) > stock[name][1]:
            for key in keys:
                found.setdefault(key, []).append(name)
    return found


def conflicts(items, stock=None):
    """Pairs of planned interventions that need the same person or resource at the same time.

    `items` is a list of (key, plan). Durations are continuous hours from the start. `stock` gives the kind and the quantity of the
    declared resources: a team of two or two identical tools can serve two interventions, and a part has a stock, not a schedule.
    """
    stock = stock or {}
    placed = []
    for key, plan in items:
        if plan and plan.get("start"):
            start = datetime.strptime(plan["start"], "%Y-%m-%dT%H:%M")
            needs = {name: text for name, text in _names(plan).items() if stock.get(name, ("", 1))[0] != "PART"}
            placed.append((key, start, start + timedelta(hours=plan["hours"]), needs))

    def crowded(name, low, high):
        """Whether more interventions need this resource at one moment of the period than there are units."""
        holders = [(start, end) for _, start, end, needs in placed if name in needs and start < high and low < end]
        return any(sum(start <= moment < end for start, end in holders) > stock.get(name, ("", 1))[1]
                   for moment in {max(low, start) for start, _ in holders})
    found = {}
    for i, (key, start, end, needs) in enumerate(placed):
        for other, other_start, other_end, other_needs in placed[i + 1:]:
            if not (start < other_end and other_start < end):
                continue
            shared = [needs[name] for name in needs.keys() & other_needs.keys() if crowded(name, max(start, other_start), min(end, other_end))]
            if shared:
                found.setdefault(key, []).append({"with": other, "resources": sorted(shared)})
                found.setdefault(other, []).append({"with": key, "resources": sorted(shared)})
    return found
