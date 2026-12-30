"""Separate manufacturing and fleet report templates, built only from stored results."""
from html import escape

from src.decision_support import labels
from src.decision_support.impact import figure
from src.decision_support.routing import LEVEL_NAMES
from src.manufacturing.fusion import COMPONENTS, NAMES
from src.manufacturing.predict import LABELS, UNITS, shown
from src.manufacturing.interpretation import XAI_SCOPE
from src.store import ACTIONS

ROLES = {"possible_cause": "Cause possible, à confirmer", "inspection": "Vérification recommandée",
         "measurement": "Mesure à vérifier", "prevention": "Maintenance préventive",
         "action": "Action à envisager", "repair_or_replace": "Réparer ou remplacer", "safety": "Sécurité"}
WORDS = {
    "FAILURE_DETECTED": "Défaillance prédite", "NO_FAILURE_DETECTED": "Aucune défaillance prédite",
    "UNCERTAIN": "Incertain", "INSUFFICIENT_INFORMATION": "Mesures insuffisantes",
    "OUT_OF_DISTRIBUTION": "Hors du domaine du modèle", "DETECTED": "Prédit", "NOT_DETECTED": "Non prédit",
    "ABSTAINED": "Sans réponse", "UNSUPPORTED": "Non pris en charge",
    "VISIBLE_ANOMALY": "Anomalie visible", "NO_VISIBLE_ANOMALY": "Aucune anomalie visible",
    "INCONCLUSIVE": "Image non concluante", "POOR_QUALITY": "Image de qualité insuffisante",
    "UNSUPPORTED_IMAGE": "Image hors sujet", "TABULAR_ONLY": "Mesures seules",
    "TABULAR_WITH_VISUAL": "Mesures et image pertinente",
    "TABULAR_WITH_INCONCLUSIVE_VISUAL": "Mesures seules, la photo ne tranche pas",
    "POTENTIAL_CONTRADICTION": "Contradiction possible", "INSUFFICIENT_EVIDENCE": "Preuves insuffisantes",
    "UNSUPPORTED_MODALITY": "L'image ne peut pas appuyer ce résultat",
    "REVIEW": "Revue suggérée", "ROUTINE": "Sous le seuil de revue",
    "PENDING": "En attente", "APPROVED": "Approuvée", "REJECTED": "Refusée", "SUPERSEDED": "Remplacée",
    "OPEN": "ouvert", "IN_PROGRESS": "en cours", "DONE": "terminé", "CANCELLED": "annulé", "ON_HOLD": "en pause",
    "DIAGNOSIS_RECORDED": "Diagnostic enregistré", "IMPACT_ASSESSED": "Impact évalué", "IMPACT_REMOVED": "Évaluation de l'impact retirée",
    "IMAGE_EVIDENCE_ADDED": "Image ajoutée", "IMAGE_EVIDENCE_REMOVED": "Image retirée", "WORK_ORDER_PLANNED": "Intervention planifiée",
    "PROPOSAL_CREATED": "Proposition créée", "PROPOSAL_APPROVED": "Proposition approuvée",
    "PROPOSAL_REJECTED": "Proposition refusée", "PROPOSAL_SUPERSEDED": "Proposition remplacée",
    "WORK_ORDER_CREATED": "Ordre de travail créé", "WORK_ORDER_UPDATED": "Ordre de travail modifié", "PART_USED": "Pièce sortie du stock",
    "REPORT_CREATED": "Rapport créé", "VEHICLE_EVALUATED": "Véhicule analysé",
}
RECORDS = {"prediction": "Analyse", "proposal": "Proposition", "work_order": "Ordre de travail", "report": "Rapport",
           "document": "Document", "agent_run": "Demande à l'agent", "user": "Compte", "resource": "Ressource"}
ALGORITHMS = {"logistic": "Régression logistique", "forest": "Forêt aléatoire", "extra_trees": "Arbres extrêmement aléatoires", "boosting": "Boosting par histogrammes"}
POLICY = ("Revue quand le score atteint les 5 % les plus élevés, mesurés sur un relevé par véhicule. "
          "Proposition académique, non approuvée pour l'exploitation.")
