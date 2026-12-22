"""Decision-level evidence aggregation. Tabular and visual results are never averaged.

AI4I and the Kaggle photos share no machine, so no joint accuracy exists. This layer only
states how one optional picture relates to a tabular result.
"""
NAMES = {"TWF": "Usure de l'outil", "HDF": "Défaut de dissipation thermique", "PWF": "Défaut de puissance",
         "OSF": "Surcharge mécanique", "RNF": "Défaillance aléatoire"}
# Which visible classes may support which failure mode, and only for which component.
RELEVANCE = {
    "TWF": {"components": {"cutting_tool"}, "classes": {"Wear", "Crack", "Surface defects"},
            "reason": "une usure ou un dommage visible sur l'outil de coupe peut appuyer ce résultat."},
    "OSF": {"components": {"cutting_tool", "mechanical_part"}, "classes": {"Crack"},
            "reason": "une fissure visible est compatible avec une surcharge. Elle n'en prouve pas la cause."},
}
UNSUPPORTED = {
    "HDF": "une photo ordinaire ne montre pas la chaleur. Utilisez une caméra thermique.",
    "PWF": "une photo ne confirme pas un problème de puissance. Mesurez la charge et l'alimentation.",
    "RNF": "une défaillance aléatoire n'a pas de signature visuelle.",
}
COMPONENTS = {"cutting_tool": "Outil de coupe", "mechanical_part": "Autre pièce mécanique", "unknown": "Inconnu"}
CLASS_NAMES = {"Crack": "fissure", "Misalignment": "désalignement", "Normal condition": "état normal",
               "Surface defects": "défaut de surface", "Wear": "usure"}


def aggregate(tabular, visual=None, component="unknown"):
    if not isinstance(component, str) or component not in COMPONENTS:
        raise ValueError("Choisissez un composant de la liste.")
    result = {"tabular_status": tabular["status"], "visual_status": visual["status"] if visual else None,
              "combined_score": None, "notes": [], "human_inspection_recommended": True,
              "method": "Comparaison par règles. Les scores ne sont pas combinés et aucune précision commune n'est annoncée."}
    usable = tabular["status"] not in ("INSUFFICIENT_INFORMATION", "OUT_OF_DISTRIBUTION")
    found = tabular.get("detected", []) + tabular.get("uncertain", [])
    if visual is None:
        result["state"] = "TABULAR_ONLY" if usable else "INSUFFICIENT_EVIDENCE"
        result["notes"] = ["Aucune image fournie. Le rapport repose sur les seules mesures."] if usable else [
            "Les mesures ne permettent pas de prédiction et aucune image n'est fournie."]
        result["human_inspection_recommended"] = tabular["status"] != "NO_FAILURE_DETECTED"
        return result
    if visual["status"] in ("POOR_QUALITY", "INCONCLUSIVE", "UNSUPPORTED_IMAGE"):
        result["state"] = ("INSUFFICIENT_EVIDENCE" if not usable else "UNSUPPORTED_MODALITY"
                           if visual["status"] == "UNSUPPORTED_IMAGE" else "TABULAR_WITH_INCONCLUSIVE_VISUAL")
        result["notes"] = ["L'image n'apporte rien d'exploitable. Le résultat des mesures est inchangé."]
        return result
    anomaly = visual["status"] == "VISIBLE_ANOMALY"
    if not usable:
        result["state"] = "INSUFFICIENT_EVIDENCE"
        result["notes"] = ["Le résultat de l'image est isolé, car les mesures ne permettent pas de prédiction."]
        return result
    if not found:
        result["state"] = "POTENTIAL_CONTRADICTION" if anomaly else "TABULAR_WITH_VISUAL"
        result["notes"] = ["Les mesures n'indiquent aucune panne, mais l'image suggère une anomalie visible. Inspectez la pièce."
                           if anomaly else "Ni les mesures ni l'image ne suggèrent de problème."]
        result["human_inspection_recommended"] = anomaly
        return result
    states = set()
    for mode in found:
        if mode in UNSUPPORTED:
            states.add("UNSUPPORTED_MODALITY")
            result["notes"].append(f"{NAMES[mode]} : {UNSUPPORTED[mode]}")
            continue
        rule = RELEVANCE[mode]
        if component not in rule["components"]:
            states.add("UNSUPPORTED_MODALITY")
            result["notes"].append(f"{NAMES[mode]} : l'image ne montre pas un composant capable d'appuyer ce résultat.")
        elif anomaly and visual["label"] in rule["classes"]:
            states.add("TABULAR_WITH_VISUAL")
            result["notes"].append(f"{NAMES[mode]} : {rule['reason']}")
        elif anomaly:
            states.add("TABULAR_WITH_INCONCLUSIVE_VISUAL")
            result["notes"].append(
                f"{NAMES[mode]} : la classe visible « {CLASS_NAMES[visual['label']]} » ne renseigne pas sur ce mode." if visual["label"]
                else f"{NAMES[mode]} : une anomalie est visible, mais son type reste indéterminé. Elle n'appuie ni n'exclut ce mode.")
        else:
            states.add("POTENTIAL_CONTRADICTION")
            result["notes"].append(f"{NAMES[mode]} : les mesures suggèrent une panne, mais l'image ne montre aucune anomalie visible.")
    for state in ("POTENTIAL_CONTRADICTION", "TABULAR_WITH_VISUAL", "TABULAR_WITH_INCONCLUSIVE_VISUAL",
                  "UNSUPPORTED_MODALITY"):
        if state in states:
            result["state"] = state
            break
    return result
