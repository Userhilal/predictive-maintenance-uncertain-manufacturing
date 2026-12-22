# SCANIA — Repeated cross-fit calibration robustness

**Status:** OWNER-LOCAL 5×5 AUDIT COMPLETED; SCIENTIFIC REVIEW PENDING; OFFICIAL TEST UNOPENED

## 1. Purpose

The paired power-calibration audit used one deterministic five-fold split. Its bootstrap intervals are conditional on those fixed out-of-fold (OOF) predictions. This follow-up measures how much the calibration comparison changes when the vehicle-level fold assignment changes.

It repeats the existing five-fold StratifiedKFold cross-fitting with deterministic seeds while keeping the fitted Cox PH and Weibull AFT base models frozen.

## 2. Design

- Default: 5 repeats × 5 folds, with seeds 20261216 through 20261220.
- Each repeat produces one OOF prediction per validation vehicle.
- Intercept-only and positive-power calibrators are fitted only on each repeat's training folds and evaluated on its held-out fold.
- The exact same validation cohort, class labels, source hashes, frozen base-model artifacts, and train-fit preprocessing are reused.
- Summaries report mean, median, minimum, maximum and standard deviation across repeats, plus the sign counts of paired deltas.
- Fold-level alpha/beta values, optimizer failures and boundary hits are aggregated across all repeated folds.
- Cox PH versus Weibull AFT is compared within each repeat after power sensitivity.

A negative power-minus-intercept delta favours power sensitivity. A positive Cox-minus-Weibull delta favours Weibull AFT because the reported quantities are losses or absolute event-rate gaps.

Across-repeat summaries describe sensitivity to the chosen fold assignments. They are not confidence intervals, p-values, or independent validation cohorts.

## 3. Safeguards

- Base Cox PH and Weibull AFT parameters remain frozen.
- No training or validation source rows are modified.
- No synthetic observations are created.
- The official test partition is not opened.
- Vehicle-level OOF predictions remain in memory and are not serialized.
- Only aggregate repeat metrics and fold parameter summaries are written under Git-ignored `data/processed/`.
- The report records partial/blocked repeats rather than silently dropping failed folds.

This experiment still holds the validation class prevalence fixed. It does not estimate prevalence uncertainty or base-model refit uncertainty. Classes 1 and 2 remain rare, and the validation landmark-selection shift remains present.

## 4. Run locally

From the repository root with Python 3.11.9:

    uv run --locked --python 3.11.9 --group dev python -m py_compile src/prediction/scania/calibration_fold_robustness.py
    uv run --locked --python 3.11.9 --group dev python -m pytest -q tests/prediction/test_scania_calibration_fold_robustness.py
    uv run --locked --python 3.11.9 --group dev python -m src.prediction.scania.calibration_fold_robustness

Default inputs are the existing owner-local version-2 SCANIA data, latest validation schema audit, and frozen training artifact. No new data download is required.

The aggregate report is written to:

    data/processed/scania_calibration_fold_robustness_v1/<UTC-run-id>/calibration_fold_robustness_report.json

The default run is 5 repeats × 5 folds. It is expected to take longer than the single-split audit because the calibrators are refitted within each fold, but it does not refit either base survival model.

Share only the aggregate JSON report for review; do not share raw rows or vehicle-level predictions.

## 5. Review gates

1. Public SCANIA verification passes on Ubuntu and Windows.
2. The owner-local run completes all requested repeats for both models, or explicitly reports blocked/failed repeats.
3. Review repeat-to-repeat variation in interval NLL, multiclass Brier, boundary losses and absolute event-rate gaps.
4. Review alpha/beta stability across all repeated folds, including any boundary hits or optimizer failures.
5. Check whether the power-versus-intercept direction remains consistent across repeats for both models.
6. Check whether the Cox-versus-Weibull comparison remains consistent across repeats; do not declare a winner from sign counts alone.
7. Keep the official test partition unopened until the calibration procedure is frozen and collaborator review is complete.
8. Make no physical RUL, exact failure-time, arbitrary-horizon, or industrial-readiness claim without corresponding evidence.


