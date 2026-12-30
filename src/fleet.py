"""SCANIA fleet replay: C1 risk score, survival models and the documented review policy.

Vehicles come from the original training file but were held out of every fit and of the
policy threshold. This replays recorded history. No live vehicle is connected.
"""
import json
from io import BytesIO
from pathlib import Path

import numpy as np

from src.prediction.scania import temporal
from src.prediction.scania.curves import survival_curves
from src.prediction.scania.interval_calibration import _predict_base_hazards, _preprocess_from_artifact
from src.registry import checked_bytes
from src.rag.ingest import sha256_file

HORIZONS = (6, 12, 24, 48)
CURVE_STEPS = tuple(range(0, 151, 6))  # The holdout evaluation covers 24 to 150 steps.
OBSERVED_FOLLOW_UP = 496.4  # Longest gap between a training landmark and its endpoint.
UNIT = "pas de temps anonymisés"


def cox_explanation(values, params, sensors):
    """Decompose the frozen Cox predictor, grouping each sensor with its missingness indicator."""
    terms = values * params["cox_coefficients"]
    count = len(sensors)
    groups = np.r_[terms[:count] + terms[count + 1:], terms[count]]
    names = [f"Capteur {sensor}" for sensor in sensors] + ["Temps au relevé"]
    main = np.argsort(-np.abs(groups), kind="stable")[:5]
    eta = float(values @ params["cox_coefficients"])
    return {"method": "COX_LOG_HAZARD_ADDITIVE", "log_relative_hazard": eta,
            "clipped_log_relative_hazard": float(np.clip(eta, -50.0, 50.0)),
            "drivers": [{"feature": names[i], "contribution": float(groups[i]),
                         "missing": bool(values[count + 1 + i]) if i < count else False} for i in main],
            "other_contributions": float(groups.sum() - groups[main].sum()),
            "interpretation": "Contributions au log du risque relatif Cox PH, par rapport aux entrées standardisées à zéro. "
                              "Chaque capteur inclut son indicateur de valeur manquante. Ces contributions ne décrivent ni le score C1 ni une cause physique."}


