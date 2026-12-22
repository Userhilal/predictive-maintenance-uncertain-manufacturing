"""Independent visual inspection with quality, scope and confidence gates."""
import json
from io import BytesIO
from pathlib import Path

import numpy as np

from src.registry import checked_bytes
from .numpy_clip import DEFAULT_WEIGHTS, SIZE, ImageEncoder, pixels
from .quality import measure

GRID = 4


def _softmax(x):
    x = np.exp(x - x.max(axis=-1, keepdims=True))
    return x / x.sum(axis=-1, keepdims=True)


class DefectInspector:
    def __init__(self, folder, package_sha256, weights=DEFAULT_WEIGHTS):
        folder = Path(folder)
        self.package = json.loads(checked_bytes(folder / "package.json", package_sha256))
        if self.package["schema"] != "vision-defect-package-v1":
            raise ValueError("Unexpected vision package.")
        with np.load(BytesIO(checked_bytes(folder / "classifier.npz",
                                           self.package["files"]["classifier.npz"]))) as data:
            self.coef, self.intercept, self.references = data["coef"], data["intercept"], data["references"]
        self.encoder = ImageEncoder(weights)
        self.sha256 = package_sha256
        self.normal = self.package["classes"].index(self.package["normal_class"])

    def status(self):
        return {"status": "VISUAL_INSPECTION_AVAILABLE", "run_id": self.package["run_id"],
                "package_sha256": self.sha256, "classes": self.package["classes"],
                "test": self.package["test"], "data": {
                    key: self.package["data"][key] for key in ("source", "used_images", "label_provenance", "rights")},
                "localization": self.package["localization"]}

    def _scores(self, embeddings):
        return _softmax(embeddings @ self.coef.T + self.intercept)

    def _sensitivity(self, array, score):
        """Change in the anomaly score when each cell of the central crop is hidden."""
        cell, hidden = SIZE // GRID, []
        for row in range(GRID):
            for column in range(GRID):
                copy = array.copy()
                copy[row * cell:(row + 1) * cell, column * cell:(column + 1) * cell] = 0
                hidden.append(copy)
        changed = 1 - self._scores(self.encoder(np.stack(hidden)))[:, self.normal]
        return (score - changed).reshape(GRID, GRID).round(4).tolist()

    def inspect(self, image, *, sensitivity=True):
        """Inspect an RGB PIL image."""
        image = image.convert("RGB")
        quality, limits = measure(image), self.package["quality"]
        problems = []
        if quality["short_side"] < limits["minimum_short_side"]:
            problems.append(f"The short side is {quality['short_side']:.0f} pixels. "
                            f"At least {limits['minimum_short_side']} are needed.")
        if quality["sharpness"] < limits["minimum_sharpness"]:
            problems.append("The picture is blurred or has almost no detail.")
        if not limits["brightness"][0] <= quality["brightness"] <= limits["brightness"][1]:
            problems.append("The picture is too dark or too bright.")
        if quality["contrast"] < limits["minimum_contrast"]:
            problems.append("The contrast is too low.")
        result = {"source": "Kaggle industrial fault image model", "package_sha256": self.sha256,
                  "run_id": self.package["run_id"], "quality": quality, "label": None, "scores": None,
                  "anomaly_score": None, "scope_similarity": None, "sensitivity": None,
                  "score_semantics": "Uncalibrated model score, not a probability.",
                  "limitation": f"Trained on {self.package['development']['images']} web pictures whose labels "
                                "come from folder names. It does not locate or diagnose a defect."}
        if problems:
            return result | {"status": "POOR_QUALITY", "message": " ".join(problems)}
        array = pixels(image)
        embedding = self.encoder(array[None])
        similarity = float((embedding @ self.references.T).max())
        result["scope_similarity"] = similarity
        if similarity < self.package["scope"]["minimum_similarity"]:
            return result | {"status": "UNSUPPORTED_IMAGE",
                             "message": "This picture is unlike the industrial parts the model was trained on."}
        scores = self._scores(embedding)[0]
        anomaly = float(1 - scores[self.normal])
        result |= {"scores": dict(zip(self.package["classes"], map(float, scores), strict=True)),
                   "anomaly_score": anomaly}
        cuts = self.package["anomaly_decision"]
        if cuts["clear_below"] <= anomaly < cuts["flag_from"]:
            return result | {"status": "INCONCLUSIVE",
                             "message": "The model cannot tell whether this part looks damaged."}
        if anomaly < cuts["clear_below"]:
            return result | {"status": "NO_VISIBLE_ANOMALY",
                             "message": "No visible anomaly was found. Hidden damage remains possible."}
        defects = [i for i in range(len(scores)) if i != self.normal]
        best = max(defects, key=lambda i: scores[i])
        if scores[best] >= self.package["abstention"]["minimum_score"]:
            result["label"] = self.package["classes"][best]
        if sensitivity:
            result["sensitivity"] = self._sensitivity(array, anomaly)
        return result | {"status": "VISIBLE_ANOMALY", "message": (
            f"A visible anomaly is suggested, most like “{result['label']}”." if result["label"]
            else "A visible anomaly is suggested. Its type cannot be determined.")}
