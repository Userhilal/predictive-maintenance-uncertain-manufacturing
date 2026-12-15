"""G1 readiness. No holdout connector or recognized release exists in this revision."""
import argparse
from datetime import datetime, timezone
import json
import os
import subprocess
from pathlib import Path
import sys

import pandas as pd
from scipy.special import expit

from . import academic_freeze as f
from . import access_policy
from . import final_reports as reports
from .calibrate_random_forest import positive_scores
from .evaluate_uncertainty import protect_files
from .feature_contract import sha256_file

FREEZE = "8bc4976f4a7daf32de30c560304e3d79571dd2982dc04d2de2ae831026b3dd46"
MODEL = "d7e372f2855d79fafb069697aad9ec31ea4ae12ff8c0d29c6cb0e9f0810f0a0a"
PROTOCOL = "03402a94708fa4919476d0697ceb76ca32525dede2d9267d6bf1c496c21fc6ac"
POLICY = "9b4b30dd40abf084bd7ded167e4284a9c24f8f779c32066e3293b201b09836ab"
ROOT = f.x.cm.OUTPUT_ROOT
LEDGER = ROOT / ("single_run_" + f.VERSION)
# No CLI, file or environment variable can populate this registry.
# A separately approved release authority and access mechanism are required.
RELEASES = {}


def stamp():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def runner_hashes():
    return {name: sha256_file(Path(__file__).with_name(name))
            for name in ["evaluate_frozen_model.py", "final_metrics.py", "final_reports.py"]}


def preflight():
    files = [(f.OFFICIAL, FREEZE), (f.G, PROTOCOL),
             (f.x.B / "candidate.joblib", MODEL), (access_policy.POLICY_PATH, POLICY)]
    for file, digest in files:
        if file.is_symlink() or sha256_file(file) != digest:
            raise ValueError("Trust anchor mismatch: " + file.name)
    spec = f.manifest(*f.evidence())
    f.verify_bytes(f.OFFICIAL.read_bytes(), FREEZE, spec)
    return dict(candidate=f.VERSION, freeze=FREEZE, binary=MODEL, protocol=PROTOCOL,
                policy=POLICY, versions=spec["environment"], sources=spec["sources"],
                scripts=runner_hashes(), utc=stamp())


def validation_control():
    """Only archived, pinned Validation predictions. No binary deserialization."""
    info = preflight()
    source = f.x.B / "validation_uncertainty_scores.csv"
    info["input_sha256"] = sha256_file(source)
    df = pd.read_csv(source, converters={"sigmoid": float})
    if len(df) != 1497 or df.actual_failure.sum() != 50:
        raise ValueError("Validation control population")
    folder = ROOT / ("g1_control_" + info["utc"])
    folder.mkdir(exist_ok=False)
    result = reports.render(folder, reports.CONTROL, df.source_udi, df.actual_failure, df.sigmoid, info)
    if (result["counts"]["binary_matrix"] != [[1406, 41], [9, 41]]
            or result["counts"]["automatic_matrix"] != [[1291, 23], [0, 34]]
            or result["counts"]["pending"] != 149):
        raise ValueError("Archived control mismatch")
    print(folder, sha256_file(folder / "provenance.json"))
    return folder


def authorization(reference):
    """References are opaque identifiers. Never interpret user input as a path."""
    record = RELEASES.get(reference) if isinstance(reference, str) else None
    if (not record or not reference or record.get("reference") != reference
            or record.get("candidate") != f.VERSION or record.get("freeze") != FREEZE
            or record.get("protocol") != PROTOCOL or record.get("policy") != POLICY
            or not record.get("owner_authorization") or not record.get("formal_release")
            or not record.get("source_attestation") or not record.get("reviewed_commit")
            or record.get("scripts") != runner_hashes()):
        raise PermissionError("BLOCKED_PENDING_REQUIRED_APPROVAL")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=f.ROOT, text=True).strip()
    if (record["reviewed_commit"] != head or
            subprocess.check_output(["git", "status", "--porcelain"], cwd=f.ROOT)):
        raise PermissionError("Unreviewed checkout")
    return record