ORIGINS = {"NEW_PICTURE": "Absente de la bibliothèque de référence", "NEAR_TRAINING_PICTURE": "Presque identique à une image d'entraînement", "CATALOG_TEST_PICTURE": "Bibliothèque de référence, réservée au test",
           "CATALOG_TRAINING_PICTURE": "Bibliothèque de référence, peut-être vue à l'entraînement. Ce résultat n'est pas un test équitable."}
PROVENANCE = {"c1_package_sha256": "SHA-256 du score de risque (C1)", "c1_run_id": "Exécution du score de risque (C1)",
              "survival_run_id": "Exécution des modèles de survie",
              "survival_parameters_sha256": "SHA-256 des paramètres de survie"}


RESERVED = "Texte réservé aux personnes connectées"
VISITOR, HIDDEN = "visiteur local", "Nom masqué"
UNSAID = "Connectez-vous pour lire ce texte."  # A text typed by a person may name somebody.
PEOPLE = ("actor", "assignee", "by", "decided_by", "submitted_by")
TYPED_ROWS = ("Motif", "Remarque")
NAMED_ROWS = ("Proposée par", "Responsable", "Ressources")  # A resource may be a person: its list needs an account too.
CLOSING = {"DONE": "Compte rendu", "CANCELLED": "Motif de l'annulation"}
OPERATING_SECTIONS = ("Impact de la panne", "Effet sur les autres machines", "Analyse économique : réparer ou acheter", "Orientation de la décision")


def masked(value):
    """The same data without the names of the people who have an account, for somebody who has none."""
    if isinstance(value, list):
        return [masked(item) for item in value]
    if isinstance(value, dict):
        case = value.get("assessment")
        if isinstance(case, dict) and case.get("context") == labels.OWNER_INPUT:
            value = value | {"assessment": None, "assessment_restricted": True}
        # The software writes the reason of a fleet proposal, a person writes the others. The journal keeps the reason of a decision too.
        typed = {"decision_reason"} | ({"reason"} if value.get("context") == "MANUFACTURING" and "submitted_by" in value else set())
        shown = {}
        for key, item in value.items():
            if key in PEOPLE and isinstance(item, str) and item != VISITOR:
                shown[key] = HIDDEN
            elif key == "resources" and item:
                shown[key] = [HIDDEN]
            elif key in typed and item:
                shown[key] = UNSAID
            elif key == "estimate" and isinstance(item, dict) and item.get("context") == labels.OWNER_INPUT:
                shown[key] = {"restricted": True}
            else:
                shown[key] = masked(item)
                for inside in {"detail": ("reason", "note"), "plan": ("note",), "work_order_plan": ("note",), "closing": ("note",)}.get(key, ()):
                    if isinstance(item, dict) and item.get(inside):
                        shown[key][inside] = UNSAID
        return shown
    return value


def _masked_row(section, row):
    if section["title"].startswith("Historique") and row[1] != VISITOR:
        return [row[0], HIDDEN, *row[2:]]
    if len(row) == 2 and row[0] in NAMED_ROWS:
        return [row[0], HIDDEN]
    if section["title"] == "Intervention proposée" and row[0] in TYPED_ROWS:
        return [row[0], UNSAID]
    if len(row) == 2 and row[0] in CLOSING.values():
        return [row[0], UNSAID]
    if len(row) == 2 and row[0] == "Décision" and " par " in row[1]:
        return [row[0], row[1].split(" par ")[0] + ". Connectez-vous pour lire par qui et pourquoi."]
    return row


