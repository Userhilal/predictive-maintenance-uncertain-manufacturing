"""One case from the first reading to the end of the intervention, and what waits for somebody.

Everything is read from the saved records. The pages, the agent and the overview use this module, so they always say the same thing.
Nothing here computes a score, writes a record or takes a decision.
"""
from datetime import datetime, timedelta

from src.decision_support.labels import OWNER_INPUT
from src.manufacturing.fusion import NAMES
from src.store import ACTIONS

STEPS = (("WATCH", "Surveiller"), ("DIAGNOSE", "Diagnostiquer"), ("UNDERSTAND", "Comprendre"), ("DECIDE", "Décider"), ("ACT", "Agir et suivre"))
ACTIVE = ("OPEN", "IN_PROGRESS", "ON_HOLD")
RANK = {"URGENT": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
SILENT = ("OUT_OF_DISTRIBUTION", "INSUFFICIENT_INFORMATION")
MOVES = {"OPEN": "Commencer l'intervention", "ON_HOLD": "Reprendre l'intervention", "IN_PROGRESS": "Terminer l'intervention et écrire le compte rendu"}


def _action(label, page):
    return {"label": label, "page": page}


def _order(proposal):
    if not proposal or not proposal["work_order_id"]:
        return None
    plan = proposal["work_order_plan"] or {}
    return {"id": proposal["work_order_id"], "status": proposal["work_order_status"], "priority": plan.get("priority"), "start": plan.get("start"),
            "hours": plan.get("hours"), "conflicts": len(proposal["conflicts"]), "shortages": proposal["shortages"],
            "closed": (proposal["closing"] or {}).get("at"), "used": (proposal["closing"] or {}).get("used", [])}


def _machine(record):
    """The subject, the result, the evidence and the state of the reading of a machine."""
    prediction, visual, case = record["prediction"], record.get("visual"), record.get("assessment")
    rows = [row for row in prediction["modes"] if row["status"] in ("DETECTED", "UNCERTAIN")]
    return {
        "title": f"Diagnostic nº {record['id']}", "equipment": case["equipment_id"] if case else None, "result": prediction["status"],
        "signals": [{"name": row["name"], "status": row["status"], "score": row["score"], "threshold": row["threshold"], "reliability": row.get("reliability")} for row in rows],
        "unsupported": [row["name"] for row in prediction["modes"] if row["status"] == "UNSUPPORTED"],
        "explained": any(row.get("contributions") for row in prediction["modes"]), "reasons": prediction.get("reasons", []),
        "photo": {"status": visual["status"], "score": visual.get("anomaly_score"), "agreement": record["fusion"]["state"]} if visual else None,
        "impact": {"route": case["routing"]["label"], "missing": len(case["missing"]), "currency": case["currency"],
                   "cost": case["impact"]["additional_failure_consequence"], "criticality": case["criticality"]} if case else None}


def _vehicle(record):
    risk, left = record["risk"], record["remaining_time"]
    survival = record["survival"]
    return {
        "title": f"Véhicule {record['vehicle']}", "equipment": f"Véhicule {record['vehicle']}", "result": risk["level"], "vehicle": record["vehicle"],
        "step": record["observation_step"], "signals": [{"name": "Score de risque", "status": risk["level"], "score": risk["score"], "threshold": risk["threshold"], "reliability": None}],
        "unsupported": [], "explained": bool(survival.get("cox_explanation")), "reasons": record["warnings"], "photo": None, "impact": None,
        "remaining": None if survival["extrapolated"] else {"median": left["median"], "low": left["q10"], "high": left["q90"], "unit": left["unit"]}}


def _decide(industrial, signalled, silent, case, proposal, home):
    """The state of the fourth step, its detail and the action it waits for."""
    if proposal and proposal["status"] in ("PENDING", "APPROVED", "REJECTED"):
        number = f"Proposition nº {proposal['id']}"
        if proposal["status"] == "PENDING":
            return "CURRENT", f"{number} en attente d'un approbateur", _action("Faire valider la proposition", f"decisions/pending/{proposal['id']}")
        return "DONE", f"{number} {'approuvée' if proposal['status'] == 'APPROVED' else 'refusée'}", None
    if silent:
        return "BLOCKED", "Le modèle ne répond pas : aucune décision ne peut s'appuyer sur ce résultat", _action("Vérifier et reprendre les mesures", f"{home}/measures")
    if not signalled:
        return "NOT_NEEDED", "Aucune alerte : aucune intervention à proposer", None
    if not industrial:
        return "CURRENT", "Seuil de revue atteint, sans proposition active pour ce relevé", _action("Analyser le dernier relevé", home)
    if not case["impact"]:
        return "CURRENT", "Impact de la panne à évaluer", _action("Évaluer l'impact", f"{home}/impact")
    return "CURRENT", f"Orientation : {case['impact']['route'].lower()}", _action("Proposer une intervention", f"{home}/impact")


def _act(proposal, order, decided):
    if not proposal or proposal["status"] != "APPROVED":
        return ("NOT_NEEDED", "Aucune intervention", None) if decided in ("NOT_NEEDED", "DONE") else ("TODO", "Commence après l'approbation", None)
    page = f"decisions/approved/{proposal['id']}"
    name = f"Ordre de travail nº {order['id']}"
    if order["status"] == "DONE":
        return "DONE", f"{name} terminé", None
    if order["status"] == "CANCELLED":
        return "DONE", f"{name} annulé", None
    if not order["start"]:
        return "CURRENT", f"{name} sans date", _action("Planifier l'intervention", page)
    if order["conflicts"]:
        return "CURRENT", f"{name} : la même ressource est demandée deux fois", _action("Régler le conflit de planning", page)
    when = datetime.fromisoformat(order["start"])
    return "CURRENT", f"{name}, prévu le {when:%d/%m/%Y à %H:%M}", _action(MOVES[order["status"]], page)


def case(store, context, identifier, signed_in=True):
    """The whole file of one saved analysis: what is known, the five steps and the next useful action.

    Somebody without an account does not read the real operating values of another person.
    """
    record, industrial = store.prediction(identifier, context), context == "MANUFACTURING"
    subject = _machine(record) if industrial else _vehicle(record)
    if subject["impact"] and not signed_in and record["assessment"]["context"] == OWNER_INPUT:
        subject["impact"] = {"route": subject["impact"]["route"], "restricted": True}
    found = store.decision_center(identifier)
    proposal = next((row for row in found if row["status"] != "SUPERSEDED"), None)
    order, report = _order(proposal), store.latest_report(identifier)
    history = store.history(prediction=identifier)
    changed = max((row["created"] for row in history if row["action"] != "REPORT_CREATED"), default=record["created"])
    home = f"diagnosis/{identifier}" if industrial else f"fleet/{record['vehicle']}/{identifier}"
    silent = subject["result"] in SILENT or not industrial and record["survival"]["extrapolated"] and subject["result"] != "REVIEW"
    signalled = subject["result"] in ("FAILURE_DETECTED", "UNCERTAIN", "REVIEW")
    decided, decision, next_action = _decide(industrial, signalled, subject["result"] in SILENT, subject, proposal, home)
    acting, action, follow = _act(proposal, order, decided)
    next_action = next_action or follow
    finished = report and report["created"] >= changed
    if not next_action:
        next_action = (_action("Relire le rapport", f"/reports/{report['id']}") if finished else
                       _action("Mettre à jour le rapport" if report else "Créer le rapport", f"{home}/report"))
    read = {"FAILURE_DETECTED": "Défaillance prédite", "UNCERTAIN": "Résultat incertain", "NO_FAILURE_DETECTED": "Aucune défaillance prédite", "OUT_OF_DISTRIBUTION": "Hors du domaine du modèle",
            "INSUFFICIENT_INFORMATION": "Mesures insuffisantes", "REVIEW": "Seuil de revue atteint", "ROUTINE": "Sous le seuil de revue"}[subject["result"]]
    explained = ("Facteurs du score disponibles" if industrial else "Facteurs de l'estimation de survie disponibles") if subject["explained"] else "Aucune explication retenue"
    if subject["photo"]:
        explained += ", photo jointe"
    evidence = f"{home}/results" if industrial else home
    pages = (f"{home}/measures" if industrial else home, evidence, evidence,
             f"decisions/{proposal['status'].lower()}/{proposal['id']}" if proposal else f"{home}/impact" if industrial and signalled else None,
             f"decisions/approved/{proposal['id']}" if order else None)
    states = (("DONE", "Mesures enregistrées" if industrial else f"Relevé au pas {record['observation_step']:g}".replace(".", ",")), ("BLOCKED" if subject["result"] in SILENT else "DONE", read),
              ("BLOCKED" if silent else "DONE" if subject["explained"] else "NOT_NEEDED", explained), (decided, decision), (acting, action))
    others = [row for row in store.active_on(subject["equipment"], context) if row["prediction_id"] != identifier] if subject["equipment"] else []
    return subject | {
        "context": context, "id": identifier, "created": record["created"], "home": home, "signalled": signalled,
        "steps": [{"key": key, "label": label, "state": state, "detail": detail, "page": page}
                  for (key, label), (state, detail), page in zip(STEPS, states, pages, strict=True)],
        "next": next_action, "report": report | {"up_to_date": bool(finished)} if report else None, "order": order,
        "proposal": {key: proposal[key] for key in ("id", "status", "version", "action", "created", "submitted_by", "decided_by", "decided")} | {
            "name": ACTIONS.get(proposal["action"], "Inspecter le composant X"), "priority": (proposal["plan"] or {}).get("priority")} if proposal else None,
        "others": others, "history": history}


def _row(kind, rank, title, detail, page, context):
    return {"kind": kind, "rank": rank, "title": title, "detail": detail, "page": page, "context": context}


def attention(store, now=None):
    """What waits for somebody, the most pressing first. Each line names its record and its page.

    The order is a written rule, not a score: late interventions, then clashes and shortages, then what an approver must read, then what
    has no date, then predicted failures whose impact nobody assessed.
    """
    now, rows = now or datetime.now(), []
    for row in store.decision_center():
        industrial, plan = row["context"] == "MANUFACTURING", row["work_order_plan"] or row["plan"] or {}
        name = f"{ACTIONS.get(row['action'], 'Inspecter le composant X')} : {row['equipment']}"
        urgent, start = RANK.get(plan.get("priority"), 2), plan.get("start")
        if row["work_order_status"] in ACTIVE:
            page, number = f"decisions/approved/{row['id']}", f"Ordre de travail nº {row['work_order_id']}"
            end = datetime.fromisoformat(start) + timedelta(hours=plan["hours"]) if start else None
            if end and end < now:
                rows.append(_row("LATE", urgent, name, f"{number} devait finir le {end:%d/%m/%Y à %H:%M}", page, row["context"]))
            elif start and row["work_order_status"] == "OPEN" and datetime.fromisoformat(start) < now:
                rows.append(_row("LATE", urgent, name, f"{number} devait commencer le {datetime.fromisoformat(start):%d/%m/%Y à %H:%M}", page, row["context"]))
            if not start:
                rows.append(_row("NO_DATE", urgent, name, f"{number} approuvé, sans date", page, row["context"]))
        elif row["status"] == "PENDING":
            page = f"decisions/pending/{row['id']}"
            detail = f"Proposition nº {row['id']} à valider" + ("" if industrial else f", score {row['score']:.3f} pour un seuil de {row['threshold']:.3f}".replace(".", ","))
            rows.append(_row("TO_APPROVE", urgent if industrial else 2 - min(row["score"], 1), name, detail, page, row["context"]))
        else:
            continue
        if row["conflicts"]:
            rows.append(_row("CONFLICT", urgent, name, f"Proposition nº {row['id']} : ressource demandée deux fois sur le même créneau", "decisions/planning", row["context"]))
        if row["shortages"]:
            rows.append(_row("SHORTAGE", urgent, name, f"Proposition nº {row['id']} : stock déclaré insuffisant", "decisions/resources", row["context"]))
    for row in store.unassessed():
        names = " et ".join(NAMES[mode].lower() for mode in row["detected"]) or "résultat incertain"
        rows.append(_row("NO_IMPACT", 1, f"Diagnostic nº {row['id']}", f"{names[:1].upper()}{names[1:]} : impact à évaluer", f"diagnosis/{row['id']}/impact", "MANUFACTURING"))
    order = ("LATE", "CONFLICT", "SHORTAGE", "TO_APPROVE", "NO_DATE", "NO_IMPACT")
    return sorted(rows, key=lambda row: (order.index(row["kind"]), row["rank"]))


def overview(store, fleet=None, limit=60):
    """The figures of the first page. Each one is counted in the records at this moment, and has a page."""
    counts, waiting, orders = store.monitoring(), attention(store), store.decision_center()
    active = [row for row in orders if row["work_order_status"] in ACTIVE]
    planned = sorted((row for row in active if (row["work_order_plan"] or {}).get("start")), key=lambda row: row["work_order_plan"]["start"])
    return {"users": counts["users"], "outcomes": counts["manufacturing_outcomes"], "fleet_levels": counts["fleet_levels"], "predictions": counts["predictions"],
            "proposals": counts["proposals"], "work_orders": counts["work_orders"], "attention": waiting[:limit], "attention_total": len(waiting),
            "attention_kinds": {kind: sum(row["kind"] == kind for row in waiting) for kind in {row["kind"] for row in waiting}},
            "planned": [{"proposal": row["id"], "order": row["work_order_id"], "equipment": row["equipment"], "context": row["context"], "status": row["work_order_status"],
                         "start": row["work_order_plan"]["start"], "hours": row["work_order_plan"]["hours"], "priority": row["work_order_plan"]["priority"]} for row in planned[:5]],
            "recent": store.records(6)["records"], "fleet": fleet.exposure() if fleet else None}
