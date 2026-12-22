"""Multi-label AI4I inference with explicit abstention."""
import json
import math
from io import BytesIO
from pathlib import Path

import numpy as np

from src.registry import checked_bytes
from . import ai4i_data as data

UNITS = {"air_temperature_K": "K", "process_temperature_K": "K", "rotational_speed_rpm": "tr/min",
         "torque_Nm": "Nm", "tool_wear_min": "min"}
LABELS = {"product_type": "Type de produit", "air_temperature_K": "Température de l'air",
          "process_temperature_K": "Température du procédé", "rotational_speed_rpm": "Vitesse de rotation",
          "torque_Nm": "Couple", "tool_wear_min": "Usure de l'outil"}
NAMES = {"TWF": "Usure de l'outil", "HDF": "Défaut de dissipation thermique", "PWF": "Défaut de puissance",
         "OSF": "Surcharge mécanique", "RNF": "Défaillance aléatoire"}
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
        return {mode: np.stack([member.predict_proba(x)[:, 1] for member in members])
                for mode, members in self.members.items()}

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
                reasons.append("Chaque relevé est dans sa plage, mais cette combinaison n'existe pas à l'entraînement.")
        return reasons

    def _factors(self, kind, values, mode, score):
        """Score change when one reading is replaced by its training median."""
        changed = np.tile(values, (len(data.FIELDS), 1))
        for i, field in enumerate(data.FIELDS):
            changed[i, i] = self.support["median"][field]
        alternatives = self._scores([kind] * len(changed), changed)[mode].mean(axis=0)
        effects = [{"factor": LABELS[field], "value": f"{shown(values[i])} {UNITS[field]}",
                    "median": f"{shown(self.support['median'][field])} {UNITS[field]}",
                    "score_change": float(score - alternatives[i])}
                   for i, field in enumerate(data.FIELDS)]
        return sorted(effects, key=lambda item: -abs(item["score_change"]))[:3]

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
        members = self._scores([kind], values[None])
        modes = []
        for mode in self.package["supported_modes"]:
            folds = members[mode][:, 0]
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
                    f"{shown(quality['recall'], '.0%')} sur {quality['positives']} cas. AI4I tire cette panne au hasard." if weak else
                    f"Validé sur {quality['positives']} cas seulement. L'étiquette du jeu est une formule de ces "
                    "mêmes relevés."),
                "factors": self._factors(kind, values, mode, score) if status in ("DETECTED", "UNCERTAIN") else []})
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