class Fleet:
    def __init__(self, folder, package_sha256, survival, survival_report_sha256):
        import joblib

        folder, survival = Path(folder), Path(survival)
        self.package = json.loads(checked_bytes(folder / "package.json", package_sha256))
        if self.package["schema"] != "scania-c1-package-v1":
            raise ValueError("Unexpected SCANIA package.")
        self.sha256, files = package_sha256, self.package["files"]
        self.model = joblib.load(BytesIO(checked_bytes(folder / "c1.joblib", files["c1.joblib"])))
        if sha256_file(folder / "fleet_sensors.npy") != files["fleet_sensors.npy"]:
            raise ValueError("SHA-256 mismatch: fleet_sensors.npy")
        self.x = np.load(folder / "fleet_sensors.npy", mmap_mode="r")
        with np.load(BytesIO(checked_bytes(folder / "fleet_index.npz", files["fleet_index.npz"]))) as index:
            vehicles, self.times = index["vehicle"], index["time_step"]
        self.specs = json.loads(checked_bytes(folder / "fleet_specifications.json",
                                              files["fleet_specifications.json"]))
        starts = np.flatnonzero(np.r_[True, vehicles[1:] != vehicles[:-1]])
        self.rows = {int(vehicles[a]): (int(a), int(b))
                     for a, b in zip(starts, [*starts[1:], len(vehicles)], strict=True)}
        self.previous = np.arange(len(vehicles)) - 1
        self.previous[starts] = -1

        report = json.loads(checked_bytes(survival / "survival_report.json", survival_report_sha256))
        self.survival_run = report["created_utc"]
        self.survival_sha256 = report["artifacts"]["survival_parameters.npz"]
        self.survival_quality = {name: {key: values[key] for key in ("harrell_c_index", "integrated_brier_score")}
                                 for name, values in report["evaluation"]["metrics"].items()}
        with np.load(BytesIO(checked_bytes(survival / "survival_parameters.npz", self.survival_sha256))) as archive:
            self.params = {name: archive[name] for name in archive.files}
        if [name.removeprefix("sensor::") for name in self.params["model_feature_names"][:105]] != \
                self.package["sensors"]:
            raise ValueError("The survival and C1 sensor orders differ.")
        self.last_scores = None

    def status(self):
        return {"status": "RESEARCH_REPLAY_AVAILABLE", "package_sha256": self.sha256,
                "run_id": self.package["run_id"], "origin": self.package["origin"],
                "fleet": self.package["fleet"], "holdout": self.package["holdout"],
                "policy": self.package["policy"], "unit": UNIT, "sensors": self.package["sensors"],
                "score_semantics": self.package["score_semantics"],
                "survival": {"run_id": self.survival_run, "parameters_sha256": self.survival_sha256,
                             "holdout_quality": self.survival_quality},
                "mode": "HISTORICAL_REPLAY_NOT_LIVE"}

    def _span(self, vehicle):
        if type(vehicle) is not int or vehicle not in self.rows:
            raise ValueError("Ce véhicule n'existe pas dans l'historique de la flotte.")
        return self.rows[vehicle]

    def _latest(self):
        """The risk score of the last readout of each vehicle, computed once."""
        if self.last_scores is None:
            last = np.array([stop - 1 for _, stop in self.rows.values()])
            self.last_scores = dict(zip(self.rows, self._risk(last).tolist(), strict=True))
        return self.last_scores

    def exposure(self, limit=3):
        """How many vehicles reach the review threshold at their last readout, the spread of the scores, and the highest ones."""
        scores, threshold = self._latest(), self.package["policy"]["threshold"]
        spread = [0] * 25
        for score in scores.values():
            spread[min(int(score * 25), 24)] += 1
        return {"vehicles": len(scores), "above": sum(score >= threshold for score in scores.values()), "threshold": threshold, "spread": spread,
                "top": [{"vehicle": v, "score": scores[v]} for v in sorted(scores, key=lambda v: -scores[v])[:limit]]}

    def vehicles(self, query="", limit=50, offset=0, by_risk=False):
        """List vehicles by number, or by the risk score of their last readout."""
        self._latest()
        found = [v for v in self.rows if str(v).startswith(query.strip())]
        if by_risk:
            found.sort(key=lambda v: -self.last_scores[v])
        return {"total": len(found), "threshold": self.package["policy"]["threshold"], "spread": self.exposure()["spread"], "vehicles": [
            {"vehicle": v, "readouts": self.rows[v][1] - self.rows[v][0], "last_score": self.last_scores[v],
             "last_step": float(self.times[self.rows[v][1] - 1])} for v in found[offset:offset + limit]]}

    def _risk(self, rows):
        return self.model.predict_proba(temporal.summary(self.x, self.times, self.previous, rows))[:, 1]

    def history(self, vehicle, sensor=None):
        start, stop = self._span(vehicle)
        sensors = self.package["sensors"]
        sensor = sensor or sensors[0]
        if sensor not in sensors:
            raise ValueError("Choisissez un capteur de la liste.")
        values, last = np.asarray(self.x[start:stop, sensors.index(sensor)]), self._latest()
        return {"vehicle": vehicle, "rank": 1 + sum(score > last[vehicle] for score in last.values()), "ranked": len(last), "specifications": self.specs[str(vehicle)],
                "steps": self.times[start:stop].tolist(), "sensor": sensor,
                "values": [None if np.isnan(value) else float(value) for value in values],
                "risk_scores": self._risk(np.arange(start, stop)).tolist(),
                "threshold": self.package["policy"]["threshold"], "unit": UNIT}

    def evaluate(self, vehicle, step):
        start, stop = self._span(vehicle)
        if type(step) not in (int, float):
            raise ValueError("Choisissez un pas d'observation enregistré.")
        match = np.flatnonzero(np.isclose(self.times[start:stop], step, rtol=0, atol=1e-9))
        if len(match) != 1:
            raise ValueError("Choisissez un pas d'observation enregistré pour ce véhicule.")
        row = start + int(match[0])
        # Only this row and earlier ones are reachable through the backward links.
        score = float(self._risk(np.array([row]))[0])
        matrix, _ = _preprocess_from_artifact(np.asarray(self.x[row:row + 1]), self.times[row:row + 1], self.params)
        risks = {name: -np.expm1(-hazard[0]) for name, hazard in _predict_base_hazards(matrix, self.params).items()}
        shape = float(self.params["aft_shape"][0])
        scale = float(np.exp(np.clip(self.params["aft_log_scale_intercept"][0]
                                     + matrix[0] @ self.params["aft_coefficients"], -50, 50)))
        quantiles = {name: scale * (-np.log1p(-q)) ** (1 / shape)
                     for name, q in (("q10", .1), ("median", .5), ("q90", .9))}
        policy = self.package["policy"]
        missing = int(np.isnan(self.x[row]).sum())
        readouts = row - start + 1
        warnings = []
        if readouts < self.package["window"]:
            warnings.append(f"Seulement {readouts} relevé(s) à ce pas. Le modèle en utilise quatre.")
        if missing:
            warnings.append(f"{missing} valeurs de capteur sur 105 manquent à ce pas.")
        unusual = int((np.abs(matrix[0][:106]) > 10).sum())
        if unusual:
            warnings.append(f"{unusual} entrée(s) à plus de 10 écarts-types de la moyenne d'entraînement. "
                            "Les estimations de survie extrapolent et peuvent être absurdes.")
        elevated = score >= policy["threshold"]
        return {
            "source": "SCANIA Component X, version 2", "vehicle": vehicle,
            "observation_step": float(self.times[row]), "readouts_used": min(readouts, 4),
            "readouts_available": readouts, "missing_sensor_values": missing,
            "specifications": self.specs[str(vehicle)], "mode": "HISTORICAL_REPLAY_NOT_LIVE",
            "risk": {"score": score, "semantics": self.package["score_semantics"], "horizon": 48, "unit": UNIT,
                     "threshold": policy["threshold"], "level": "REVIEW" if elevated else "ROUTINE",
                     "policy": policy["rule"], "policy_approval": policy["approval"],
                     "policy_evaluation": policy["evaluation"]},
            "survival": {"horizons": [{"horizon": h, "cox_ph": float(risks["cox_ph"][i]),
                                       "weibull_aft": float(risks["weibull_aft"][i]),
                                       "spread": float(abs(risks["cox_ph"][i] - risks["weibull_aft"][i]))}
                                      for i, h in enumerate(HORIZONS)],
                         "curve": {"steps": list(CURVE_STEPS), **{
                             name: values[0].tolist() for name, values in
                             survival_curves(matrix, self.params, CURVE_STEPS).items()}},
                         "target": "Première réparation enregistrée du composant X", "calibrated": False,
                         "extrapolated": bool(unusual),
                         "cox_explanation": cox_explanation(matrix[0], self.params, self.package["sensors"])},
            "remaining_time": {"unit": UNIT, "target": "Temps avant la première réparation enregistrée, pas avant une panne physique",
                               "model": "Weibull AFT", "calibrated": False,
                               **{name: float(value) for name, value in quantiles.items()},
                               "beyond_observed_follow_up": [name for name, value in quantiles.items()
                                                             if value > OBSERVED_FOLLOW_UP],
                               "observed_follow_up": OBSERVED_FOLLOW_UP},
            "warnings": warnings,
            "proposal": {"action": "INSPECT_COMPONENT_X",
                         "reason": "Le score de risque atteint le seuil de revue."} if elevated else None,
            "provenance": {"c1_package_sha256": self.sha256, "c1_run_id": self.package["run_id"],
                           "survival_run_id": self.survival_run,
                           "survival_parameters_sha256": self.survival_sha256,
                           "source_sha256": self.package["source_sha256"]},
        }
