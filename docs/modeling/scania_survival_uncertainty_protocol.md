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

## Next acceptance gate: interval-censored validation review

The public SCANIA data descriptor describes the official validation set as a randomly truncated operational history plus one `class_label` per vehicle. The validation operational file contains 196,227 readouts from 5,046 vehicles (107 columns); each vehicle's supplied history stops at a randomly selected readout. The validation labels encode the time window from that last readout to the recorded failure:

| `class_label` | Time-to-failure interval | Published count |
|---:|---|---:|
| 0 | greater than 48 time-step units | 4,910 |
| 1 | 24 to 48 | 16 |
| 2 | 12 to 24 | 14 |
| 3 | 6 to 12 | 30 |
| 4 | 0 to 6 | 76 |

Source: Kharazian et al., *Scania component X dataset: A real-world multivariate time series dataset for predictive maintenance*, Scientific Data 12 (2025), DOI [10.1038/s41597-025-04802-6](https://doi.org/10.1038/s41597-025-04802-6), section 3.2. The Researchdata catalogue lists the three version-2 validation files: `validation_labels.csv`, `validation_operational_readouts.csv` and `validation_specifications.csv`.

These labels are **coarsened / interval-censored time-to-failure information**, not exact event durations and not a conventional right-censored `(duration, event)` pair. They can support binary survival-status checks at the four published interval boundaries, but cannot validate a continuous exact-time survival curve:

| Boundary horizon | Event by horizon | Known event-free by horizon |
|---:|---|---|
| 6 | class 4 | classes 0–3 |
| 12 | classes 3–4 | classes 0–2 |
| 24 | classes 2–4 | classes 0–1 |
| 48 | classes 1–4 | class 0 |

At these boundaries the interval label determines the binary status, so IPCW is not required for that derived binary outcome. This does **not** turn the labels into exact TTE observations. It also does not justify extrapolating calibration to arbitrary horizons.

Before any use, a local, read-only schema audit must verify:
- the validation CSVs match the owner's recorded SHA-256 checksums;
- `validation_labels.csv` contains both an explicit vehicle identifier and `class_label`;
- identifiers are unique and align exactly with vehicles in `validation_operational_readouts.csv`;
- class values and counts agree with the published five-class definition;
- the last available validation readout per vehicle is used as the model landmark, with the same 105 sensor columns and preprocessing fitted on `train_fit` only.

Do not join labels to vehicles by row order if an explicit identifier is absent. If the file has no defensible vehicle key, validation calibration is blocked until the source's alignment contract is established. The owner subsequently completed the local read-only schema audit on 2026-12-16. It confirmed the three validation source hashes, 196,227 operational readouts, 5,046 unique vehicles, the ordered 105-sensor contract, explicit and unique label vehicle IDs, exact vehicle-ID set alignment, and the published class counts (4,910 / 16 / 14 / 30 / 76). The seven targeted schema-audit tests passed. The official test partition remained unopened. The audit report remains local under `data/processed/scania_validation_schema_audit_v1/20261216T005121914234Z/`; its raw files and JSON are not committed.

If the schema and provenance checks pass, a candidate recalibration method is a monotone cumulative-hazard transformation:

`H^*(t\mid x)=\exp(\alpha) H(t\mid x)^\beta,\quad \beta>0,\quad S^*(t\mid x)=\exp(-H^*(t\mid x))`.

The transformation preserves a non-increasing survival curve when the original cumulative hazard is non-decreasing. Fit it by interval-censored likelihood using the five class probabilities:
- class 4: `1 - S*(6)`;
- class 3: `S*(6) - S*(12)`;
- class 2: `S*(12) - S*(24)`;
- class 1: `S*(24) - S*(48)`;
- class 0: `S*(48)`.

Because classes 1 and 2 are rare in the published validation distribution, an intercept-only version (`beta = 1`) should be the primary low-complexity candidate; fitting a free slope is a sensitivity analysis and must be checked for instability. Use prespecified vehicle-level stratified cross-fitting to obtain out-of-fold validation diagnostics. Do not report the fit-set calibration as independent performance. If the method is accepted and frozen, fit the final calibration mapping on all eligible validation vehicles, then reserve the official test partition for a single untouched final evaluation. The test partition remains unopened in this work.

The training endpoint is time to first recorded Component X repair or right-censoring, while the validation classes are published as windows before failure. The dataset paper says repaired/replaced components are treated as failed, but the owner must still verify the local version-2 files and the intended event semantics before treating these targets as interchangeable. Given the highly imbalanced validation classes, report class counts and uncertainty; do not imply precise calibration where the available event counts do not support it.

## Read-only validation schema audit implementation

A local-only, read-only schema audit is provided at `src/prediction/scania/validation_schema_audit.py`. It:
- verifies the owner's SHA-256 values for the three validation files;
- compares the validation operational sensor columns with the training operational header;
- checks validation readout vehicle IDs, time ordering and class-label values;
- requires an explicit `vehicle_id` in the labels and exact set alignment with validation readouts; it never joins by row order;
- derives only the class-implied event-by-horizon counts at 6, 12, 24 and 48 time-step units;
- verifies the validation specification file hash without reading its contents;
- never opens test files and never trains or recalibrates a model.

Run from the repository root with Python 3.11.9:

```powershell
uv run --locked --python 3.11.9 --group dev python -m src.prediction.scania.validation_schema_audit
```

The JSON output is written under the Git-ignored path `data/processed/scania_validation_schema_audit_v1/<UTC-run-id>/`. The audit can return `BLOCKED_NO_EXPLICIT_LABEL_VEHICLE_ID` if the label file has no explicit join key. This is intentional: matching row counts do not prove row-order alignment. A successful schema status is still pending semantic review and is not permission to fit a calibrator.

Targeted software tests:

```powershell
uv run --locked --python 3.11.9 --group dev python -m py_compile src/prediction/scania/validation_schema_audit.py
uv run --locked --python 3.11.9 --group dev python -m pytest -q tests/prediction/test_scania_validation_schema_audit.py
```

## Acceptance gates

1. The local command completes without hash mismatch.
2. The test suite confirms the optimized concordance implementation matches the project's reference implementation, the precomputed IPCW Brier calculation, and the fixed-bin bootstrap behavior.
3. The owner-local 500-replicate audit completes with 500 valid replicates for the reviewed overall and bin-level calibration summaries.
4. Calibration-in-the-large and fixed-bin results are reviewed with their conditional bootstrap scope and the unadjusted multiple-bin comparison limitation stated explicitly.
5. Official validation target semantics and vehicle-level alignment are inspected before any survival recalibration is attempted.
6. No recalibration, calibrated individual prediction interval, physical RUL, official test performance, or industrial readiness claim is made without the corresponding evidence.