def readable(report, user):
    """The report this person may read. Names of people, and titles and pages of non-public documents, need an account.

    A saved report never changes. The rows are left out when it is read, so reports saved earlier are covered too.
    """
    if user:
        return report
    sections = []
    operating = any(section["title"] == "Impact de la panne" and
                    ["Origine des valeurs", labels.CONTEXTS[labels.OWNER_INPUT]] in section.get("rows", [])
                    for section in report["sections"])
    for section in report["sections"]:
        if operating and section["title"] in OPERATING_SECTIONS:
            if section["title"] == "Impact de la panne":
                sections.append({"title": section["title"], "notes": ["Connectez-vous pour lire les valeurs d'exploitation."]})
            continue
        rows = [row for row in section.get("rows", []) if len(row) < 2 or row[1] != RESERVED]
        if len(rows) < len(section.get("rows", [])):
            section = section | {"rows": rows, "notes": ["Des documents réservés ont été trouvés. Connectez-vous pour voir leurs références."] + section.get("notes", [])}
        sections.append(section | {"rows": [_masked_row(section, row) for row in section["rows"]]} if section.get("rows") else section)
    return report | {"sections": sections}


def words(code):
    return WORDS.get(code, str(code).replace("_", " ").capitalize())


def record_name(code):
    """The object of an audit event in words: `work_order:3` becomes « Ordre de travail nº 3 »."""
    kind, _, name = str(code).partition(":")
    label = RECORDS.get(kind)
    return code if label is None else f"{label} nº {name}" if name.isdecimal() else f"{label} {name}"


def algorithm(code):
    """The name of a compared model in words: `forest_physical`."""
    family = next((name for name in ALGORITHMS if code.startswith(name)), None)
    if family is None:
        return code
    return (ALGORITHMS[family] + (", classes équilibrées" if "balanced" in code else "") +
            (", avec grandeurs physiques" if code.endswith("physical") else ", mesures brutes" if code.endswith("raw") else ""))


def _range(levels, unit=""):
    if levels is None:
        return "Non fourni"
    unit = f" {unit}" if unit else ""
    low, base, high = (figure(levels[key]) for key in ("low", "base", "high"))
    return base + unit if low == high else f"{base}{unit} (de {low} à {high})"


