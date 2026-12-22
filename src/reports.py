"""Separate manufacturing and fleet report templates, built only from stored results."""
from html import escape

from src.manufacturing.fusion import COMPONENTS, NAMES
from src.manufacturing.predict import LABELS, UNITS, shown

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
    "TABULAR_WITH_INCONCLUSIVE_VISUAL": "Mesures et image non concluante",
    "POTENTIAL_CONTRADICTION": "Contradiction possible", "INSUFFICIENT_EVIDENCE": "Preuves insuffisantes",
    "UNSUPPORTED_MODALITY": "L'image ne peut pas appuyer ce résultat",
    "REVIEW": "Revue suggérée", "ROUTINE": "Sous le seuil de revue",
    "PENDING": "En attente", "APPROVED": "Approuvée", "REJECTED": "Refusée", "SUPERSEDED": "Remplacée",
    "OPEN": "ouvert", "IN_PROGRESS": "en cours", "DONE": "terminé", "CANCELLED": "annulé",
    "PROPOSAL_CREATED": "Proposition créée", "PROPOSAL_APPROVED": "Proposition approuvée",
    "PROPOSAL_REJECTED": "Proposition refusée", "PROPOSAL_SUPERSEDED": "Proposition remplacée",
    "WORK_ORDER_CREATED": "Ordre de travail créé", "WORK_ORDER_UPDATED": "Ordre de travail modifié",
    "REPORT_CREATED": "Rapport créé", "VEHICLE_EVALUATED": "Véhicule analysé",
}
POLICY = ("Revue quand le score atteint les 5 % les plus élevés, mesurés sur un relevé par véhicule. "
          "Proposition académique, non approuvée pour l'exploitation.")
ORIGINS = {"NEW_PICTURE": "Absente de la bibliothèque de référence", "CATALOG_TEST_PICTURE": "Bibliothèque de référence, réservée au test",
           "CATALOG_TRAINING_PICTURE": "Bibliothèque de référence, peut-être vue à l'entraînement. Ce résultat n'est pas un test équitable."}
PROVENANCE = {"c1_package_sha256": "SHA-256 du score de risque (C1)", "c1_run_id": "Exécution du score de risque (C1)",
              "survival_run_id": "Exécution des modèles de survie",
              "survival_parameters_sha256": "SHA-256 des paramètres de survie"}


def words(code):
    return WORDS.get(code, str(code).replace("_", " ").capitalize())


