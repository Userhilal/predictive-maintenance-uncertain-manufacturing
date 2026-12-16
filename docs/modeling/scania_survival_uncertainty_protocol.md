# SCANIA — Internal-holdout calibration and bootstrap diagnostics

**Status:** `OWNER-LOCAL 500-REPLICATE RUN COMPLETED; CALIBRATION REVIEWED; RECALIBRATION AND INDEPENDENT VALIDATION PENDING`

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
- Uses only the existing local training artifact `survival_parameters.npz` and the original authenticated training data.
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

The default is 500 bootstrap replicates. The script selects the latest complete local run under `data/processed/scania_rul_v1`, unless `--run-dir` is supplied.

## Output

The script writes:

`data/processed/scania_rul_v1/<training-run-id>/survival_uncertainty_report.json`

The JSON report is local and must remain outside Git because it is derived from the owner's local source data and fitted model artifact. The human-reviewed aggregate interpretation below is recorded here; the local JSON, raw observations and fitted model binaries are not committed.

## Owner-local 500-replicate execution and calibration review — 2026-12-16

The owner executed the audit against training run `20261215T234934677787Z` with 500 vehicle-level bootstrap replicates and seed `20261216`. The supplied console output reports 500 valid replicates for every overall calibration summary and every calibration-bin interval at the three selected horizons. The report status remains `INTERNAL_HOLDOUT_DIAGNOSTICS_COMPLETED_PENDING_REVIEW`; this is an internal diagnostic, not an independent validation result.

The reviewed local JSON was saved as:

`data/processed/scania_rul_v1/20261215T234934677787Z/survival_uncertainty_report_paired_500rep.json`

The owner verified that this file is not tracked by Git and is covered by the repository's `data/processed/` ignore rule. Its local size was 38,765 bytes. The JSON itself is intentionally not included in the repository.

### Calibration-in-the-large

The gap is defined as:

`IPCW-weighted predicted survival − IPCW-weighted observed survival`.

A negative gap indicates average underprediction of survival; a positive gap indicates average overprediction. The 95% intervals below are percentile bootstrap intervals conditional on the fitted models and fixed train-fit censoring distribution.

| Model | Horizon | Calibration gap | 95% bootstrap CI | IPCW weighted absolute bin error |
|---|---:|---:|---:|---:|
| Cox PH | 0.2 | -0.000314 | [-0.002436, 0.002198] | 0.001664 |
| Cox PH | 2.2 | -0.010862 | [-0.018169, -0.003319] | 0.010862 |
| Cox PH | 6.0 | -0.019168 | [-0.033532, -0.004178] | 0.028663 |
| Weibull AFT | 0.2 | -0.005891 | [-0.008020, -0.003387] | 0.005891 |
| Weibull AFT | 2.2 | +0.001907 | [-0.005479, 0.009447] | 0.011069 |
| Weibull AFT | 6.0 | +0.021527 | [0.006602, 0.036193] | 0.034810 |

The weighted absolute bin error is the IPCW-weighted mean of the absolute calibration gap within the fixed prediction bins. It is not the absolute value of the overall calibration-in-the-large gap. A difference between these quantities indicates that positive and negative bin deviations can partly cancel in the overall mean.

Descriptive interpretation:
- At horizon 0.2, Cox PH has the smaller overall gap; its interval includes zero. Weibull AFT underpredicts survival on average at this horizon.
- At horizon 2.2, Weibull AFT has a small overall gap whose interval includes zero, but its weighted absolute bin error is larger than that overall gap. The near-zero overall mean therefore does not imply uniformly good calibration across prediction levels.
- At horizon 6.0, Cox PH underpredicts survival on average and Weibull AFT overpredicts it on average. Both have non-zero overall gaps by their pointwise bootstrap intervals, and both have their largest weighted absolute bin error among the three reviewed horizons.
- These are horizon-specific diagnostics. They do not establish one model as the overall winner.

### Fixed-bin bootstrap diagnostics

The following counts summarize which of the five bin-level 95% percentile intervals at each model/horizon exclude zero:

| Model | Horizon | Bins whose intervals exclude zero | Descriptive pattern |
|---|---:|---|---|
| Cox PH | 0.2 | None (0/5) | No bin interval excludes zero |
| Cox PH | 2.2 | 2 and 3 (2/5) | Negative gaps in middle prediction bins |
| Cox PH | 6.0 | 3 (1/5) | Strong negative gap in bin 3 |
| Weibull AFT | 0.2 | 2, 3 and 5 (3/5) | Negative gaps across several bins |
| Weibull AFT | 2.2 | 1 and 3 (2/5) | Positive gap in bin 1; negative gap in bin 3 |
| Weibull AFT | 6.0 | 1 and 2 (2/5) | Positive gaps in the lower prediction bins |

These are 30 unadjusted, pointwise bin intervals. No multiplicity correction was applied. They are exploratory localization diagnostics, not 30 independent confirmatory hypothesis tests. The bin assignments are fixed from the full internal-holdout predictions; the intervals are conditional on those assignments and do not include uncertainty from re-estimating bin boundaries.

### Review conclusion

The internal-holdout evidence does **not** support selecting Cox PH or Weibull AFT as a universal winner. Their relative calibration depends on the horizon, and the grouped diagnostics reveal deviations that are hidden by some overall averages. No recalibration transform has been fitted or applied. No model parameters, source data, official validation data or official test data were changed or opened for this review.

## Next acceptance gate: establish whether survival recalibration is possible

Before implementing a recalibration transform, the official validation target schema and endpoint semantics must be inspected without opening the official test partition.

A survival recalibration experiment is allowed only if the official validation data provide, for the same eligible vehicle unit:
- a valid time-to-recorded-repair or right-censoring duration from a documented landmark;
- an event indicator distinguishing recorded repair from right-censoring;
- a defensible vehicle-level join to the corresponding validation readouts;
- sufficient event and censoring support at each proposed calibration horizon.

A binary label alone is not a time-to-event outcome and is insufficient for survival recalibration. If the validation files do not provide the required duration/event information, recalibration on that partition is blocked; do not infer missing event times or convert anonymized time steps to physical time.

If the schema and provenance pass review, use the official validation partition only to fit and freeze a prespecified calibration mapping. Do not fit that mapping on the already-used internal holdout. Preserve the official test partition as an untouched final evaluation set, and do not open it until the calibration method and model-selection rules are frozen. Check that recalibrated survival predictions remain within [0, 1] and non-increasing across time; horizon-wise mappings that violate survival-curve coherence must not be accepted.

## Acceptance gates

1. The local command completes without hash mismatch.
2. The test suite confirms the optimized concordance implementation matches the project's reference implementation, the precomputed IPCW Brier calculation, and the fixed-bin bootstrap behavior.
3. The owner-local 500-replicate audit completes with 500 valid replicates for the reviewed overall and bin-level calibration summaries.
4. Calibration-in-the-large and fixed-bin results are reviewed with their conditional bootstrap scope and the unadjusted multiple-bin comparison limitation stated explicitly.
5. Official validation target semantics and vehicle-level alignment are inspected before any survival recalibration is attempted.
6. No recalibration, calibrated individual prediction interval, physical RUL, official test performance, or industrial readiness claim is made without the corresponding evidence.