def _case(case):
    """Impact, propagation, comparison and routing. Every amount is the user's own estimate."""
    if not case:
        return [{"title": "Impact, analyse économique et orientation", "notes": [
            "Non évalués : aucune valeur de production ou de coût n'a été fournie. Aucune n'est supposée."]}]
    currency, impact, spread, economics, direction = (case["currency"], case["impact"], case["propagation"], case["economics"], case["routing"])
    missing = [labels.IMPACT_FIELDS[name] for name in case["missing"]]
    sections = [{"title": "Impact de la panne", "rows": [
        ["Équipement", case["equipment_id"]], ["Origine des valeurs", labels.CONTEXTS[case["context"]]], ["Source déclarée", case["provenance"]],
        ["Criticité déclarée", labels.CRITICALITY.get(case["criticality"], "Non fournie")],
        *[[f"{row['name']} ({labels.FAILURE_STATES[row['status']].lower()})", f"Arrêt : {_range(row['downtime_hours'], 'h')}. Coût : {_range(row['cost'], currency)}"]
          for row in case["failures"]],
        ["Arrêt total", _range(case["downtime_hours"], "h")], ["Production perdue", _range(impact["lost_production_units"], "unités")],
        ["Coût de l'arrêt", _range(impact["downtime_cost"], currency)], ["Coût direct", _range(impact["direct_cost"], currency)],
        ["Coûts indirects", _range(impact["indirect_cost"], currency)],
        ["Coût total de la panne", _range(impact["additional_failure_consequence"], currency)]],
        "notes": [case["rules"]["condition"], *([case["rules"]["combination"]] if len(case["failures"]) > 1 else []),
                  *([] if impact["indirect_costs_included"] else ["Le total ne contient aucun coût indirect, car aucun n'a été fourni."]),
                  *(["Valeurs non fournies : " + ", ".join(missing) + "."] if missing else [])]}]
    if spread["status"] == "COMPUTED":
        sections.append({"title": "Effet sur les autres machines", "columns": ["Machine", "Chemin", "Arrêt", "Coût"], "rows": [
            [row["machine"], " → ".join(row["path"]), _range(row["stopped_hours"], "h"), _range(row["cost"], currency)] for row in spread["machines"]],
            "notes": [f"Coût total avec les autres machines : {_range(impact['total_with_propagation'], currency)}.", spread["rule"]]})
    else:
        sections.append({"title": "Effet sur les autres machines", "notes": [
            "Non évalué : aucun lien entre machines n'a été déclaré." if spread["status"] == "NO_LINK_DECLARED"
            else "Non évalué : la durée d'arrêt de la machine est inconnue."]})
    if economics:
        repair, replacement = economics["options"]

        def both(label, show):
            return [label, show(repair), show(replacement)]

        def limits(codes, none="Aucune"):
            return ". ".join(labels.LIMITS[code] for code in codes) or none
        names = {"repair": "Réparer", "replacement": "Remplacer", "EQUAL": "Égalité", None: "Non comparable"}
        sections.append({"title": "Analyse économique : réparer ou acheter", "columns": ["Critère", "Réparer", "Remplacer"], "rows": [
            both("Coût direct", lambda row: _range(row["direct_cost"], currency)), both("Temps d'arrêt", lambda row: _range(row["downtime_hours"], "h")),
            both("Coût avec l'arrêt", lambda row: _range(row["planned_cost"], currency)),
            both("Délai d'approvisionnement", lambda row: _range(row["lead_time_days"], "j")),
            both("Durée de service attendue", lambda row: _range(row["expected_months"], "mois")),
            both("Coût par mois de service", lambda row: _range(row["cost_per_month"], currency)),
            both("Faisabilité", lambda row: labels.FEASIBILITY[row["feasibility"]] + (f" : {row['feasibility_reference']}" if row["feasibility_reference"] else "")),
            both("Fournisseur", lambda row: labels.SUPPLIERS[row["supplier_status"]] + (f" : {row['supplier']}" if row["supplier"] else "")),
            both("Contraintes bloquantes", lambda row: limits(row["blockers"])), both("Points à vérifier", lambda row: limits(row["warnings"], "Aucun")),
            both("Valeurs manquantes", lambda row: ", ".join(labels.OPTION_FIELDS[name] for name in row["missing"]) or "Aucune")],
            "notes": [labels.VERDICTS[economics["verdict"]] + (f" Option préférable : {labels.OPTION_NAMES[economics['preferred']].lower()}." if economics["preferred"] else ""),
                      f"Budget déclaré : {_range(case['budget'], currency)}.",
                      *[f"{row['label'].capitalize()} : avantage {names[row['better']].lower() if row['better'] else 'non comparable'}"
                        f"{'' if row['certain'] or row['better'] in (None, 'EQUAL') else ', à confirmer car les intervalles se chevauchent'}. Poids {shown(row['weight'])}."
                        for row in economics["criteria"]], economics["method"]]})
    else:
        sections.append({"title": "Analyse économique : réparer ou acheter", "notes": ["Non demandée : aucune option n'a été renseignée."]})
    levels = direction["impact_range"]
    sections.append({"title": "Orientation de la décision", "columns": ["Règle", "Effet", "Constat"], "rows": [
        [row["label"], f"Impact {LEVEL_NAMES[row['level']['low']]}" + ("" if row["level"]["low"] == row["level"]["high"] else f" à {LEVEL_NAMES[row['level']['high']]}")
         if row["level"] else labels.RULE_STATES[row["status"]], row["text"]] for row in direction["criteria"]],
        "notes": [f"Orientation : {direction['label']}.", *direction["reasons"],
                  *([f"Niveau d'impact : {LEVEL_NAMES[levels['low']]}." if levels["low"] == levels["high"]
                     else f"Niveau d'impact : entre {LEVEL_NAMES[levels['low']]} et {LEVEL_NAMES[levels['high']]}."] if levels else []),
                  f"Règles version {direction['rules']['version']}, proposition académique non validée par un exploitant."]})
    return sections


