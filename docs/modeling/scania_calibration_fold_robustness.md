# SCANIA — Repeated cross-fit calibration robustness

**Status:** IMPLEMENTED; PUBLIC CI PASSED ON UBUNTU AND WINDOWS; OWNER-LOCAL RUN PENDING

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
