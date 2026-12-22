"""Separate Manufacturing and SCANIA report templates, built only from stored results."""
from html import escape

ROLES = {"possible_cause": "Possible cause, not a diagnosis", "inspection": "Recommended verification",
         "action": "Maintenance action to consider"}
WORDS = {
    "FAILURE_DETECTED": "Failure predicted", "NO_FAILURE_DETECTED": "No failure predicted",
    "UNCERTAIN": "Uncertain", "INSUFFICIENT_INFORMATION": "Not enough information",
    "OUT_OF_DISTRIBUTION": "Outside the model's range", "DETECTED": "Predicted", "NOT_DETECTED": "Not predicted",
    "ABSTAINED": "No answer given", "UNSUPPORTED": "Not supported",
    "VISIBLE_ANOMALY": "Visible anomaly", "NO_VISIBLE_ANOMALY": "No visible anomaly",
    "INCONCLUSIVE": "Inconclusive picture", "POOR_QUALITY": "Poor picture quality",
    "UNSUPPORTED_IMAGE": "Unsupported picture", "TABULAR_ONLY": "Readings only",
    "TABULAR_WITH_VISUAL": "Readings with relevant picture",
    "TABULAR_WITH_INCONCLUSIVE_VISUAL": "Readings with an inconclusive picture",
    "POTENTIAL_CONTRADICTION": "Possible contradiction", "INSUFFICIENT_EVIDENCE": "Not enough evidence",
    "UNSUPPORTED_MODALITY": "The picture cannot support this finding",
}


def words(code):
    return WORDS.get(code, str(code).replace("_", " ").capitalize())


def manufacturing(diagnosis):
    prediction, visual, fusion = (diagnosis[key] for key in ("prediction", "visual", "fusion"))
    units = (("Product type", "product_type", ""), ("Air temperature", "air_temperature_K", " K"),
             ("Process temperature", "process_temperature_K", " K"), ("Rotational speed", "rotational_speed_rpm", " rpm"),
             ("Torque", "torque_Nm", " Nm"), ("Tool wear", "tool_wear_min", " min"))
    record = diagnosis["record"]
    modes = [[f"{m['mode']} · {m['name']}", words(m["status"]),
              "—" if m["score"] is None else f"{m['score']:.3f} / {m['threshold']:.3f}", m["limitation"]]
             for m in prediction["modes"]]
    factors = [f"{m['mode']}: {f['factor']} {f['value']} (training median {f['median']}) changes the score by "
               f"{f['score_change']:+.3f}" for m in prediction["modes"] for f in m["factors"]]
    evidence = [[f"{item['mode']} · {ROLES[e['role']]}", e["statement"], f"“{e['quote']}”", f"{e['title']}, p. {e['page']}"]
                for item in diagnosis["recommendations"] for e in item["evidence"]]
    missing = [f"{item['mode']}: {item['message']}" for item in diagnosis["recommendations"] if not item["evidence"]]
    return {
        "title": "Manufacturing diagnostic report", "context": "Manufacturing equipment",
        "headline": words(prediction["status"]),
        "sections": [
            {"title": "Operating parameters", "rows": [[label, "Not supplied" if record.get(key) is None
                                                        else f"{record[key]}{unit}"] for label, key, unit in units]},
            {"title": "Model prediction", "columns": ["Failure mode", "Result", "Score / threshold", "Reliability"],
             "rows": modes, "notes": prediction["reasons"] + [prediction["score_semantics"]]},
            {"title": "What drove the prediction", "notes": factors or ["No mode was predicted, so no factors are listed."]},
            {"title": "Picture evidence", "rows": [
                ["Result", words(visual["status"]) if visual else "No picture supplied"],
                *([["Observation", visual["message"]], ["Picture SHA-256", visual["image_sha256"]],
                   ["Component declared", visual["component"].replace("_", " ")],
                   ["Picture origin", {"NEW_PICTURE": "Not in the Kaggle catalog",
                                       "CATALOG_TEST_PICTURE": "Kaggle catalog, held out of training",
                                       "CATALOG_TRAINING_PICTURE": "Kaggle catalog, possibly used in training. "
                                       "This result is not a fair test."}[visual["picture_role"]]],
                   ["Limit", visual["limitation"]]] if visual else [])]},
            {"title": "How the evidence fits together", "rows": [["State", words(fusion["state"])]],
             "notes": fusion["notes"] + [fusion["method"]]},
            {"title": "Documented guidance", "columns": ["Topic", "Guidance", "Source text", "Source"],
             "rows": evidence, "notes": missing + sorted({item["message"] for item in diagnosis["recommendations"]
                                                          if item["evidence"]})
             or ["No failure mode was predicted, so no guidance was looked up."]},
            {"title": "Decision", "rows": [
                ["Human inspection", "Recommended" if fusion["human_inspection_recommended"] else "Routine monitoring"],
                ["Human decision", "Not recorded by this report"]]},
            {"title": "Provenance", "rows": [
                ["Training data", prediction["source"] + ". These are simulated machines, not factory measurements."],
                ["Tabular model", f"{prediction['model']}, run {prediction['run_id']}"],
                ["Tabular package SHA-256", prediction["package_sha256"]],
                *([["Visual package SHA-256", visual["package_sha256"]]] if visual else [])]},
        ]}