def _doubts(prediction, visual, fusion, case, recommendations):
    """What limits this diagnosis, gathered in one place."""
    notes = [prediction["score_semantics"]]
    notes += [f"{row['name']} : {row['members_above_threshold']} versions du modèle sur {row['members']} dépassent le seuil."
              for row in prediction["modes"] if row["status"] == "UNCERTAIN"]
    notes += [f"{row['name']} : {row['limitation']}" for row in prediction["modes"]
              if row["status"] in ("DETECTED", "UNCERTAIN") and row.get("reliability") == "LOW"]
    unsupported = [row["name"].lower() for row in prediction["modes"] if row["status"] == "UNSUPPORTED"]
    notes += [f"Non pris en charge, faute de modèle : {', '.join(unsupported)}."] if unsupported else []
    notes += ["Aucune photo n'a été fournie. Elle est facultative."] if visual is None else []
    if visual and visual["status"] in ("POOR_QUALITY", "INCONCLUSIVE", "UNSUPPORTED_IMAGE"):
        notes.append("L'observation visuelle est écartée pour la décision. " + visual["message"])
    notes += ["Désaccord possible entre les mesures et la photo. Vérifiez le composant et la provenance."] if fusion["state"] == "POTENTIAL_CONTRADICTION" else []
    if recommendations and not any(item["evidence"] for item in recommendations):
        notes.append("Aucune recommandation ne dispose d'une citation vérifiée pour ce diagnostic. Demandez une référence approuvée.")
    notes += ["L'impact et les coûts reposent sur les seules valeurs saisies."] if case else []
    evidence = case and case["routing"].get("evidence_assessment")
    if evidence:
        status = {"INDETERMINATE": "orientation indéterminée", "LIMITED": "éléments limités", "CONSISTENT": "critères concordants"}
        notes.append(f"{status[evidence['status']].capitalize()}. {evidence['known_impact_criteria']}/"
                     f"{evidence['total_impact_criteria']} critères d'impact renseignés. La validation reste humaine.")
    return notes


def _planned(proposal):
    """The plan in force: the work order's when it exists, otherwise the submitted one."""
    if not proposal:
        return [{"title": "Intervention proposée", "notes": ["Aucune intervention n'a été proposée pour ce diagnostic."]},
                {"title": "Validation humaine", "notes": ["Aucune décision humaine n'est enregistrée."]}]
    plan, order = proposal["work_order_plan"] or proposal["plan"] or {}, proposal["work_order_id"]
    return [
        {"title": "Intervention proposée", "rows": [
            ["Référence", f"Proposition nº {proposal['id']}"], ["Intervention", ACTIONS.get(proposal["action"], proposal["action"])], ["Proposée par", proposal["submitted_by"]], ["Motif", proposal["reason"]],
            *_dates(plan), *([["Remarque", plan["note"]]] if plan["note"] else [])],
         "notes": [*(["Cette intervention ne suit pas l'orientation calculée. La personne qui l'a proposée l'a choisie."] if plan.get("outside_route") else []),
                   *([f"Conflit de ressources avec {len(proposal['conflicts'])} autre intervention."] if len(proposal["conflicts"]) == 1 else
                     [f"Conflit de ressources avec {len(proposal['conflicts'])} autres interventions."] if proposal["conflicts"] else [])]},
        {"title": "Validation humaine", "rows": [
            ["État", words(proposal["status"])],
            ["Décision", f"{words(proposal['decision'])} par {proposal['decided_by']} : {proposal['decision_reason']}" if proposal["decision"] else "En attente d'un approbateur"
             if proposal["status"] == "PENDING" else "Sans objet"],
            ["Ordre de travail", f"nº {order}, {words(proposal['work_order_status'])}" if order else "Aucun"], *_closing(proposal)]}]


def _dates(plan):
    return [["Priorité", labels.PRIORITIES[plan["priority"]]], ["Début prévu", plan["start"].replace("T", " à ") if plan["start"] else "À fixer"],
            ["Durée prévue", f"{figure(plan['hours'])} h" if plan["hours"] else "À fixer"], ["Ressources", ", ".join(plan["resources"]) or "Aucune indiquée"],
            ["Responsable", plan["assignee"] or "Non désigné"]]


def _closing(proposal):
    """How the intervention ended, in the words of the person who closed it."""
    end = proposal and proposal.get("closing")
    if not end:
        return []
    parts = f" Pièces utilisées : {', '.join(end['used'])}." if end["used"] else ""
    return [[CLOSING[proposal["work_order_status"]], f"{end['note']} ({end['by']}, le {end['at'][:16].replace('T', ' à ')} UTC).{parts}"]]


