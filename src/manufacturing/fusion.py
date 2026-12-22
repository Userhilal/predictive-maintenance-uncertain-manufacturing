"""Decision-level evidence aggregation. Tabular and visual results are never averaged.

AI4I and the Kaggle photos share no machine, so no joint accuracy exists. This layer only
states how one optional picture relates to a tabular result.
"""
# Which visible classes may support which failure mode, and only for which component.
RELEVANCE = {
    "TWF": {"components": {"cutting_tool"}, "classes": {"Wear", "Crack", "Surface defects"},
            "reason": "Visible wear or damage on the cutting tool itself can support a tool wear finding."},
    "OSF": {"components": {"cutting_tool", "mechanical_part"}, "classes": {"Crack"},
            "reason": "A visible crack can be consistent with overstrain. It does not prove the cause."},
}
UNSUPPORTED = {
    "HDF": "An ordinary color photo cannot show heat. Use thermal imaging.",
    "PWF": "A photo cannot confirm a mechanical power problem. Measure load and supply.",
    "RNF": "A random failure has no visual signature.",
}
COMPONENTS = {"cutting_tool", "mechanical_part", "unknown"}


def aggregate(tabular, visual=None, component="unknown"):
    if not isinstance(component, str) or component not in COMPONENTS:
        raise ValueError("Choose a listed component.")
    result = {"tabular_status": tabular["status"], "visual_status": visual["status"] if visual else None,
              "combined_score": None, "notes": [], "human_inspection_recommended": True,
              "method": "Rule-based evidence comparison. Scores are not combined and accuracy is not claimed."}
    usable = tabular["status"] not in ("INSUFFICIENT_INFORMATION", "OUT_OF_DISTRIBUTION")
    found = tabular.get("detected", []) + tabular.get("uncertain", [])
    if visual is None:
        result["state"] = "TABULAR_ONLY" if usable else "INSUFFICIENT_EVIDENCE"
        result["notes"] = ["No image was supplied. The report relies on the readings alone."] if usable else [
            "The readings do not support a prediction and no image was supplied."]
        result["human_inspection_recommended"] = tabular["status"] != "NO_FAILURE_DETECTED"
        return result
    if visual["status"] in ("POOR_QUALITY", "INCONCLUSIVE", "UNSUPPORTED_IMAGE"):
        result["state"] = ("INSUFFICIENT_EVIDENCE" if not usable else "UNSUPPORTED_MODALITY"
                           if visual["status"] == "UNSUPPORTED_IMAGE" else "TABULAR_WITH_INCONCLUSIVE_VISUAL")
        result["notes"] = ["The image adds no usable evidence. The tabular result is unchanged."]
        return result
    anomaly = visual["status"] == "VISIBLE_ANOMALY"
    if not usable:
        result["state"] = "INSUFFICIENT_EVIDENCE"
        result["notes"] = ["The image result stands alone, because the readings do not support a prediction."]
        return result
    if not found:
        result["state"] = "POTENTIAL_CONTRADICTION" if anomaly else "TABULAR_WITH_VISUAL"
        result["notes"] = ["The readings show no failure, but the image suggests a visible anomaly. Inspect the part."
                           if anomaly else "Neither the readings nor the image suggests a problem."]
        result["human_inspection_recommended"] = anomaly
        return result
    states = set()
    for mode in found:
        if mode in UNSUPPORTED:
            states.add("UNSUPPORTED_MODALITY")
            result["notes"].append(f"{mode}: {UNSUPPORTED[mode]}")
            continue
        rule = RELEVANCE[mode]
        if component not in rule["components"]:
            states.add("UNSUPPORTED_MODALITY")
            result["notes"].append(f"{mode}: the image does not show a component that can support this finding.")
        elif anomaly and visual["label"] in rule["classes"]:
            states.add("TABULAR_WITH_VISUAL")
            result["notes"].append(f"{mode}: {rule['reason']}")
        elif anomaly:
            states.add("TABULAR_WITH_INCONCLUSIVE_VISUAL")
            result["notes"].append(
                f"{mode}: the visible class “{visual['label']}” says nothing about this mode." if visual["label"]
                else f"{mode}: an anomaly is visible but its type is undetermined, so it neither supports nor rules out this mode.")
        else:
            states.add("POTENTIAL_CONTRADICTION")
            result["notes"].append(f"{mode}: the readings suggest a failure, but the image shows no visible anomaly.")
    for state in ("POTENTIAL_CONTRADICTION", "TABULAR_WITH_VISUAL", "TABULAR_WITH_INCONCLUSIVE_VISUAL",
                  "UNSUPPORTED_MODALITY"):
        if state in states:
            result["state"] = state
            break
    return result
