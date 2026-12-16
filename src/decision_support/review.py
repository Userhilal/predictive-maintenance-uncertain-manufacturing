"""Route academic evidence to human review without authorizing maintenance."""


def review_ai4i(prediction):
    signal = prediction["selective_decision"]
    if prediction["support_warnings"]:
        reasons = ["Inputs fall outside the frozen training support. Review the readings."]
    elif signal == "ALERT":
        reasons = ["The frozen model raised an alert. Seek technical confirmation."]
    elif signal == "REVIEW":
        reasons = ["The probability falls within the frozen model's review band."]
    elif signal == "NORMAL":
        reasons = ["The benchmark model supplied no alert for this input."]
    else:
        raise ValueError("Unexpected AI4I review signal")
    return {
        "status": "REVIEW_REQUIRED" if signal != "NORMAL" or prediction["support_warnings"]
        else "NO_BENCHMARK_ALERT",
        "reasons": reasons,
        "human_review_required_for_action": True,
        "operational_action_authorized": False,
    }
