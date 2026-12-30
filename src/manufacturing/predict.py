"""Multi-label AI4I inference with explicit abstention."""
import json
import math
from io import BytesIO
from pathlib import Path

import numpy as np

from src.registry import checked_bytes
from . import ai4i_data as data
from .fusion import NAMES

UNITS = {"air_temperature_K": "K", "process_temperature_K": "K", "rotational_speed_rpm": "tr/min",
         "torque_Nm": "Nm", "tool_wear_min": "min"}
LABELS = {"product_type": "Type de produit", "air_temperature_K": "Température de l'air",
          "process_temperature_K": "Température du procédé", "rotational_speed_rpm": "Vitesse de rotation",
          "torque_Nm": "Couple", "tool_wear_min": "Usure de l'outil"}
FULL = 2 ** len(data.FIELDS) - 1  # Every reading is kept.
CURVE_POINTS = 41
SEMANTICS = "Score du modèle entre 0 et 1. Il n'est pas calibré : ne le lisez pas comme une probabilité."


def shown(value, pattern="g"):
    """Format a number with a decimal comma."""
    return format(value, pattern).replace(".", ",").replace("%", " %")


def validate(record):
    """Return the missing fields. Raise when a supplied value is invalid."""
    if not isinstance(record, dict) or set(record) - {"product_type", *data.FIELDS}:
        raise ValueError("Fournissez uniquement les six paramètres de fonctionnement.")
    kind = record.get("product_type")
    if kind is not None and kind not in data.TYPES:
        raise ValueError("Le type de produit doit être L, M ou H.")
    for field in data.FIELDS:
        value = record.get(field)
        if value is None:
            continue
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(f"{LABELS[field]} : saisissez un nombre.")
        if value < 0 or (value == 0 and field != "tool_wear_min"):
            raise ValueError(f"{LABELS[field]} : la valeur doit être positive.")
        if UNITS[field] == "K" and value < 150:
            raise ValueError(f"{LABELS[field]} : saisissez des kelvins. {shown(value)} ressemble à des degrés Celsius.")
        if value > 1e6:
            raise ValueError(f"{LABELS[field]} : valeur physiquement impossible.")
    return [field for field in ("product_type", *data.FIELDS) if record.get(field) is None]


def _positive(member, x):
    """The score of the positive class, exactly as `predict_proba` gives it.

    scikit-learn starts one task per tree, which costs more than reading the tree when there are few rows. The trees are read here in
    the same order and with the same sum, so the result is the same to the last bit. A test checks it.
    """
    if not hasattr(member, "estimators_"):
        return member.predict_proba(x)[:, 1]
    rows, total = x.astype(np.float32), np.zeros((len(x), 2))
    for tree in member.estimators_:
        total += tree.tree_.predict(rows)
    return (total / len(member.estimators_))[:, 1]