## 6. Owner-local repeated cross-fit evidence — 2026-12-16

The owner executed the complete real-data 5-repeat × 5-fold audit on branch `feat/scania-calibration-fold-robustness`.
The original local JSON remains under the Git-ignored path
`data/processed/scania_calibration_fold_robustness_v1/20261216T104146346739Z/calibration_fold_robustness_report.json`.

- Targeted Python tests: **6 passed**; Python compilation passed.
- Report status: `REPEATED_CROSSFIT_ROBUSTNESS_COMPLETED_PENDING_REVIEW`.
- 5,046 validation vehicles, with class counts 4,910 / 16 / 14 / 30 / 76.
- Seeds 20261216–20261220, each producing a 5-fold, stratified vehicle-level OOF audit.
- **Cox PH and Weibull AFT each completed 25/25 power-calibration folds**, with zero optimizer failures and zero boundary hits.
- Source and model hashes were verified; train-fit preprocessing was reused without validation refitting.
- Neither the frozen base models nor original source data were changed; no synthetic observations were generated and the official test remained unopened.
- Reported runtime: 108.123 seconds.

### Cross-fitted mean losses over the five fold assignments

All metrics are losses (lower is better).

| Candidate | Mean interval NLL | Mean multiclass Brier |
|---|---:|---:|
| Cox PH — intercept-only | 0.262546 | 0.055634 |
| Cox PH — power | **0.156562** | **0.053484** |
| Weibull AFT — intercept-only | 0.349295 | 0.056056 |
| Weibull AFT — power | **0.153351** | **0.052952** |

The power-minus-intercept deltas were negative in all five repeats for both
models:

| Model | Mean delta NLL (range across repeats) | Mean delta Brier (range across repeats) |
|---|---|---|
| Cox PH | -0.105984 (-0.109120 to -0.104395) | -0.002151 (-0.002600 to -0.001946) |
| Weibull AFT | -0.195944 (-0.203155 to -0.190579) | -0.003104 (-0.003575 to -0.002796) |

### Between-model comparison after power calibration

Positive deltas below mean higher Cox PH loss (thus lower Weibull AFT loss):

| Metric | Cox-minus-Weibull mean delta | Observed range | Direction in repeats |
|---|---:|---:|---|
| Interval NLL | +0.003211 | +0.003157 to +0.003313 | 5/5 favour Weibull |
| Multiclass Brier | +0.000532 | +0.000499 to +0.000555 | 5/5 favour Weibull |

At the boundary level, binary Brier and binary log-loss point estimates favoured
Weibull AFT in all five repeated assignments at 6, 12, 24 and 48 anonymized
time-step units. The absolute event-rate-gap point estimates instead favoured
Cox PH at horizon 24 and Weibull AFT at 6, 12 and 48. These repeated-seed
ranges are **not confidence intervals or significance tests**.

### Fold parameter stability

| Model | Alpha range (median) | Beta range (median) | Successful power fits |
|---|---|---|---:|
| Cox PH | -3.770763 to -3.737159 (-3.760089) | 0.429617 to 0.487619 (0.441972) | 25/25 |
| Weibull AFT | -3.846064 to -3.818272 (-3.838300) | 0.338899 to 0.382082 (0.351990) | 25/25 |

### Scientific interpretation and remaining gate

The repeated-fold evidence supports **better internal validation performance
of power calibration than intercept-only** for both frozen models. Weibull AFT
has slightly lower aggregate losses across all five fold assignments, but this
does not by itself establish a universally superior model or deployment readiness.

The 5 repeats reuse the same validation cohort and the same class prevalence:
they measure fold-assignment sensitivity, **not independent validation samples**.
The cohort is highly imbalanced, and the random validation-landmark sampling
differs from the model's terminal training landmarks.

**Decision:** keep model/calibrator selection pending collaborator scientific
review, explicit acceptance criteria, and an assessment of the landmark
sampling shift and rare-class prevalence sensitivity. Freeze the selected
calibration only after those steps. **Do not open the official test partition
or merge the stacked PRs as a consequence of this audit alone.**