def manufacturing(diagnosis, proposal=None, history=()):
    prediction, visual, fusion = (diagnosis[key] for key in ("prediction", "visual", "fusion"))
    record = diagnosis["record"]
    modes = [[f"{m['name']} ({m['mode']})", words(m["status"]),
              "—" if m["score"] is None or m["status"] == "ABSTAINED" else f"{shown(m['score'], '.3f')} / {shown(m['threshold'], '.3f')}",
              m["limitation"]] for m in prediction["modes"]]
    factors = [f"{m['name']} : {f['factor']} à {f['value']} (médiane d'entraînement {f['median']}) change le score de "
               f"{shown(f['score_change'], '+.3f')}." for m in prediction["modes"] for f in m["factors"]]
    shares = [[m["name"], c["factor"], c["value"], c["median"], shown(round(c["contribution"], 3) + 0.0, "+.3f")]
              for m in prediction["modes"] if m["status"] in ("DETECTED", "UNCERTAIN") for c in m.get("contributions", [])]
    evidence = [[f"{NAMES[item['mode']]} · {ROLES[e['role']]}", e["statement"], f"« {e['quote']} »", f"{e['title']}, p. {e['page']}"]
                for item in diagnosis["recommendations"] for e in item["evidence"]]
    missing = [f"{NAMES[item['mode']]} : {item['message']}" for item in diagnosis["recommendations"] if not item["evidence"]]
    case = diagnosis.get("assessment")
    imported = [[NAMES[item["mode"]], f"« {row['snippet']} »" if row["snippet"] else RESERVED,
                 f"{row['title']} ({row['version']}), p. {row['page']}" + (", texte reconnu à vérifier" if row["recognised_text"] else "")]
                for item in diagnosis.get("documents") or [] for row in item["evidence"]]
    return {
        "title": "Rapport de diagnostic", "context": "Diagnostic industriel",
        "headline": words(prediction["status"]),
        "sections": [
            {"title": "Mesures de la machine", "rows": [
                [label, "Non fourni" if record.get(key) is None else
                 f"{shown(record[key])} {UNITS[key]}" if key in UNITS else record[key]] for key, label in LABELS.items()]},
            {"title": "Prédiction du modèle", "columns": ["Défaillance", "Résultat", "Score / seuil", "Fiabilité"],
             "rows": modes, "notes": prediction["reasons"] + [prediction["score_semantics"]]},
            {"title": "Mesures qui ont le plus pesé", "columns": ["Défaillance", "Mesure", "Valeur", "Médiane d'entraînement", "Contribution au score"],
             "rows": shares, "notes": ["Une contribution positive augmente le score, une négative le diminue. Leur somme donne l'écart avec le score "
                                       "de référence ; les valeurs affichées sont arrondies.", XAI_SCOPE]} if shares else
            {"title": "Mesures qui ont le plus pesé", "notes": factors + ["Effet sur le score du modèle, pas une cause de panne."]
             if factors else ["Aucune explication retenue hors du domaine du modèle." if prediction["status"] == "OUT_OF_DISTRIBUTION" else
                              "Aucune explication disponible avec des mesures manquantes." if prediction["status"] == "INSUFFICIENT_INFORMATION" else
                              "Aucune défaillance prédite, donc aucun facteur à afficher."]},
            {"title": "Image", "rows": [
                ["Résultat", words(visual["status"]) if visual else "Aucune image fournie"],
                *([["Observation", visual["message"]], ["SHA-256 de l'image", visual["image_sha256"]],
                   ["Composant déclaré", COMPONENTS[visual["component"]]],
                   ["Origine", ORIGINS[visual["picture_role"]]],
                   ["Limite", visual["limitation"]]] if visual else [])]},
            {"title": "Accord entre les mesures et l'image", "rows": [["Situation", words(fusion["state"])]],
             "notes": fusion["notes"] + [fusion["method"]]},
            {"title": "Incertitude", "notes": _doubts(prediction, visual, fusion, case, diagnosis["recommendations"])},
            *_case(case),
            {"title": "Recommandations documentées", "columns": ["Sujet", "Conseil", "Texte source", "Source"],
             "rows": evidence, "notes": missing + sorted({item["message"] for item in diagnosis["recommendations"]
                                                          if item["evidence"]})
             or ["Aucune défaillance prédite, donc aucune documentation recherchée."]},
            {"title": "Documents importés", "columns": ["Sujet", "Passage", "Source"], "rows": imported,
             "notes": ["Passages trouvés par mots-clés dans les documents approuvés. Une personne doit vérifier qu'ils s'appliquent."] if imported
             else ["Au moment du diagnostic, aucun document importé et approuvé ne mentionnait ces pannes."]},
            {"title": "Avis sur l'inspection", "rows": [
                ["Inspection humaine", "Recommandée" if fusion["human_inspection_recommended"] else "Surveillance habituelle"]]},
            *_planned(proposal),
            {"title": "Historique", "columns": ["Heure (UTC)", "Personne", "Événement", "Enregistrement"],
             "rows": [[row["created"][:19].replace("T", " "), row["actor"], words(row["action"]), record_name(row["object"])] for row in history]},
            {"title": "Provenance", "rows": [
                ["Données d'entraînement", prediction["source"] + ". Machines simulées, pas des mesures d'usine."],
                ["Modèle des mesures", f"{algorithm(prediction['model'])}, exécution {prediction['run_id']}"],
                ["SHA-256 du modèle des mesures", prediction["package_sha256"]],
                *([["Modèle d'images", visual["source"]], ["SHA-256 du modèle d'images", visual["package_sha256"]]] if visual else []),
                *([["SHA-256 des règles d'orientation", case["routing"]["rules"]["sha256"]]] if case else [])]},
        ]}


