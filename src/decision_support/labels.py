"""French wording of the decision results, shared by the report, the agent and the page."""
OPTION_NAMES = {"repair": "Réparer", "replacement": "Remplacer"}
VERDICTS = {
    "DOMINANT_OPTION": "Une option est meilleure sur tous les critères.",
    "BETTER_SCORE": "Une option a un meilleur score, même en tenant compte des intervalles.",
    "TOO_CLOSE": "Les intervalles se chevauchent : aucune option ne se détache. Une personne doit trancher.",
    "ONLY_POSSIBLE_OPTION": "Une seule option respecte les contraintes saisies.",
    "NO_POSSIBLE_OPTION": "Aucune option ne respecte les contraintes saisies.",
    "INSUFFICIENT_DATA": "Il manque des valeurs pour comparer les deux options.",
}
IMPACT_FIELDS = {
    "production_units_per_hour": "production par heure", "downtime_cost_per_hour": "coût d'une heure d'arrêt",
    "downtime_hours": "durée d'arrêt de chaque panne signalée", "direct_cost": "coût direct de chaque panne signalée",
    "indirect_cost": "coûts indirects", "criticality": "criticité", "budget": "budget",
}
OPTION_FIELDS = {
    "direct_cost": "coût direct", "duration_hours": "durée d'intervention", "lead_time_days": "délai d'approvisionnement",
    "expected_months": "durée de service attendue", "downtime_cost_per_hour": "coût d'une heure d'arrêt",
    "waiting_stops_production": "arrêt ou non pendant l'attente", "operating_hours_per_day": "heures de production par jour",
}
LIMITS = {
    "NOT_FEASIBLE": "Techniquement impossible", "FEASIBILITY_UNCONFIRMED": "Faisabilité à confirmer",
    "SUPPLIER_UNAVAILABLE": "Aucun fournisseur disponible", "SUPPLIER_HYPOTHETICAL": "Fournisseur hypothétique",
    "SUPPLIER_NOT_PROVIDED": "Fournisseur non renseigné", "OVER_BUDGET": "Dépasse le budget", "BUDGET_AT_RISK": "Peut dépasser le budget",
    "BUDGET_UNKNOWN": "Budget non renseigné", "DOWNTIME_LIMIT_EXCEEDED": "Dépasse l'arrêt maximal", "DOWNTIME_LIMIT_AT_RISK": "Peut dépasser l'arrêt maximal",
}
SUPPLIERS = {"CONFIRMED": "Confirmé", "HYPOTHETICAL": "Hypothétique", "UNAVAILABLE": "Indisponible", "NOT_PROVIDED": "Non renseigné"}
FEASIBILITY = {"CONFIRMED": "Confirmée", "UNCONFIRMED": "À confirmer", "IMPOSSIBLE": "Impossible"}
OWNER_INPUT = "OWNER_OPERATING_INPUT"
CONTEXTS = {OWNER_INPUT: "Valeurs réelles déclarées par l'utilisateur", "USER_SCENARIO": "Hypothèses de l'utilisateur"}
CRITICALITY = {"LOW": "Faible", "MEDIUM": "Moyenne", "HIGH": "Élevée", "CRITICAL": "Critique"}
PRIORITIES = {"LOW": "Basse", "MEDIUM": "Normale", "HIGH": "Haute", "URGENT": "Urgente"}
RULE_STATES = {"TRIGGERED": "Déclenche la revue humaine", "NOT_TRIGGERED": "Sans effet", "KNOWN": "Pris en compte", "UNKNOWN": "Inconnu"}
FAILURE_STATES = {"DETECTED": "Prédite", "UNCERTAIN": "Incertaine", "HYPOTHETICAL": "Hypothèse, non prédite"}
EVERYTHING = {"options": OPTION_NAMES, "verdicts": VERDICTS, "impact_fields": IMPACT_FIELDS, "option_fields": OPTION_FIELDS, "limits": LIMITS,
              "suppliers": SUPPLIERS, "feasibility": FEASIBILITY, "contexts": CONTEXTS, "criticality": CRITICALITY, "priorities": PRIORITIES,
              "rule_states": RULE_STATES, "failure_states": FAILURE_STATES}
