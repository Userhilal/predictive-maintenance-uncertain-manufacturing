"""Research inference on authenticated original SCANIA V2 holdout landmarks."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data/processed"
RUN = PROCESSED / "scania_rul_random_landmark_v1/20261216T110204006015Z"
REPORT_SHA256 = "b25a7e5714287d06c18d66a39b257ca0315206d5211eb78acea26648fb7bf669"
HORIZONS = (6, 12, 24, 48)


class ScaniaResearch:
    def __init__(self, source, run=RUN):
        import numpy as np
        from src.prediction.scania.interval_calibration import _load_training_models, _preprocess_from_artifact
        from src.prediction.scania.rul_data import sha256_file
        from src.prediction.scania.train_survival_random_landmark import load_random_landmark_cohort

        if sha256_file(run / "survival_report.json") != REPORT_SHA256:
            raise ValueError("SCANIA research report does not match the pinned authentic random-landmark run.")
        audit = PROCESSED / "scania_audit.json"
        manifest = PROCESSED / "scania_training_manifest/train_original_observation_manifest.csv"
        report, params, self.provenance = _load_training_models(run, source, audit, manifest)
        seed = int(params["landmark_selection_seed"].item())
        cohort = load_random_landmark_cohort(source, audit, manifest, seed=seed)
        names = tuple(f"sensor::{name}" for name in cohort.feature_names)
        if (tuple(params["model_feature_names"][:105]) != names
                or cohort.audit["source_sha256"] != report["cohort"]["source_sha256"]):
            raise ValueError("SCANIA source or original sensor feature order differs from model training.")
        selected = np.flatnonzero(cohort.partitions == "internal_holdout")[:3]
        if len(selected) != 3:
            raise ValueError("Expected three original vehicle-disjoint internal holdout cases.")
        self.params = params
        self.cases = {}
        for position, index in enumerate(selected, 1):
            features = cohort.features[index:index + 1]
            landmark = cohort.landmark_times[index:index + 1]
            matrix, metadata = _preprocess_from_artifact(features, landmark, params)
            self.cases[f"scania:holdout-{position}"] = (matrix, int(metadata["missing_sensor_values"]))

    def status(self):
        return {
            "status": "RESEARCH_INFERENCE_AVAILABLE",
            "cases": list(self.cases),
            "training_run_id": self.provenance["training_run_id"],
            "model_sha256": self.provenance["survival_parameters_sha256"],
        }

    def predict(self, context_id):
        import numpy as np
        from src.prediction.scania.interval_calibration import _predict_base_hazards

        if not isinstance(context_id, str) or context_id not in self.cases:
            raise ValueError("Select one authenticated SCANIA internal-holdout context.")
        matrix, missing = self.cases[context_id]
        hazards = _predict_base_hazards(matrix, self.params)
        risks = {name: -np.expm1(-values[0]) for name, values in hazards.items()}
        return {
            "status": "RESEARCH_ONLY_RELEASE_BLOCKED",
            "source": "SCANIA Component X Version 2",
            "context_id": context_id,
            "target": "First recorded Component X repair by horizon",
            "unit": "anonymized time steps",
            "cases_scope": "Original internal-holdout landmarks drawn from authenticated training data",
            "missing_sensor_values": missing,
            "horizons": [
                {"horizon": horizon, "cox_ph": float(risks["cox_ph"][i]),
                 "weibull_aft": float(risks["weibull_aft"][i]),
                 "between_model_spread": float(abs(risks["cox_ph"][i] - risks["weibull_aft"][i]))}
                for i, horizon in enumerate(HORIZONS)
            ],
            "uncertainty": "Between-model spread is descriptive. These risks are uncalibrated and carry no individual confidence interval.",
            "provenance": self.provenance,
        }
