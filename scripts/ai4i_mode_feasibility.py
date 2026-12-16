"""Count authentic native failure flags using only qualified Train/Validation memberships."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from src.rag.cli import _ignored_output
from src.rag.ingest import sha256_file

ROOT = Path(__file__).resolve().parents[1] / "data/processed"
INDEX = ROOT / "five_mode_image_annotation/original_ai4i_9973_eligible_five_mode_source_index.csv"
INDEX_SHA = "793b467d20d7d492f67cc6ff9e156cbe32cc3b133826d86da4d1b3ca14a4d32f"
SPLITS = {"train": (6981, "60edbf92db41e72350e32556f6f9aa12abb938042a33f73e637241eccc78c0ae"),
          "validation": (1497, "2bdc69873d9f81e9cc88ccaf737204fae16a8c277c09c52eb3bda80fc06149b8")}
MODES = ("TWF", "HDF", "PWF", "OSF", "RNF")


def report():
    if sha256_file(INDEX) != INDEX_SHA:
        raise ValueError("The original qualified mode index fingerprint differs.")
    eligible = {}
    for split, (count, pin) in SPLITS.items():
        path = ROOT / "stage5_eligible_splits" / f"ai4i_{split}_eligible_udi_assignments.csv"
        if sha256_file(path) != pin:
            raise ValueError(f"Original qualified {split} membership fingerprint differs.")
        with path.open(newline="", encoding="utf-8-sig") as stream:
            for row in csv.DictReader(stream):
                if row["UDI"] in eligible:
                    raise ValueError("Duplicate original AI4I UDI.")
                eligible[row["UDI"]] = (split, row["original_machine_failure"])
        if sum(value[0] == split for value in eligible.values()) != count:
            raise ValueError("Original qualified partition size differs.")
    counts = {split: Counter(dict.fromkeys((*MODES, "multi_flag", "binary_flag_disagreement"), 0))
              for split in SPLITS}
    with INDEX.open(newline="", encoding="utf-8-sig") as stream:
        columns = next(csv.reader([next(stream)]))
        for line in stream:
            original_udi = line.partition(",")[0]
            if original_udi not in eligible:
                continue
            split, binary = eligible.pop(original_udi)
            row = dict(zip(columns, next(csv.reader([line])), strict=True))
            if row["original_stage5_split"] != split or row["original_machine_failure_label_not_a_predictor"] != binary:
                raise ValueError("Original mode index and authorized partition disagree.")
            flags = [int(row[f"source_{mode}_label_not_a_predictor"]) for mode in MODES]
            if not set(flags) <= {0, 1}:
                raise ValueError("Mode targets must be original binary flags.")
            counts[split].update(dict(zip(MODES, flags, strict=True)))
            counts[split]["multi_flag"] += sum(flags) > 1
            counts[split]["binary_flag_disagreement"] += bool(sum(flags)) != bool(int(binary))
    if eligible:
        raise ValueError("A qualifying Train or Validation UDI is missing.")
    return {"status": "DESCRIPTIVE_FEASIBILITY_ONLY", "index_sha256": INDEX_SHA, "counts": counts,
            "split_sizes": {name: value[0] for name, value in SPLITS.items()},
            "protected_test_partition_opened": False, "trained": False, "source": "Original Mendeley AI4I 2020"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    _ignored_output(args.report)
    result = report()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2)
    print(json.dumps(result["counts"]))
