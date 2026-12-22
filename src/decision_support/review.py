"""Route academic evidence to human review without authorizing maintenance."""


def review_ai4i(prediction):
    signal = prediction["selective_decision"]
    if prediction["support_warnings"]:
        reasons = ["Les relevés sortent de la plage d'entraînement. Vérifiez-les."]
    elif signal == "ALERT":
        reasons = ["Le modèle signale une alerte. Demandez une confirmation technique."]
    elif signal == "REVIEW":
        reasons = ["La probabilité tombe dans la zone de revue du modèle."]
    elif signal == "NORMAL":
        reasons = ["Le modèle ne signale aucune alerte pour ces relevés."]
    else:
        raise ValueError("Unexpected AI4I review signal")
    return {
        "status": "REVIEW_REQUIRED" if signal != "NORMAL" or prediction["support_warnings"]
        else "NO_BENCHMARK_ALERT",
        "reasons": reasons,
        "human_review_required_for_action": True,
        "operational_action_authorized": False,
    }
