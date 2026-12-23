"""The runs known to the project, each tied to a committed evidence file.

HISTORICAL_IMPORT: the result was measured earlier and is copied from its evidence file. Nothing is
trained or evaluated again. MEASURED_HERE: the evaluation ran on this computer for this branch.
A value copied from a document is written here as it appears there, and reading fails if it is absent.
"""
import hashlib
import json
import re

from src import registry

ROOT = registry.ROOT
DOCS = "docs/modeling/"
AI4I = {"name": "AI4I 2020", "sha256": "dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e"}
PICTURES = {"name": "Kaggle industrial fault images", "sha256": "d30ffdcdcda1258ac95d89dd90539fe7ffd7b398e693ada652b4f63c073c9b28"}
FLEET = {"name": "SCANIA Component X, original training file", "sha256": "e01cb0bd87dfab4c9dbad215d51d81282fc0d413be96d6f819ea872fb7a3c715"}
STAGES = ("EXPERIMENTAL", "VALIDATED_IN_DEVELOPMENT", "RELEASE_BLOCKED", "ARCHIVED")
EXPERIMENTS = ("AI4I Binary", "AI4I Multilabel", "SCANIA C1", "SCANIA Survival", "Computer Vision", "RAG Evaluation", "Agent Evaluation", "Decision Rules")
H1_FREEZE = "freezes/ai4i/ai4i-rf-sigmoid-v1.0.0.json"


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(path):
    """SHA-256 of the evidence as Git stores it, so Windows line endings do not change it."""
    return hashlib.sha256((ROOT / path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def quoted(path, **values):
    """Numbers copied from a document. Each must still be written there."""
    text = (ROOT / path).read_text(encoding="utf-8")
    absent = [value for value in values.values() if not re.search(rf"(?<![\d.,]){re.escape(value)}(?!\d)", text)]
    if absent:
        raise ValueError(f"{path} no longer contains {', '.join(absent)}")
    return {name: float(value.replace(",", ".")) for name, value in values.items()}


def run(experiment, name, evidence, metrics, *, stage, reason, protocol, dataset=None, params=None, model=None, origin="HISTORICAL_IMPORT"):
    return {"experiment": experiment, "name": name, "evidence": evidence, "evidence_sha256": digest(evidence),
            "metrics": {key: float(value) for key, value in metrics.items() if value is not None}, "stage": stage, "reason": reason,
            "protocol": protocol, "dataset": dataset, "params": params or {}, "model": model, "origin": origin}


def ai4i_binary():
    validation, calibration = DOCS + "ai4i_step512_validation_results.md", DOCS + "ai4i_step513_task_a_calibration_results.md"
    rule = "Train 6,981 rows, Validation 1,497 rows, protected Test never opened"
    archived = {"stage": "ARCHIVED", "reason": "Référence de comparaison.", "protocol": rule, "dataset": AI4I}
    yield run("AI4I Binary", "Dummy", validation, quoted(validation, average_precision="0.03340013", roc_auc="0.50000000", brier="0.03228466"), **archived)
    yield run("AI4I Binary", "Logistic regression", validation,
              quoted(validation, average_precision="0.36160549", roc_auc="0.87288182", brier="0.11775012"), **archived)
    yield run("AI4I Binary", "Random forest", validation,
              quoted(validation, average_precision="0.73357673", roc_auc="0.98315135", brier="0.02506334", f1="0.6074"), **archived)
    yield run("AI4I Binary", "Random forest, sigmoid calibration (H1)", calibration,
              quoted(calibration, average_precision="0.733576725139", roc_auc="0.983151347616", brier="0.016280431626", log_loss="0.057445637596"),
              stage="RELEASE_BLOCKED", reason="Jalon G2 bloqué : aucune approbation. Calibré sur un banc d'essai simulé seulement.",
              protocol=rule + ". Sigmoid mapping fitted on Train out-of-fold scores", dataset=AI4I, params={"threshold": .16},
              model={"name": "ai4i_h1", "version": "ai4i-rf-sigmoid-v1.0.0", "sha256": "994e1cdd8dd0fa0bd88dc9bd7b827b0edeb0d0bc3bbea92a8f7d228b3ba5e585"})


def ai4i_multilabel():
    summary, report = DOCS + "ai4i_modes_summary.json", DOCS + "evaluation_report.md"
    comparison = load(summary)["comparison"]
    for name, row in comparison["candidates"].items():
        served = name == comparison["served"]
        yield run("AI4I Multilabel", f"Comparison: {name}", summary,
                  {"macro_oof_average_precision": row["macro_oof_pr_auc"], **{f"oof_average_precision_{mode}": value for mode, value in row["oof_pr_auc"].items()},
                   **{f"oof_f1_{mode}": value for mode, value in row["oof_f1_at_own_threshold"].items()}},
                  stage="ARCHIVED", reason="Réglage du modèle retenu." if served else "Réglage non retenu.",
                  protocol="Five Train folds, seed 42, macro out-of-fold average precision", dataset=AI4I, params={"folds": 5, "seed": 42, "served": served})
    package = registry.models()["ai4i_modes"]
    yield run("AI4I Multilabel", "Served package, Validation", report,
              quoted(report, macro_f1="0.773", micro_f1="0.803", hamming_loss="0.0042", f1_TWF="0.15", roc_auc_TWF="0.967", f1_HDF="0.94"),
              stage="VALIDATED_IN_DEVELOPMENT", reason="TWF non fiable. RNF sans modèle. HDF, PWF et OSF suivent des formules du jeu simulé.",
              protocol="1,497 Validation rows, thresholds from Train folds, protected Test never opened", dataset=AI4I,
              params={"unsupported_mode": "RNF", "rows": 1497}, model={"name": "ai4i_modes", "version": package["path"].split("/")[-1], "sha256": package["sha256"]})


def scania_c1():
    s5, holdout = DOCS + "scania_s5_s11.md", DOCS + "scania_holdout_evaluation.json"
    rule = "Internal holdout of the original training file, vehicles kept whole. Official Validation and Test never opened"
    for name, values in {"HGB, current readout (S4)": ("0,112972", "0,840266", "0,026462", "0,155391"),
                         "HGB, four readouts (S5)": ("0,156864", "0,845452", "0,023230", "0,096886"), "LSTM, 16 units (S5)": ("0,118520", "0,817631", "0,023763", "0,101898"),
                         "HGB S4 with out-of-fold sigmoid": ("0,099647", "0,780976", "0,024955", "0,116408")}.items():
        yield run("SCANIA C1", name, s5, quoted(s5, **dict(zip(("vehicle_average_precision", "vehicle_roc_auc", "brier", "log_loss"), values, strict=True))),
                  stage="ARCHIVED", reason="Comparaison historique.", protocol=rule, dataset=FLEET, params={"horizon": 48})
    data, package = load(holdout)["c1"], registry.models()["scania_c1"]
    score, age = data["ranking"]["c1"], data["ranking"]["age_only"]
    yield run("SCANIA C1", "Vehicle age only", holdout, {"vehicle_average_precision": age["vehicle_ap"]["value"], "vehicle_roc_auc": age["vehicle_roc_auc"]["value"]},
              stage="ARCHIVED", reason="Référence de comparaison.", protocol=rule, dataset=FLEET, params={"horizon": 48})
    yield run("SCANIA C1", "Served C1 package", holdout, {
        "vehicle_average_precision": score["vehicle_ap"]["value"], "vehicle_average_precision_low": score["vehicle_ap"]["95ci"][0],
        "vehicle_average_precision_high": score["vehicle_ap"]["95ci"][1], "vehicle_roc_auc": score["vehicle_roc_auc"]["value"],
        "no_feature_average_precision": data["ranking"]["no_feature_ap"]},
        stage="RELEASE_BLOCKED", reason="Seuil de revue sans approbation d'exploitation. Test officiel verrouillé.", protocol=rule, dataset=FLEET,
        params={"horizon": 48, "vehicles": data["vehicles"], "bootstrap_replicates": 300, "seed": 42},
        model={"name": "scania_c1", "version": package["path"].split("/")[-1], "sha256": package["sha256"]})


def scania_survival():
    holdout = DOCS + "scania_holdout_evaluation.json"
    data, package = load(holdout)["survival"], registry.models()["scania_survival"]
    for name, row in data["models"].items():
        reference = name == "kaplan_meier"
        yield run("SCANIA Survival", {"cox_ph": "Cox PH", "weibull_aft": "Weibull AFT", "kaplan_meier": "Kaplan-Meier, no sensor"}[name], holdout,
                  {"c_index": row["c_index"]["value"], "integrated_brier_score": row["integrated_brier_score"], "grouped_nll": row["grouped_nll"]},
                  stage="ARCHIVED" if reference else "RELEASE_BLOCKED",
                  reason="Référence de comparaison." if reference else "Calibration non validée : 0 candidat accepté sur 4. Test officiel verrouillé.",
                  protocol="4,681 held-out training vehicles, right censoring weighted by Kaplan-Meier", dataset=FLEET,
                  params={"vehicles": data["vehicles"], "events": data["events"], "accepted_calibration_candidates": 0},
                  model=None if reference else {"name": "scania_survival", "version": package["path"].split("/")[-1], "sha256": package["sha256"]})


def vision():
    repeated, record, first = DOCS + "vision_validation.json", DOCS + "vision_defects.md", DOCS + "vision_v1_v8.md"
    data, package = load(repeated), registry.models()["vision_defects"]
    reason = "Vérité terrain et droits non résolus. Étiquettes issues des noms de dossiers."
    yield run("Computer Vision", "OpenCLIP reference bank v0.1.0", first, {}, stage="ARCHIVED", reason="Démonstration technique. Aucun score de défaut.",
              protocol="Eight procedural pictures, no ground truth", params={"encoder": "laion/CLIP-ViT-B-32-laion2B-s34B-b79K"})
    yield run("Computer Vision", "Served package, held-out pictures", record, quoted(record, accuracy="0.439", macro_f1="0.428", majority_accuracy="0.212"),
              stage="EXPERIMENTAL", reason=reason, protocol="66 held-out pictures, near-duplicates kept together", dataset=PICTURES, params={"pictures": 66},
              model={"name": "vision_defects", "version": package["path"].split("/")[-1], "sha256": package["sha256"]})
    for name, key in (("Training procedure, repeated folds", "procedure"), ("File properties only", "file_properties_only")):
        yield run("Computer Vision", name, repeated, {"accuracy": data[key]["accuracy"]["mean"], "macro_f1": data[key]["macro_f1"],
                  "anomaly_flagged": data[key]["anomaly_flagged"]["mean"], "normal_cleared": data[key]["normal_cleared"]["mean"]},
                  stage="EXPERIMENTAL" if key == "procedure" else "ARCHIVED", reason=reason if key == "procedure" else "Contrôle du biais de collecte.",
                  protocol="Ten repeats of five grouped folds, 219 pictures", dataset=PICTURES, params={"repeats": 10, "folds": 5})


def rag():
    fleet = DOCS + "scania_rag_evaluation.json"
    for manuals, name, row in [(path, name, row) for path in (DOCS + "manufacturing_rag_evaluation.json", DOCS + "manufacturing_rag_evaluation_fr.json")
                               for name, row in load(path)["sets"].items()]:
        found = row["retrieval"]
        yield run("RAG Evaluation", f"Manufacturing manuals, {name} questions", manuals, {
            "hit_at_1": found["hit_at_1"], "hit_at_5": found["hit_at_5"], "mrr_at_5": found["mean_reciprocal_rank_at_5"],
            "unsupported_refused": found["unsupported_correctly_refused"] / found["unsupported_questions"],
            "excerpts_on_cited_page": row["citations"]["excerpts_found_on_cited_page"] / row["citations"]["excerpts_checked"]},
            stage="EXPERIMENTAL", reason="Petit jeu écrit par les développeurs.", protocol=row["use"], params={"retrieval": "BM25 + TF-IDF, RRF", "language_model": "none"})
    for name, row in load(fleet)["sets"].items():
        yield run("RAG Evaluation", f"SCANIA documents, {name} questions", fleet, {
            "recall_at_5": row["recall_at_5"], "mrr_at_5": row["mrr_at_5"], "unsupported_refused": row["unsupported_refused"] / row["unsupported_questions"],
            "mean_latency_ms": row["mean_latency_ms"]}, stage="EXPERIMENTAL", reason="Petit jeu écrit par les développeurs.",
            protocol="Expected pages chosen by reading the two papers", params={"questions": row["questions"], "retrieval": "BM25 + TF-IDF, RRF", "language_model": "none"},
            origin="MEASURED_HERE")


def agent():
    path = DOCS + "agent_evaluation.json"
    data = load(path)
    for name, key in (("Rules only", "rules_only"), ("Rules and local language model", "with_language_model")):
        if key in data:
            sets = {part: data[key][part] for part in ("tuning", "fresh")}
            yield run("Agent Evaluation", name, path, {
                **{f"routing_{part}": row["all"]["share"] for part, row in sets.items()}, "routing_fresh_low": sets["fresh"]["all"]["wilson_95ci"][0],
                "routing_fresh_high": sets["fresh"]["all"]["wilson_95ci"][1], "extra_tools_fresh": sets["fresh"]["extra_tools"],
                "model_failures": sum(row["model_failures"] for row in sets.values()), "median_seconds_fresh": sets["fresh"]["median_seconds"]},
                stage="EXPERIMENTAL", reason="Routage mesuré sur un petit jeu écrit par le développeur.",
                protocol="40 tuning questions, 28 fresh questions read once", origin="MEASURED_HERE",
                params={"language_model": data[key].get("model", "none"), "questions_sha256": data["questions_sha256"]})


def limits():
    path = DOCS + "scientific_limits.json"
    data = load(path)
    shared = {"stage": "ARCHIVED", "protocol": "No training, no recalibration, protected Test never opened", "origin": "MEASURED_HERE"}
    wear, fleet = data["tool_wear_failure"], data["scania"]
    yield run("AI4I Multilabel", "Tool wear, ceiling of a perfect model (simulated)", path,
              {"oracle_average_precision": wear["oracle_average_precision"], "oracle_best_f1": wear["oracle_best_f1"],
               "share_of_tool_changes_with_failure": wear["changes_with_failure"]["share"]},
              reason="Plafond simulé, pas un modèle.", dataset=AI4I, params={"simulated_rows": wear["published_mechanism"]["simulated_rows"], "seed": 42}, **shared)
    alert = fleet["alert_on_5_percent_of_readouts"]
    yield run("SCANIA C1", "Stored scores, age groups and alerts per vehicle", path,
              {"roc_auc": fleet["all"]["roc_auc"], "roc_auc_oldest_third": fleet["by_age_third"][-1]["roc_auc"],
               "repaired_vehicles_flagged": alert["repaired_vehicles_flagged_in_their_last_48_steps"]["share"],
               "other_vehicles_flagged_once": alert["vehicles_without_a_known_repair_but_flagged_once"]["share"]},
              reason="Lecture de scores déjà enregistrés.", dataset=FLEET, params={"bootstrap_draws": fleet["bootstrap_draws"]}, **shared)


def decision_rules():
    """The routing thresholds are a written proposal, so they are parameters. Only the comparison weights are plotted."""
    path = "configs/decision_routing.json"
    data = load(path)
    impact = {f"{criterion}_{level}": value for criterion, levels in data["impact"].items() for level, value in levels.items()}
    yield run("Decision Rules", f"Routing rules {data['version']}", path, {f"weight_{key}": value for key, value in data["option_weights"].items()},
              stage="EXPERIMENTAL", reason="Proposition académique. L'exploitant n'a validé aucun seuil.", origin="MEASURED_HERE",
              protocol="Written rules, not learned from data", params={"status": data["status"], "minimum_known_criteria": data["minimum_known_criteria"],
                                                                     "repair_or_purchase_from": data["repair_or_purchase_from"], **impact})


def runs():
    return [row for source in (ai4i_binary, ai4i_multilabel, scania_c1, scania_survival, vision, rag, agent, limits, decision_rules) for row in source()]
