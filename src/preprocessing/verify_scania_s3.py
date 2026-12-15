"""Read-only S3 acceptance against an out-of-band manifest digest and S0/S2 evidence."""
import argparse
import json
import re
import sys
from pathlib import Path

import scania_s3 as s

OUTPUTS = {
    "train_observed_index.csv", "validation_observed_index.csv",
    "preparation_report.json", "scania_cutoff_audit.json", "scania_horizon48_audit.json",
    "training/train_original_observation_manifest.csv", "training/manifest_report.json",
    "scania_trainfit_sensor_profile.json", "scania_sensor_quality_review.json",
    "scania_model_input_contract.json", "development_acceptance_report.json",
}


def compare_profile(review):
    # Published precision in scania-sensor-quality-results-2026-11-21.md.
    extremes = [
        ("459_19", 194.093, 11765.14630555554), ("397_17", 187.632, 1160854),
        ("167_0", 178.421, 7526574), ("459_18", 171.701, 3875.877027777771),
        ("459_17", 169.013, 34295.04497222172), ("309_0", 161.615, 11174358),
        ("291_10", 148.910, 196706309), ("291_2", 148.910, 11727372293),
    ]
    head = review["top_15_descriptive_extreme_distance_candidates"][:8]
    s.require([(r["source_feature"], r["max_distance_from_mean_in_profile_std"],
                r["maximum_original_observed_value"]) for r in head] == extremes
              and all(r["minimum_original_observed_value"] == 0 for r in head),
              "Historical extreme summary")
    expected = {f"291_{i}": 6211 for i in range(11)}
    expected.update({f"459_{i}": 5292 for i in (0, 1, 10, 11)})
    s.require({r["source_feature"]: r["original_missing_count"]
               for r in review["top_15_original_missing_sensor_features"]} == expected,
              "Historical missing counts")


def check_files(folder, digest):
    s.regular(folder)
    # Fail on unexpected names without opening their contents.
    top = {name.split("/")[0] for name in OUTPUTS}
    s.require({p.name for p in folder.iterdir()} == top | {"recovery_manifest.json"},
              "Unexpected run contents")
    training = folder / "training"
    s.regular(training)
    s.require({"training/" + p.name for p in training.iterdir()} ==
              {name for name in OUTPUTS if name.startswith("training/")}, "Training contents")
    path = folder / "recovery_manifest.json"
    s.regular(path)
    s.require(s.index.sha256_file(path) == digest, "Recovery manifest hash")
    record = json.loads(path.read_bytes())
    s.require(record["utc"] == folder.name and record["version"] == "scania-s3-v1",
              "Recovery identity")
    s.require(set(record["outputs"]) == OUTPUTS, "Unexpected file list")
    for name in sorted(OUTPUTS):
        item = folder / name
        s.regular(item)
        s.require(record["outputs"][name] == dict(bytes=item.stat().st_size,
                  sha256=s.index.sha256_file(item)), name)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stamp")
    parser.add_argument("digest")
    args = parser.parse_args()
    s.require(re.fullmatch(r"[0-9]{8}T[0-9]{12}Z", args.stamp), "Invalid UTC run name")
    folder = s.DATA / "processed/scania_s3_v1" / args.stamp
    s.regular(folder)
    sys.addaudithook(s.guard(folder))
    record = check_files(folder, args.digest)
    modules = (s, s.index, s.cut, s.horizon, s.manifest, s.stats, s.quality, s.contract)
    code = [Path(m.__file__).resolve() for m in modules]
    s.require(record["code"] == {p.relative_to(s.ROOT).as_posix():
              s.index.sha256_file(p) for p in code}, "Code bytes changed")
    s.require(record["pins"] == {k.relative_to(s.ROOT).as_posix(): v
              for k, v in s.PINS.items()}, "Reference hashes")
    s.require(s.authenticate()[1] == record["sources"], "Development sources")
    profile = folder / "scania_trainfit_sensor_profile.json"
    review = folder / "scania_sensor_quality_review.json"
    diagnostic = json.loads(review.read_bytes())
    s.require(s.quality.review(profile) == diagnostic, "Diagnostic drift")
    compare_profile(diagnostic)
    rebuilt = s.contract.build(folder / "training/manifest_report.json", profile, review)
    actual = json.loads((folder / "scania_model_input_contract.json").read_bytes())
    rebuilt.update(value_type="finite numeric or missing", missing="blank CSV field, native missing",
                   availability="current operational row only", scope="S3 internal binary 48")
    s.require(actual == rebuilt, "Contract drift")
    with s.source("train_operational_readouts.csv").open(encoding="utf-8-sig") as stream:
        columns = next(s.csv.reader(stream))
    s.validate_schema(actual["source_sensor_column_names_in_original_order"], columns[2:])
    report = json.loads((folder / "development_acceptance_report.json").read_bytes())
    s.require(report["official"] == "BLOCKED_TASK_TARGET_MISMATCH"
              and report["test"] == "locked"
              and report["status"] == "S3_INTERNAL_BINARY_48_VERIFIED", "Scope")
    print("Verified 11 outputs, manifest, code, sources, historical summaries and contract.")


if __name__ == "__main__":
    main()