def scania(evaluation, proposal, history):
    risk, remaining = evaluation["risk"], evaluation["remaining_time"]
    measured = risk["policy_evaluation"]
    order = proposal["work_order_id"] if proposal else None
    explanation = evaluation["survival"].get("cox_explanation")
    return {
        "title": "Rapport de flotte", "context": "Surveillance de flotte, relecture historique",
        "headline": f"Véhicule {evaluation['vehicle']} au pas {shown(evaluation['observation_step'])}",
        "sections": [
            {"title": "Données utilisées", "rows": [
                ["Véhicule", str(evaluation["vehicle"])],
                ["Pas d'observation", f"{shown(evaluation['observation_step'])} {risk['unit']}"],
                ["Relevés utilisés", f"{evaluation['readouts_used']} sur {evaluation['readouts_available']} disponibles"],
                ["Valeurs manquantes", f"{evaluation['missing_sensor_values']} capteurs sur 105"],
                ["Spécifications", ", ".join(f"{k} {v}" for k, v in evaluation["specifications"].items())]]},
            {"title": "Risque de maintenance", "rows": [
                ["Score de risque", f"{shown(risk['score'], '.4f')} (un score de classement, pas une probabilité)"],
                ["Horizon", f"{risk['horizon']} {risk['unit']}"],
                ["Seuil de revue", shown(risk["threshold"], ".4f")], ["Niveau", words(risk["level"])],
                ["Règle", POLICY],
                ["Mesuré sur des véhicules réservés", f"{measured['true_positives']} véhicules signalés sur "
                 f"{measured['flagged_known']} ont eu une réparation, et {measured['true_positives']} réparations sur "
                 f"{measured['recorded_repairs']} ont été signalées"]]},
            {"title": "Modèles de survie", "columns": ["Horizon (pas)", "Cox PH", "Weibull AFT", "Écart"],
             "rows": [[str(row["horizon"]), shown(row["cox_ph"], ".2%"), shown(row["weibull_aft"], ".2%"),
                       shown(row.get("spread", abs(row["cox_ph"] - row["weibull_aft"])), ".2%")]
                      for row in evaluation["survival"]["horizons"]],
             "notes": ["Estimations non calibrées d'une première réparation enregistrée avant chaque horizon. L'écart est descriptif."]},
            *([{"title": "Contributions Cox PH", "columns": ["Entrée", "Contribution"],
                "rows": [[item["feature"] + (" (valeur manquante)" if item["missing"] else ""), shown(item["contribution"], "+.4f")]
                         for item in explanation["drivers"]] + [["Autres entrées", shown(explanation["other_contributions"], "+.4f")]],
                "notes": [explanation["interpretation"]]}] if explanation else []),
            {"title": "Temps restant avant une réparation enregistrée", "rows": [
                [label, f"{remaining[key]:.0f} {remaining['unit']}"
                 + (" (au-delà de tout suivi observé)" if key in remaining["beyond_observed_follow_up"] else "")]
                for label, key in (("Quantile 10 %", "q10"), ("Médiane", "median"), ("Quantile 90 %", "q90"))],
             "notes": [remaining["target"] + ". Quantiles non calibrés du modèle, pas un intervalle de confiance ; couverture individuelle non validée."]},
            {"title": "Incertitude", "notes": evaluation["warnings"] or ["Aucun avertissement sur les données de ce pas."]},
            {"title": "Proposition et décision humaine", "rows": [
                ["Proposition", f"nº {proposal['id']}, inspecter le composant X" if proposal else "Aucune à ce pas"],
                ["Décision", f"{words(proposal['decision'])} par {proposal['decided_by']} : {proposal['decision_reason']}"
                 if proposal and proposal["decision"] else words(proposal["status"]) if proposal else "Sans objet"],
                ["Ordre de travail", f"nº {order}, {words(proposal['work_order_status'])}" if order else "Aucun"],
                *(_dates(proposal["work_order_plan"]) if order and proposal["work_order_plan"] else []), *_closing(proposal)]},
            {"title": "Historique d'audit", "columns": ["Heure (UTC)", "Personne", "Événement", "Enregistrement"],
             "rows": [[row["created"][:19].replace("T", " "), row["actor"], words(row["action"]), record_name(row["object"])]
                      for row in history]},
            {"title": "Provenance", "rows": [
                ["Source", evaluation["source"]],
                *[[PROVENANCE[name], value] for name, value in evaluation["provenance"].items() if name in PROVENANCE],
                *[[f"SHA-256 de {name}", value] for name, value in evaluation["provenance"]["source_sha256"].items()]]},
        ]}


