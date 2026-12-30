"""The complete acceptance, to run once the four model packages are restored.

    uv run --locked --python 3.11.9 --group dev --group plots python -m scripts.final_acceptance --vision-archive data/raw/industrial_fault_images.zip

It answers one question: does the whole project work here with the real, registered models? While one package is absent it says
so, runs nothing and writes nothing (exit code 2). Otherwise it runs, in this order:

1. the identity of each package, index and source file;
2. the test suites, where no test may be skipped for a missing model;
3. the 31 scenarios of scripts/run_acceptance.py, compared with the record made on the computer that trained the models;
4. the 17 steps of scripts/run_decision_acceptance.py, from the readings to the approved schedule;
5. the seven spaces of the application, through the Windows launcher.

The records go to a new folder under data/processed/acceptance/ by default. The verdict is COMPLETE only when every step passes. It describes the software: it is not
an industrial qualification, and it changes no scientific status. Nothing is trained, and no protected Test file is opened.
"""
import argparse
import json
import os
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from src import artifacts, registry

ROOT = registry.ROOT
FOLDER = ROOT / "data/processed/acceptance"
REFERENCE = ROOT / "docs/acceptance/platform_acceptance.json"
NEEDED = (*registry.models(), "manufacturing_documents", "scania_documents", "clip_vit_b32", "AI4I 2020", "Kaggle pictures")
ROOT_ENV = ("--group", "dev", "--group", "plots")
SUITES = {"Application et documents": (ROOT_ENV, "tests/integration", "tests/rag"),
          "Agent": (("--project", "agent_env", "--group", "dev"), "tests/agent"),
          "MLflow": (("--project", "mlops_env", "--group", "dev"), "tests/mlops")}
STATUSES = "Statuts scientifiques inchangés : G2 bloqué, RNF non pris en charge, Test SCANIA verrouillé, calibration non validée, vérité terrain des images non résolue."


def start(environment, *command):
    """One command in its own locked environment."""
    clean = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV" and not key.startswith(("GROQ_", "AGENT_"))}
    clean.setdefault("OPENBLAS_NUM_THREADS", "2")
    clean.setdefault("OMP_NUM_THREADS", "2")
    return subprocess.Popen(["uv", "run", "--locked", *environment, "--python", "3.11.9", "python", *command], cwd=ROOT, env=clean,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")


def suite(output, code):
    """Read a pytest summary. A test skipped for a missing model means that the acceptance is not complete."""
    counts = {name: int(number) for number, name in re.findall(r"(\d+) (passed|failed|skipped|errors?)\b", output.strip().splitlines()[-1] if output.strip() else "")}
    skipped = re.findall(r"^SKIPPED .*?: (.+)$", output, re.M)
    missing = [reason for reason in skipped if "installed locally" in reason or "built locally" in reason]
    return code == 0 and counts.get("passed", 0) > 0 and not missing, counts | {"skipped_for": sorted(set(skipped))}


def compare(new, reference):
    """The same scenarios must end the same way as on the computer that trained the models."""
    before = {row["id"]: row["status"] for row in reference["scenarios"]}
    after = {row["id"]: row["status"] for row in new["scenarios"]}
    changed = {key: [before.get(key), after.get(key)] for key in sorted(before.keys() | after.keys()) if before.get(key) != after.get(key)}
    same = new["models"] == reference["models"] and new["agreement_with_labels"] == reference["agreement_with_labels"]
    counts = {status: list(after.values()).count(status) for status in ("PASSED", "FAILED", "NOT_OBSERVED")}
    return not changed and same and not counts["FAILED"], {"counts": counts, "changed": changed, "same_measured_agreement": same}


def windows(report):
    """A check that only sends the reader to the scenarios above is covered by them. Any other block is a gap."""
    gaps = [row["check"] for row in report["checks"] if row["status"] == "BLOCKED" and not str(row["observed"]).startswith("Paquet présent")]
    return not report["counts"]["FAILED"] and not gaps, {"counts": report["counts"], "gaps": gaps}


def verdict(steps):
    return "COMPLETE" if steps and all(step["status"] == "PASSED" for step in steps) else "INCOMPLETE"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--vision-archive", type=Path, default=ROOT / "data/raw/industrial_fault_images.zip")
    parser.add_argument("--output", type=Path, help="nouveau dossier de preuves, qui doit être absent")
    args = parser.parse_args()
    rows = {row["name"]: row for row in artifacts.inventory(vision_archive=args.vision_archive)}
    absent = {name: rows[name]["detail"] for name in NEEDED if rows[name]["status"] != "VERIFIED"}
    if absent:
        print("EN ATTENTE. La recette complète ne peut pas commencer :")
        for name, detail in absent.items():
            print(f"   {name:24} {detail}")
        print("Restaurez les paquets avec scripts/restore_models.ps1. Rien n'a été validé et aucun fichier n'a été écrit.")
        raise SystemExit(2)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder = args.output or FOLDER / stamp
    try:
        folder.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        parser.error("le dossier de preuves existe déjà. Choisissez un nouveau dossier avec --output.")
    steps = []

    def record(name, passed, detail, started):
        steps.append({"step": name, "status": "PASSED" if passed else "FAILED", "seconds": round(time.perf_counter() - started), "result": detail})
        print(f"{steps[-1]['status']:8}{name}", flush=True)

    def scenario(name, environment, module, file, read):
        """Run one script and read the record it wrote. A script that stops without a record has failed."""
        began, target = time.perf_counter(), folder / file
        process = start(environment, "-m", module, "--vision-archive", str(args.vision_archive.resolve()), "--output", str(target))
        output = process.communicate()[0]
        target.with_suffix(".log").write_text(output, encoding="utf-8")
        if target.exists():
            passed, detail = read(json.loads(target.read_text(encoding="utf-8")))
            passed = passed and process.returncode == 0
        else:
            passed, detail = False, {"stopped": output[-1500:]}
        record(name, passed, detail, began)

    began = time.perf_counter()
    record("Identité des paquets et des sources", True, {name: rows[name]["detail"] for name in NEEDED}, began)
    for number, (name, (environment, *targets)) in enumerate(SUITES.items(), 1):
        began = time.perf_counter()
        process = start(environment, "-B", "-m", "pytest", "-q", "-rs", "-p", "no:cacheprovider", *targets)
        output = process.communicate()[0]
        log = folder / f"suite-{number}.log"
        log.write_text(output, encoding="utf-8")
        passed, detail = suite(output, process.returncode)
        record(f"Tests : {name}", passed, detail | {"log": log.name, "exit_code": process.returncode}, began)
    scenario("31 scénarios, comparés au poste de Hind", ROOT_ENV, "scripts.run_acceptance", "scenarios.json",
             lambda new: compare(new, json.loads(REFERENCE.read_text(encoding="utf-8"))))
    scenario("Parcours de décision, 17 étapes", ("--project", "agent_env"), "scripts.run_decision_acceptance", "decision.json",
             lambda new: (new["counts"]["PASSED"] == len(new["scenarios"]) == 17, new["counts"]))
    scenario("Sept espaces par le lanceur Windows", ("--project", "agent_env"), "scripts.validate_windows", "windows.json", windows)
    result = {"schema": "final-acceptance-v1", "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "verdict": verdict(steps),
              "models": {name: row["sha256"] for name, row in registry.models().items()}, "limits": STATUSES, "steps": steps}
    (folder / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"Preuves dans {folder}")
    print(result["verdict"], "\n" + STATUSES)
    raise SystemExit(result["verdict"] != "COMPLETE")


if __name__ == "__main__":
    main()