def manufacturing(diagnosis):
    prediction, visual, fusion = (diagnosis[key] for key in ("prediction", "visual", "fusion"))
    record = diagnosis["record"]
    modes = [[f"{m['name']} ({m['mode']})", words(m["status"]),
              "—" if m["score"] is None else f"{shown(m['score'], '.3f')} / {shown(m['threshold'], '.3f')}",
              m["limitation"]] for m in prediction["modes"]]
    factors = [f"{m['name']} : {f['factor']} à {f['value']} (médiane d'entraînement {f['median']}) change le score de "
               f"{shown(f['score_change'], '+.3f')}." for m in prediction["modes"] for f in m["factors"]]
    evidence = [[f"{NAMES[item['mode']]} · {ROLES[e['role']]}", e["statement"], f"« {e['quote']} »", f"{e['title']}, p. {e['page']}"]
                for item in diagnosis["recommendations"] for e in item["evidence"]]
    missing = [f"{NAMES[item['mode']]} : {item['message']}" for item in diagnosis["recommendations"] if not item["evidence"]]
    return {
        "title": "Rapport de diagnostic", "context": "Diagnostic industriel",
        "headline": words(prediction["status"]),
        "sections": [
            {"title": "Mesures de la machine", "rows": [
                [label, "Non fourni" if record.get(key) is None else
                 f"{shown(record[key])} {UNITS[key]}" if key in UNITS else record[key]] for key, label in LABELS.items()]},
            {"title": "Prédiction du modèle", "columns": ["Défaillance", "Résultat", "Score / seuil", "Fiabilité"],
             "rows": modes, "notes": prediction["reasons"] + [prediction["score_semantics"]]},
            {"title": "Mesures qui ont le plus pesé", "notes": factors + ["Effet sur le score du modèle, pas une cause de panne."]
             if factors else ["Aucune défaillance prédite, donc aucun facteur à afficher."]},
            {"title": "Image", "rows": [
                ["Résultat", words(visual["status"]) if visual else "Aucune image fournie"],
                *([["Observation", visual["message"]], ["SHA-256 de l'image", visual["image_sha256"]],
                   ["Composant déclaré", COMPONENTS[visual["component"]]],
                   ["Origine", ORIGINS[visual["picture_role"]]],
                   ["Limite", visual["limitation"]]] if visual else [])]},
            {"title": "Mesures et image", "rows": [["Situation", words(fusion["state"])]],
             "notes": fusion["notes"] + [fusion["method"]]},
            {"title": "Recommandations documentées", "columns": ["Sujet", "Conseil", "Texte source", "Source"],
             "rows": evidence, "notes": missing + sorted({item["message"] for item in diagnosis["recommendations"]
                                                          if item["evidence"]})
             or ["Aucune défaillance prédite, donc aucune documentation recherchée."]},
            {"title": "Décision", "rows": [
                ["Inspection humaine", "Recommandée" if fusion["human_inspection_recommended"] else "Surveillance habituelle"],
                ["Décision humaine", "Non enregistrée dans ce rapport"]]},
            {"title": "Provenance", "rows": [
                ["Données d'entraînement", prediction["source"] + ". Machines simulées, pas des mesures d'usine."],
                ["Modèle des mesures", f"{prediction['model']}, exécution {prediction['run_id']}"],
                ["SHA-256 du modèle des mesures", prediction["package_sha256"]],
                *([["Modèle d'images", visual["source"]], ["SHA-256 du modèle d'images", visual["package_sha256"]]] if visual else [])]},
        ]}


def scania(evaluation, proposal, history):
    risk, remaining = evaluation["risk"], evaluation["remaining_time"]
    measured = risk["policy_evaluation"]
    order = proposal["work_order_id"] if proposal else None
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
            {"title": "Modèles de survie", "columns": ["Horizon (pas)", "Cox PH", "Weibull AFT"],
             "rows": [[str(row["horizon"]), shown(row["cox_ph"], ".2%"), shown(row["weibull_aft"], ".2%")]
                      for row in evaluation["survival"]["horizons"]],
             "notes": ["Estimations non calibrées d'une première réparation enregistrée avant chaque horizon."]},
            {"title": "Temps restant avant une réparation enregistrée", "rows": [
                [label, f"{remaining[key]:.0f} {remaining['unit']}"
                 + (" (au-delà de tout suivi observé)" if key in remaining["beyond_observed_follow_up"] else "")]
                for label, key in (("Quantile 10 %", "q10"), ("Médiane", "median"), ("Quantile 90 %", "q90"))],
             "notes": [remaining["target"] + ". Quantiles non calibrés du modèle."]},
            {"title": "Incertitude", "notes": evaluation["warnings"] or ["Aucun avertissement sur les données de ce pas."]},
            {"title": "Proposition et décision humaine", "rows": [
                ["Proposition", f"nº {proposal['id']}, inspecter le composant X" if proposal else "Aucune à ce pas"],
                ["Décision", f"{words(proposal['decision'])} par {proposal['decided_by']} : {proposal['decision_reason']}"
                 if proposal and proposal["decision"] else words(proposal["status"]) if proposal else "Sans objet"],
                ["Ordre de travail", f"nº {order}, {words(proposal['work_order_status'])}" if order else "Aucun"]]},
            {"title": "Historique d'audit", "columns": ["Heure (UTC)", "Personne", "Événement", "Enregistrement"],
             "rows": [[row["created"][:19].replace("T", " "), row["actor"], words(row["action"]), row["object"]]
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