def html(report):
    parts = []
    for section in report["sections"]:
        rows = section.get("rows", [])
        head = "".join(f"<th scope=col>{escape(c)}</th>" for c in section.get("columns", []))
        body = "".join("<tr>" + "".join(
            f"<{'th scope=row' if i == 0 else 'td'}>{escape(str(cell))}</{'th' if i == 0 else 'td'}>"
            for i, cell in enumerate(row)) + "</tr>" for row in rows)
        table = f"<table>{f'<thead><tr>{head}</tr></thead>' if head else ''}<tbody>{body}</tbody></table>" if rows else ""
        notes = "".join(f"<li>{escape(note)}</li>" for note in section.get("notes", []))
        parts.append(f"<section><h2>{escape(section['title'])}</h2>{table}{f'<ul>{notes}</ul>' if notes else ''}</section>")
    return ("<!doctype html><html lang=fr><head><meta charset=utf-8><meta name=viewport content='width=device-width'>"
            f"<title>{escape(report['title'])} {report['id']}</title><link rel=stylesheet href=/report.css><link rel=icon href=/logo.svg type=image/svg+xml><script src=/report.js defer></script></head><body><header>"
            "<div class=brand><img src=/logo.svg alt='' width=40 height=40><p><strong>Maintenance Lab</strong>Intelligence industrielle et maintenance prédictive</p></div>"
            f"<p class=context>{escape(report['context'])}</p><h1>{escape(report['headline'])}</h1>"
            f"<p>{escape(report['title'])} nº {report['id']} · {escape(report['created'][:19].replace('T', ' '))} UTC</p>"
            f"<p class=export><button type=button id=print>Imprimer ou enregistrer en PDF</button> "
            f"<a href='/api/reports?id={report['id']}' download='rapport-{report['id']}.json'>Télécharger les données (JSON)</a></p></header>"
            + "".join(parts) + "<footer>Prototype de recherche. Une personne qualifiée doit confirmer chaque action.</footer></body></html>")
