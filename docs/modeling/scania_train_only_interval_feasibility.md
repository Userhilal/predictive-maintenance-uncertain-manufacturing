# SCANIA — Censor-aware TRAIN-only interval feasibility

**Scope: scientific feasibility, not a new accepted model.** This stacked
draft follows PR #92, whose owner-local real-data run completed successfully,
but found **0/4** Power-calibrated models beating the fold-fit no-feature
reference simultaneously on paired interval NLL and multiclass Brier.
Neither higher ROC/AP nor an exploratory top-5% workload justifies a freeze.

## A real issue to resolve before trying new models

The original SCANIA train endpoints are time to recorded Component X
repair/replacement proxy or right-censoring, from a real observed landmark.
Right-censoring **at or before horizon h is not a negative event label**.
This audit explicitly counts binary horizon targets that are known, and
complete five-class outcomes where the interval is known.

For each original training vehicle with remaining observed duration t:

- Recorded repair and t <= h: event by h = 1.
- t > h (recorded repair later OR still under observation): event-free by h = 0.
- Censored at or before h: UNKNOWN, never a known event-free case.

Only anonymized time-step horizons **6, 12, 24, 48** are supported.
The project's right-closed class convention is:
class 4 (0,6], 3 (6,12], 2 (12,24], 1 (24,48], 0 (48,infinity).
A vehicle censored at or before 48 has an unknown complete five-class label,
even if its earlier-horizon status is known.

**Crucial limitation:** excluding early-censored vehicles creates a
potentially selected sample. Complete-case NLL/Brier is not unbiased,
especially if censoring is informative. This audit calculates only coverage;
it does **not** fit or compare models, assume unbiased censoring, report
new scores, or use the official validation cohort again.

## Authenticated source and independent train-only split

The existing random-landmark original-row loader authenticates the original
SCANIA training readout CSV, train TTE CSV, row-by-row owner manifest,
source SHA-256 and the fixed vehicle-disjoint train partitions. Contract
counts are **23,550 original training vehicles**, **2,272 recorded repairs**,
with 18,869 train_fit and 4,681 internal_holdout vehicles. These are
pre-existing source-contract expectations, not newly observed output.
Seed 20261217 is frozen (no changing it to chase results).

No fabricated sensor records, no raw vehicle IDs/individual outcomes written,
no reading validation_labels.csv, test_labels.csv, or their related data.

## Owner-local command (Windows PowerShell)

Run from the repository root on branch
feat/scania-train-only-interval-feasibility:

    uv run --locked --python 3.11.9 --group dev python -m pytest -q tests/prediction/test_scania_train_only_interval_feasibility.py
    if ($LASTEXITCODE -ne 0) { throw "Train-only test failure" }
    uv run --locked --python 3.11.9 --group dev python -m src.prediction.scania.train_only_interval_feasibility
    if ($LASTEXITCODE -ne 0) { throw "Original SCANIA training audit failed" }

The only output is an aggregate JSON in the Git-ignored directory:

    data/processed/scania_train_only_interval_feasibility_v1/<UTC-run-id>/train_only_interval_feasibility_report.json

It includes partition and horizon counts, original training hashes and
explicit no-test/no-model flags. Keep real data and generated reports local.

## Next scientific modeling gate

Review the resulting **train_fit versus internal_holdout** count and
censoring profiles, then design one predeclared, censor-aware **train-only**
candidate-learning comparison with fit-only preprocessing, justified
censoring correction (e.g. IPCW and positivity diagnostics), a train-only
no-feature benchmark and honest paired uncertainty. Do not optimize
against repeatedly inspected official validation; do not freeze a
calibrator or open the official test. Physical remaining useful life
is not established by these anonymized repair-proxy labels.

Data-free software unit tests use abstract arrays only to verify edge-case
handling. They are not SCANIA data or reported experimental evidence.