def scania(evaluation, proposal, history):
    risk, remaining = evaluation["risk"], evaluation["remaining_time"]
    measured = risk["policy_evaluation"]
    order = proposal["work_order_id"] if proposal else None
    return {
        "title": "SCANIA fleet report", "context": "SCANIA fleet, historical replay",
        "headline": f"Vehicle {evaluation['vehicle']} at step {evaluation['observation_step']:g}",
        "sections": [
            {"title": "Operational evidence", "rows": [
                ["Vehicle", str(evaluation["vehicle"])],
                ["Observation step", f"{evaluation['observation_step']:g} {risk['unit']}"],
                ["Readouts used", f"{evaluation['readouts_used']} of {evaluation['readouts_available']} available"],
                ["Missing sensor values", f"{evaluation['missing_sensor_values']} of 105"],
                ["Specifications", ", ".join(f"{k} {v}" for k, v in evaluation["specifications"].items())]]},
            {"title": "Maintenance risk", "rows": [
                ["Risk score", f"{risk['score']:.4f} (a ranking score, not a probability)"],
                ["Horizon", f"{risk['horizon']} {risk['unit']}"],
                ["Review threshold", f"{risk['threshold']:.4f}"], ["Level", risk["level"].capitalize()],
                ["Policy", f"{risk['policy']}. Academic proposal, not operationally approved."],
                ["Measured on held-out vehicles", f"{measured['true_positives']} of {measured['flagged_known']} flagged "
                 f"vehicles had a recorded repair, and {measured['true_positives']} of {measured['recorded_repairs']} "
                 "repairs were flagged"]]},
            {"title": "Survival models", "columns": ["Horizon (steps)", "Cox PH", "Weibull AFT"],
             "rows": [[str(row["horizon"]), f"{row['cox_ph']:.2%}", f"{row['weibull_aft']:.2%}"]
                      for row in evaluation["survival"]["horizons"]],
             "notes": ["Uncalibrated estimates of a first recorded repair by each horizon."]},
            {"title": "Remaining time to a recorded repair", "rows": [
                [label, f"{remaining[key]:.0f} {remaining['unit']}"
                 + (" (beyond any observed follow-up)" if key in remaining["beyond_observed_follow_up"] else "")]
                for label, key in (("10% quantile", "q10"), ("Median", "median"), ("90% quantile", "q90"))],
             "notes": [remaining["target"] + ". Uncalibrated model quantiles."]},
            {"title": "Uncertainty", "notes": evaluation["warnings"] or ["No data warning at this step."]},
            {"title": "Proposal and human decision", "rows": [
                ["Proposal", f"#{proposal['id']} Inspect Component X" if proposal else "None at this step"],
                ["Decision", f"{proposal['decision'].capitalize()} by {proposal['decided_by']}: {proposal['decision_reason']}"
                 if proposal and proposal["decision"] else "Pending" if proposal and proposal["status"] == "PENDING"
                 else proposal["status"].capitalize() if proposal else "Not applicable"],
                ["Work order", f"#{order}, {proposal['work_order_status'].replace('_', ' ').lower()}" if order else "None"]]},
            {"title": "Audit history", "columns": ["Time (UTC)", "Actor", "Event", "Record"],
             "rows": [[row["created"][:19].replace("T", " "), row["actor"], words(row["action"]), row["object"]]
                      for row in history]},
            {"title": "Provenance", "rows": [
                ["Source", evaluation["source"]], *[[name, value] for name, value in evaluation["provenance"].items()
                                                    if name != "source_sha256"],
                *[[name, value] for name, value in evaluation["provenance"]["source_sha256"].items()]]},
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
    return ("<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width'>"
            f"<title>{escape(report['title'])} {report['id']}</title><link rel=stylesheet href=/report.css></head><body><header>"
            f"<p>{escape(report['context'])}</p><h1>{escape(report['headline'])}</h1>"
            f"<p>{escape(report['title'])} #{report['id']} · {escape(report['created'][:19].replace('T', ' '))} UTC</p></header>"
            + "".join(parts) + "<footer>Research prototype. A qualified person must confirm every action.</footer></body></html>")
