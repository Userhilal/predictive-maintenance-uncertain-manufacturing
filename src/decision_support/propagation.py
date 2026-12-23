"""Consequences of a stopped machine on the machines it feeds. Only the declared links are used."""
from .impact import checked_object, multiply, quantity, show, text_field

MAXIMUM_LINKS = 40
RULE = ("Une machine alimentée s'arrête quand sa réserve est épuisée : heures d'arrêt = part touchée × (arrêt de la machine "
        "précédente − réserve). Si plusieurs chemins mènent à une machine, le plus long compte. Les arrêts ne sont pas additionnés. "
        "Ne donnez pas deux fois le même coût : le coût d'une heure d'arrêt concerne une seule machine.")


def _links(rows):
    if not isinstance(rows, list) or len(rows) > MAXIMUM_LINKS:
        raise ValueError(f"Déclarez au plus {MAXIMUM_LINKS} liens entre machines.")
    links, pairs = [], set()
    for row in rows:
        checked_object(row, ("source", "target", "buffer_hours", "share"), "lien entre machines")
        source, target = text_field(row.get("source"), "machine de départ du lien"), text_field(row.get("target"), "machine alimentée")
        name = f"{source} vers {target}"
        if source == target or (source, target) in pairs:
            raise ValueError(f"Lien en double ou vers la même machine : {name}.")
        pairs.add((source, target))
        buffer, share = quantity(row.get("buffer_hours"), f"réserve ({name})"), quantity(row.get("share"), f"part touchée ({name})", maximum=1)
        if buffer is None or share is None:
            raise ValueError(f"Renseignez la réserve et la part touchée du lien {name}. Écrivez 0 s'il n'y a aucune réserve.")
        links.append((source, target, buffer, share))
    return links


def _order(start, links):
    """Machines reachable from `start`, each after every machine that feeds it. A loop is refused."""
    done, active, order = set(), set(), []

    def visit(name):
        if name in active:
            raise ValueError("Les liens entre machines forment une boucle. Retirez-en un.")
        if name in done:
            return
        active.add(name)
        for source, target, _, _ in links:
            if source == name:
                visit(target)
        active.discard(name)
        done.add(name)
        order.append(name)
    visit(start)
    return order[::-1]


def spread(equipment, outage, rows, machines=None):
    """Hours, lost units and cost for each machine reached. `outage` is (low, base, high) hours, or None."""
    links = _links(rows or [])
    machines = checked_object(machines or {}, {name for link in links for name in link[:2]}, "machines reliées")
    values = {}
    for name, row in machines.items():
        checked_object(row, ("production_units_per_hour", "downtime_cost_per_hour"), f"machine {name}")
        values[name] = {key: quantity(row.get(key), f"{key} ({name})") for key in ("production_units_per_hour", "downtime_cost_per_hour")}
    order = _order(equipment, links)
    empty = {"machines": [], "stopped_machines": None, "total_cost": None, "without_cost": [], "rule": RULE}
    if not links:
        return empty | {"status": "NO_LINK_DECLARED"}
    if len(order) == 1:
        raise ValueError(f"Aucun lien ne part de {equipment}. Vérifiez les noms des machines.")
    if outage is None:
        return empty | {"status": "OUTAGE_UNKNOWN"}
    hours, via = {equipment: outage}, {}
    for name in order:
        for source, target, buffer, share in links:
            if source != name:
                continue
            low, base, high = hours[name]
            reached = (share[0] * max(0, low - buffer[2]), share[1] * max(0, base - buffer[1]), share[2] * max(0, high - buffer[0]))
            known = hours.get(target)
            if known is None or reached[1] > known[1]:
                via[target] = name
            hours[target] = reached if known is None else tuple(map(max, known, reached))
    result, costs = [], []
    for name in order[1:]:
        row = values.get(name, {})
        cost = multiply(hours[name], row.get("downtime_cost_per_hour")) if hours[name][2] else (0, 0, 0)
        path = [name]
        while path[0] != equipment:
            path.insert(0, via[path[0]])
        result.append({"machine": name, "path": path, "stopped_hours": show(hours[name], 3), "cost": show(cost),
                       "lost_production_units": show(multiply(hours[name], row.get("production_units_per_hour")), 3)})
        costs.append(cost)
    reached = [hours[name] for name in order[1:]]
    known = [cost for cost in costs if cost is not None]
    return {"status": "COMPUTED", "machines": result, "rule": RULE,
            "stopped_machines": {key: sum(row[i] > 0 for row in reached) for i, key in enumerate(("low", "base", "high"))},
            # A partial sum would look like the whole cost, so it is given only when every reached machine has one.
            "total_cost": show(tuple(map(sum, zip(*known, strict=True)))) if len(known) == len(costs) else None,
            "without_cost": [row["machine"] for row, cost in zip(result, costs, strict=True) if cost is None]}
