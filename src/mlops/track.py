"""Write runs to the local MLflow store and export the summary the application reads.

MLflow completes the committed SHA-256 registry. It never decides which package loads, stores no
weights, and gives no model a production alias.
"""
import hashlib
import json
import os
import platform
import subprocess
from datetime import datetime, timezone

# Before the import: no usage statistics may leave this computer.
os.environ.update(MLFLOW_DISABLE_TELEMETRY="true", DO_NOT_TRACK="true", MLFLOW_DISABLE_AGENT_HINT="1")

import mlflow  # noqa: E402
from mlflow.exceptions import MlflowException  # noqa: E402

from . import history  # noqa: E402
from .summary import STORAGE  # noqa: E402


def connect(storage=STORAGE):
    storage.mkdir(parents=True, exist_ok=True)
    mlflow.set_tracking_uri(f"sqlite:///{(storage / 'mlflow.db').as_posix()}")
    for name in history.EXPERIMENTS:
        if mlflow.get_experiment_by_name(name) is None:
            mlflow.create_experiment(name, artifact_location=(storage / "artifacts" / name.lower().replace(" ", "_")).as_uri())
    return mlflow.MlflowClient()


def committed(path):
    """The commit that last changed the evidence, empty when it is not committed yet."""
    found = subprocess.run(["git", "log", "-1", "--format=%H", "--", path], cwd=history.ROOT, capture_output=True, text=True, check=False)
    return found.stdout.strip()


def log(row):
    """Record one run described like the rows of `history`. The same evidence is never logged twice."""
    if row["stage"] not in history.STAGES or row["origin"] not in ("HISTORICAL_IMPORT", "MEASURED_HERE"):
        raise ValueError("Unknown stage or origin.")
    key = hashlib.sha256(json.dumps(row, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    experiment = mlflow.get_experiment_by_name(row["experiment"]).experiment_id
    known = mlflow.search_runs([experiment], f"tags.import_key = '{key}'", output_format="list")
    if known:
        return known[0].info.run_id, False
    dataset = row["dataset"] or {}
    tags = {"import_key": key, "origin": row["origin"], "stage": row["stage"], "stage_reason": row["reason"], "validation_protocol": row["protocol"],
            "evidence": row["evidence"], "evidence_sha256": row["evidence_sha256"], "evidence_commit": committed(row["evidence"]),
            "dataset": dataset.get("name", ""), "dataset_sha256": dataset.get("sha256", ""), "official_test_opened": "false",
            "model_sha256": (row["model"] or {}).get("sha256", ""), "trained_by_this_import": "false",
            "logged_on": f"Python {platform.python_version()}, {platform.system()} {platform.release()}"}
    if row["origin"] == "HISTORICAL_IMPORT":
        tags["mlflow.note.content"] = "Résultat historique copié depuis son fichier de preuve. Aucun entraînement n'a été relancé."
    with mlflow.start_run(experiment_id=experiment, run_name=row["name"], tags=tags) as active:
        mlflow.log_params(row["params"])
        mlflow.log_metrics(row["metrics"])
        mlflow.log_artifact(str(history.ROOT / row["evidence"]), "evidence")
    return active.info.run_id, True


def register(client, row, run_id):
    """A model card in MLflow: the pinned SHA-256 and a status, without weights or alias."""
    model = row["model"]
    try:
        client.create_registered_model(model["name"], description="Fiche de suivi. Les poids restent locaux et le registre Git SHA-256 décide du chargement.")
    except MlflowException as exc:
        if exc.error_code != "RESOURCE_ALREADY_EXISTS":
            raise
    if any(version.tags.get("sha256") == model["sha256"] and version.tags.get("stage") == row["stage"]
           for version in client.search_model_versions(f"name = '{model['name']}'")):
        return
    client.create_model_version(model["name"], source=f"runs:/{run_id}/evidence", run_id=run_id, description=row["reason"], tags={
        "sha256": model["sha256"], "package_version": model["version"], "stage": row["stage"], "weights": "NOT_STORED", "production_approved": "false"})


def mark_current(identifiers):
    """Evidence that changed gives a new run. The older one stays, marked as no longer current."""
    for name in history.EXPERIMENTS:
        for run in mlflow.search_runs([mlflow.get_experiment_by_name(name).experiment_id], "tags.import_key != ''", output_format="list"):
            state = str(run.info.run_id in identifiers).lower()
            if run.data.tags.get("current") != state:
                mlflow.MlflowClient().set_tag(run.info.run_id, "current", state)


def export(rows, identifiers, storage=STORAGE):
    models = {row["model"]["name"]: {**row["model"], "stage": row["stage"], "reason": row["reason"]} for row in rows if row["model"]}
    data = {"schema": "mlflow-summary-v1", "exported": datetime.now(timezone.utc).isoformat(timespec="seconds"), "mlflow": mlflow.__version__,
            "experiments": [{"name": name, "runs": [
                {"run_id": identifiers[index], **{key: row[key] for key in ("name", "origin", "stage", "metrics", "evidence", "evidence_sha256")}}
                for index, row in enumerate(rows) if row["experiment"] == name]} for name in history.EXPERIMENTS],
            "models": list(models.values())}
    (storage / "summary.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data


def import_all(storage=STORAGE):
    client, rows = connect(storage), history.runs()
    logged = [log(row) for row in rows]
    for row, (identifier, _) in zip(rows, logged, strict=True):
        if row["model"]:
            register(client, row, identifier)
    mark_current({identifier for identifier, _ in logged})
    export(rows, [identifier for identifier, _ in logged], storage)
    return {"runs": len(rows), "added": sum(new for _, new in logged)}