class ModePredictor:
    def __init__(self, folder, package_sha256):
        import joblib

        folder = Path(folder)
        self.package = json.loads(checked_bytes(folder / "package.json", package_sha256))
        if self.package["schema"] != "ai4i-mode-package-v1":
            raise ValueError("Unexpected AI4I mode package.")
        self.sha256 = package_sha256
        self.members = joblib.load(BytesIO(checked_bytes(folder / "models.joblib",
                                                         self.package["models_sha256"])))
        self.support = self.package["support"]

    def status(self):
        return {"status": "ACADEMIC_INFERENCE_AVAILABLE", "run_id": self.package["run_id"],
                "model": self.package["model"], "package_sha256": self.sha256,
                "supported_modes": self.package["supported_modes"],
                "unsupported_modes": self.package["unsupported_modes"],
                "validation": self.package["validation"], "support": {
                    key: self.support[key] for key in ("minimum", "maximum")},
                "label_rule_audit": self.package["label_rule_audit"],
                "score_semantics": SEMANTICS, "data": self.package["data"]}

    def _scores(self, kinds, values):
        x = data.features(kinds, values, physical=self.package["physical_features"])
        return {mode: np.stack([_positive(member, x) for member in members]) for mode, members in self.members.items()}

    def _outside(self, values):
        reasons = []
        for field, value in zip(data.FIELDS, values, strict=True):
            low, high = self.support["minimum"][field], self.support["maximum"][field]
            if not low <= value <= high:
                reasons.append(f"{LABELS[field]} : {shown(value)} {UNITS[field]}, hors de la plage d'entraînement "
                               f"{shown(low)}–{shown(high)}.")
        gap, (low, high) = values[1] - values[0], self.support["temperature_gap_K"]
        if not low - 1e-6 <= gap <= high + 1e-6:
            reasons.append(f"L'écart de température procédé-air, {shown(gap, '.1f')} K, sort de la plage "
                           f"{shown(low, '.1f')}–{shown(high, '.1f')} K.")
        if not reasons:
            offset = np.array([values[0], values[1], math.log(values[2]), values[3], values[4]]) - \
                self.support["joint_centre"]
            distance = float(offset @ np.array(self.support["joint_precision"]) @ offset)
            if distance > self.support["joint_distance_limit"]:
                reasons.append("Chaque relevé est dans sa plage, mais leur combinaison est plus atypique que tous les "
                               "relevés d'entraînement.")
        return reasons

    def _coalitions(self, values):
        """Every mix of the readings and of their training medians. Bit i of the row number keeps reading i."""
        medians = [self.support["median"][field] for field in data.FIELDS]
        kept = (np.arange(FULL + 1)[:, None] >> np.arange(len(data.FIELDS))) & 1
        return np.where(kept == 1, values, medians)

    def _named(self, i, values):
        field = data.FIELDS[i]
        return {"factor": LABELS[field], "value": f"{shown(values[i])} {UNITS[field]}",
                "median": f"{shown(self.support['median'][field])} {UNITS[field]}"}

    def _factors(self, values, scores):
        """Score change when one reading is replaced by its training median."""
        effects = [self._named(i, values) | {"score_change": float(scores[FULL] - scores[FULL ^ 1 << i])} for i in range(len(data.FIELDS))]
        return sorted(effects, key=lambda item: -abs(item["score_change"]))[:3]

    def _contributions(self, values, scores):
        """Exact Shapley values of the five readings against their training medians, for the same product type.

        They share the difference between this score and the score of a machine at the medians, and take into account the readings
        that act together. They describe the model, not the cause of a failure.
        """
        n, result = len(data.FIELDS), []
        for i in range(n):
            bit = 1 << i
            share = sum(math.factorial(size := mask.bit_count()) * math.factorial(n - size - 1) / math.factorial(n)
                        * (scores[mask | bit] - scores[mask]) for mask in range(FULL + 1) if not mask & bit)
            result.append(self._named(i, values) | {"contribution": float(share)})
        return sorted(result, key=lambda item: -abs(item["contribution"]))

    def predict(self, record):
        missing = validate(record)
        common = {"source": "AI4I 2020, jeu de données simulé", "package_sha256": self.sha256,
                  "run_id": self.package["run_id"], "model": self.package["model"],
                  "score_semantics": SEMANTICS}
        unsupported = [{
            "mode": mode, "name": NAMES[mode], "status": "UNSUPPORTED", "score": None,
            "threshold": None, "factors": [],
            "limitation": f"Aucun modèle : {counts['train_positives']} seul exemple à l'entraînement."
            if counts["train_positives"] == 1 else
            f"Aucun modèle : {counts['train_positives']} exemples à l'entraînement."}
            for mode, counts in self.package["unsupported_modes"].items()]
        if missing:
            return common | {"status": "INSUFFICIENT_INFORMATION", "missing": [LABELS[f] for f in missing],
                             "detected": [], "modes": [], "derived": None, "reasons": [
                                 "Renseignez tous les paramètres. Une valeur manquante n'est jamais remplacée."]}
        kind = record["product_type"]
        values = np.array([float(record[field]) for field in data.FIELDS])
        outside = self._outside(values)
        rows = self._coalitions(values)
        members = self._scores([kind] * len(rows), rows)
        modes = []
        for mode in self.package["supported_modes"]:
            folds = members[mode][:, FULL]
            score, threshold = float(folds.mean()), self.package["thresholds"][mode]
            above = int((folds >= threshold).sum())
            quality = self.package["validation"]["per_mode"][mode]
            if outside:
                status = "ABSTAINED"
            elif 0 < above < len(folds):
                status = "UNCERTAIN"
            else:
                status = "DETECTED" if above else "NOT_DETECTED"
            weak = quality["f1"] < 0.7
            modes.append({
                "mode": mode, "name": NAMES[mode], "status": status, "score": score,
                "threshold": threshold, "members_above_threshold": above, "members": len(folds),
                "reliability": "LOW" if weak else "HIGH_ON_BENCHMARK",
                "limitation": (
                    f"Peu fiable en validation : précision {shown(quality['precision'], '.0%')}, rappel "
                    f"{shown(quality['recall'], '.0%')} sur {quality['positives']} cas. Le jeu de données simulé tire cette panne au hasard." if weak else
                    f"Validé sur {quality['positives']} cas seulement. L'étiquette du jeu est une formule de ces "
                    "mêmes mesures."),
                "factors": self._factors(values, members[mode].mean(axis=0)) if status in ("DETECTED", "UNCERTAIN") else [],
                "contributions": [] if outside else self._contributions(values, members[mode].mean(axis=0)),
                "median_score": None if outside else float(members[mode].mean(axis=0)[0])})
        modes += unsupported
        detected = [row["mode"] for row in modes if row["status"] == "DETECTED"]
        uncertain = [row["mode"] for row in modes if row["status"] == "UNCERTAIN"]
        status = ("OUT_OF_DISTRIBUTION" if outside else "FAILURE_DETECTED" if detected
                  else "UNCERTAIN" if uncertain else "NO_FAILURE_DETECTED")
        air, process, speed, torque, wear = values
        return common | {
            "status": status, "missing": [], "reasons": outside, "detected": detected, "uncertain": uncertain,
            "modes": sorted(modes, key=lambda row: data.MODES.index(row["mode"])),
            "derived": {"temperature_gap_K": round(float(process - air), 2),
                        "mechanical_power_W": round(float(torque * speed * 2 * math.pi / 60), 1),
                        "wear_torque_minNm": round(float(wear * torque), 1)}}

    def simulate(self, before, after, vary=None):
        """Compare two sets of readings with the same model, and draw the score along one reading. Nothing is recorded.

        Where the readings leave the training range, the curve has no value: the model does not answer there.
        """
        for record in (before, after):
            missing = validate(record)
            if missing:
                raise ValueError(f"À renseigner : {', '.join(LABELS[field] for field in missing)}.")
        if before["product_type"] != after["product_type"]:
            raise ValueError("Gardez le même type de produit : la simulation ne change que les mesures.")
        if vary is not None and vary not in data.FIELDS:
            raise ValueError("Choisissez la mesure à faire varier.")
        first, second = self.predict(before), self.predict(after)
        result = {"before": first, "after": second, "vary": vary, "curve": None, "score_semantics": SEMANTICS, "package_sha256": self.sha256,
                  "limit": "Le modèle est recalculé avec les mesures simulées. Ce n'est pas une preuve qu'un réglage évite une panne : "
                           "changer une mesure sur une machine peut en modifier d'autres."}
        if vary:
            i = data.FIELDS.index(vary)
            x = np.linspace(self.support["minimum"][vary], self.support["maximum"][vary], CURVE_POINTS)
            rows = np.tile([float(after[field]) for field in data.FIELDS], (CURVE_POINTS, 1))
            rows[:, i] = x
            inside = [not self._outside(row) for row in rows]
            scores = {mode: members.mean(axis=0) for mode, members in self._scores([after["product_type"]] * len(rows), rows).items()}
            result["curve"] = {"label": LABELS[vary], "unit": UNITS[vary], "x": x.tolist(), "value": float(after[vary]), "scores": {
                mode: [float(value) if known else None for value, known in zip(values, inside, strict=True)] for mode, values in scores.items()}}
        return result
