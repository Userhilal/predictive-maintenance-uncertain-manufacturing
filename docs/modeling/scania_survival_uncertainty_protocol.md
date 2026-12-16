# SCANIA — Internal-holdout calibration and bootstrap diagnostics

**Status:** implementation added; local execution and result review pending.

## Purpose

This follow-up evaluates the already-fitted terminal-landmark SCANIA survival models.
It does not retrain them and does not change any original source file.

It produces:
- vehicle-level percentile bootstrap intervals for Harrell's C-index and integrated IPCW Brier score;
- paired Cox-versus-Weibull bootstrap differences using the same resampled vehicles in each replicate;
- IPCW calibration-in-the-large and grouped calibration diagnostics at three supported horizons, with conditional bootstrap intervals for each calibration gap;
- a cleaned horizon grid rounded to eight decimal places to remove duplicate floating-point representations.

## Exact scope

- Uses the existing train_fit partition to estimate the censoring distribution.
- Resamples vehicles with replacement from the existing internal_holdout partition.
- Applies the exact same resampled vehicle indices to Cox PH and Weibull AFT for paired metric and calibration-in-the-large comparisons.
- Defines calibration quantile bins once from the full internal holdout predictions, then holds those assignments fixed during bootstrap; bin intervals are conditional on those assignments.
- Keeps fitted model parameters fixed during bootstrap.
- Uses only the existing local training artifact survival_parameters.npz and the original authenticated training data.
- Revalidates the source hashes and the code/artifact hashes recorded by the original training report.
- Does not open official validation/test files, write source data, create synthetic observations, or upload raw data.

## Interpretation

The bootstrap intervals quantify **internal-holdout sampling variability conditional on the fitted models and fixed train-fit censoring distribution**. Paired differences compare Cox PH and Weibull AFT on the same resampled vehicles. Calibration-bin intervals additionally condition on the quantile-bin assignments defined from the full internal holdout. These analyses do not quantify the uncertainty from retraining the full modeling pipeline.

The calibration output is diagnostic only. It compares weighted predicted survival with IPCW-observed survival. It does not fit or apply a recalibration transform, and it does not establish calibrated individual prediction intervals.

The endpoint remains time to first recorded Component X repair or right-censoring. It is not a verified physical breakdown time, so the work must not be described as validated physical RUL.

## Run

From the repository root with the existing Python 3.11.9 environment:

```powershell
uv run --locked --python 3.11.9 --group dev python -m src.prediction.scania.survival_uncertainty_audit
```

Optional faster smoke run:

```powershell
uv run --locked --python 3.11.9 --group dev python -m src.prediction.scania.survival_uncertainty_audit --bootstrap-replicates 50
```

The default is 500 bootstrap replicates. The script selects the latest complete local run under data/processed/scania_rul_v1, unless --run-dir is supplied.

## Output

The script writes:

data/processed/scania_rul_v1/<training-run-id>/survival_uncertainty_report.json

The report is local and must remain outside Git because it is derived from the owner's local source data and fitted model artifact.

## Acceptance gates

1. The local command completes without hash mismatch.
2. The test suite confirms the optimized concordance implementation matches the project's reference implementation, the precomputed IPCW Brier calculation, and the fixed-bin bootstrap behavior.
3. The user reviews paired Cox-versus-Weibull differences and the bootstrap intervals for calibration-in-the-large and each fixed calibration bin.
4. No calibrated interval, physical RUL, official test performance, or industrial readiness claim is made without further evidence.