def protected_access(record):
    # Historical policy rejects this purpose. Never use the integrity-audit exception.
    access_policy.require_partition_access("test", purpose="final_evaluation")
    raise PermissionError("No released protected reader in G1")


def event(folder, state, **fields):
    """Append-only by exclusive file creation, independent of report completion."""
    with (folder / (state+".json")).open("x", encoding="utf8") as stream:
        json.dump(dict(utc=stamp(), state=state, **fields), stream, allow_nan=False, indent=2)
        stream.flush()
        os.fsync(stream.fileno())


def score(bundle, X, labels, identities):
    """In-memory interface. Caller must already have authenticated the source."""
    if (not X.index.is_unique or X.index.dtype.kind not in "iu" or not X.index.equals(labels.index)
            or not X.index.equals(pd.Index(identities)) or not len(labels)
            or not labels.isin([0, 1]).all()):
        raise ValueError("Unaligned evaluation inputs")
    contract = f.load_source_contract()["numeric_fitted_original_train_only"]
    flags = f.check_features(X, contract)
    raw = positive_scores(bundle["model"], X)
    return expit(f.COEFFICIENTS["coef"]*raw + f.COEFFICIENTS["intercept"]), flags.sum().to_dict()


def single_pass(reference):
    """Reserve before opening. No retry or lock reset, including on process failure."""
    folder = LEDGER
    record = authorization(reference)
    info = preflight()
    if folder.exists():
        raise FileExistsError("Prior reservation or attempted run")
    # Only a future authorized adapter could return an opener. G1 always refuses.
    opener = protected_access(record)
    folder.mkdir(exist_ok=False)
    stage = "BEFORE_ACCESS"
    try:
        event(folder, "01_reserved", release=record, evidence=info)
        bundle = f.x.cm.load_candidate(f.x.B, MODEL)
        event(folder, "02_open_intent")
        stage = "ACCESS_POSSIBLE"
        # The future adapter must invoke mark_open immediately upon successful open,
        # before parsing, and verify original hashes in the same pass.
        def mark_open():
            nonlocal stage
            stage = "AFTER_OPEN"
            event(folder, "03_opened")

        X, labels, ids, hashes = opener(mark_open)
        if (stage != "AFTER_OPEN" or not hashes or hashes != record["source_attestation"]
                or len(labels) != record["expected_rows"]
                or labels.sum() != record["expected_failures"]):
            raise ValueError("Unverified protected source")
        p, flags = score(bundle, X, labels, ids)
        event(folder, "04_scored", n=len(p))
        info.update(authorization=record, input_sha256=hashes, support_flags=flags)
        dest = folder / ("report_"+info["utc"])
        dest.mkdir(exist_ok=False)
        reports.render(dest, reports.FINAL, ids, labels, p, info)
        event(folder, "05_complete", report=dest.name, digest=sha256_file(dest/"provenance.json"))
    except BaseException as exc:
        event(folder, "failure", phase=stage, error=type(exc).__name__)
        raise


def final(reference=None):
    try:
        single_pass(reference)
    except Exception as exc:
        # No protected input or credentials in the refusal log.
        if not LEDGER.exists():
            log = ROOT / ("g1_refusal_"+stamp())
            log.mkdir(exist_ok=False)
            event(log, "denied", phase="BEFORE_ACCESS", error=type(exc).__name__)
        raise


if __name__ == "__main__":
    sys.addaudithook(protect_files)
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--validation-control", action="store_true")
    mode.add_argument("--final", action="store_true")
    parser.add_argument("--release-ref")
    args = parser.parse_args()
    if args.validation_control:
        validation_control()
    else:
        final(args.release_ref)
