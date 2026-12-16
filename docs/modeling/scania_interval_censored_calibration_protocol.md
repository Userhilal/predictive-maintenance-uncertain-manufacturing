# SCANIA — Interval-censored survival recalibration protocol

**Status:** `PAIRED COX-PH VS WEIBULL-AFT INTERVAL COMPARISON IMPLEMENTED; SCANIA PUBLIC CI PASSED ON UBUNTU AND WINDOWS (104 TESTS EACH); OWNER-LOCAL CALIBRATION RUN PENDING`

## 1. Objective

Evaluate whether the already-fitted SCANIA terminal-landmark Cox PH and Weibull AFT survival models can be recalibrated to the official version-2 validation labels. This is a calibration experiment only. It does not retrain the base survival models, modify source data, or open the official test partition.

The official validation labels describe a time-to-failure interval for the last supplied readout of each vehicle. They are not exact event durations and are not a conventional right-censored `(duration, event)` pair.

## 2. Owner-local validation schema audit — 2026-12-16

The owner ran `src/prediction/scania/validation_schema_audit.py` against the local version-2 files. The reported status was:

`INTERVAL_CENSORED_VALIDATION_SCHEMA_CONFIRMED_PENDING_SEMANTIC_REVIEW`

Verified results:
- The three validation source SHA-256 hashes matched the owner's audit.
- Validation operational readouts: 196,227 rows, 5,046 unique vehicles, 107 columns.
- The 105 sensor columns matched the training header in the same order.
- `validation_labels.csv` had an explicit `vehicle_id` and `class_label`; all 5,046 IDs were unique and exactly matched the operational vehicle-ID set.
- No positional join was used.
- No blank IDs, duplicate label IDs, invalid timestamps, or non-increasing per-vehicle time transitions were found.
- Published class counts matched exactly: class 0 = 4,910; class 1 = 16; class 2 = 14; class 3 = 30; class 4 = 76.
- The official test partition was not opened.
- The audit command compiled and its seven targeted tests passed.

Boundary event counts implied by the published intervals and the project's right-closed convention:

| Horizon (time-step units) | Failure by horizon | Known event-free |
|---:|---:|---:|
| 6 | 76 | 4,970 |
| 12 | 106 | 4,940 |
| 24 | 120 | 4,926 |
| 48 | 136 | 4,910 |

The local report was written under the Git-ignored directory:

`data/processed/scania_validation_schema_audit_v1/20261216T005121914234Z/validation_schema_audit.json`

The JSON, raw validation rows, and source data are not committed.

## 3. Target semantics and compatibility

The SCANIA dataset paper states that a Component X change or a component marked as repaired is treated as a failure. It describes:
- training `train_tte.csv` as repair time plus an indicator distinguishing recorded repair from right-censoring;
- validation labels as the time window from the last randomly selected validation readout to failure.

Reference: Kharazian et al., *SCANIA Component X dataset: a real-world multivariate time series dataset for predictive maintenance*, Scientific Data 12, 493 (2025), DOI [10.1038/s41597-025-04802-6](https://doi.org/10.1038/s41597-025-04802-6).

The event definition is therefore compatible at the documented Component X repair/failure level. There is, however, a material landmark-sampling difference:
- base models were fitted using each training vehicle's last actual readout;
- validation supplies a randomly selected as-of readout from each vehicle's history.

This is a deployment-sampling / covariate-distribution shift. The cross-fitted validation experiment measures performance under that shift; it does not remove the shift or prove arbitrary-time generalization.

The paper describes the interval windows but does not explicitly state whether each boundary is open or closed. The code follows the project's right-closed convention as an explicit assumption:
- class 4: `(0, 6]`;
- class 3: `(6, 12]`;
- class 2: `(12, 24]`;
- class 1: `(24, 48]`;
- class 0: `(48, infinity)`.

This assumption must remain visible in any report. No exact failure times are imputed.

## 4. Interval likelihood

Let (S(t\mid x)) be the base model's survival prediction from the vehicle's last supplied readout. The class probabilities are:

| Class | Interval | Likelihood contribution |
|---:|---|---|
| 0 | ((48,\infty)) | (S(48\mid x)) |
| 1 | ((24,48]) | (S(24\mid x)-S(48\mid x)) |
| 2 | ((12,24]) | (S(12\mid x)-S(24\mid x)) |
| 3 | ((6,12]) | (S(6\mid x)-S(12\mid x)) |
| 4 | ((0,6]) | (1-S(6\mid x)) |

No IPCW is needed for this interval-censored likelihood: each validation label directly identifies one interval or the right-tail status beyond 48. These are not exact durations. No calibration claim is made outside the four published boundaries.

## 5. Recalibration transform

The existing fitted cumulative hazard is transformed as:

[
H^*(t\mid x)=\exp(\alpha)\,H(t\mid x)^\beta,
\qquad \beta>0,
\qquad S^*(t\mid x)=\exp(-H^*(t\mid x)).
]

A positive (eta) preserves a non-decreasing cumulative hazard and a non-increasing survival curve.

- **Primary candidate:** intercept-only scaling, (eta=1).
- **Sensitivity analysis:** estimate both (alpha) and positive (eta).

The intercept-only form is preferred because classes 1 and 2 have only 16 and 14 vehicles. The free-slope fit is exploratory and its fold-specific parameters and boundary hits must be reviewed for instability.

A cumulative-hazard transformation is global calibration; it does not change the base model's individual risk ordering at a fixed horizon. It cannot repair arbitrary feature-effect misspecification or eliminate the landmark-sampling shift.

## 6. Validation design

The local script:
1. Requires a passing schema-audit report and rechecks all three validation file hashes.
2. Rechecks the original training source hashes, the saved training report, the saved model artifact, and the code/artifact hashes recorded by the training run.
3. Reads the last validation readout by maximum `time_step` and aligns labels strictly by `vehicle_id`.
4. Applies only the medians, means and scales saved from `train_fit`; no validation preprocessing is fitted.
5. Keeps Cox PH and Weibull AFT base-model parameters frozen.
6. Produces stratified five-fold vehicle-level out-of-fold calibration predictions.
7. Reports interval negative log-likelihood, multiclass Brier score, and binary Brier/log-loss plus event-rate gaps at horizons 6, 12, 24 and 48.
8. Uses paired, vehicle-level bootstrap resampling stratified by observed interval class for the calibrated-minus-uncalibrated OOF metric differences.

Bootstrap intervals are conditional on the observed class counts and the OOF predictions. They do not include base-model refit uncertainty, fold-assignment uncertainty, or uncertainty from changing the class prevalence.

The script also fits a full-validation calibrator for a future frozen candidate. Its fit-set likelihood and parameters are **not** independent performance estimates. Only the out-of-fold metrics are used for the validation comparison.

## 7. Paired Cox PH versus Weibull AFT comparison

The report now includes a paired model comparison for both:
- the frozen, uncalibrated interval probabilities; and
- the primary intercept-only calibrated out-of-fold predictions.

Both models use the same deterministic stratified five-fold vehicle partitions. For each paired comparison, a vehicle-level bootstrap resamples the same vehicle indices for Cox PH and Weibull AFT within each observed interval class. The default is 1,000 replicates, preserving the observed class counts in every replicate.

Reported deltas are always **Cox PH minus Weibull AFT**. They cover:
- interval negative log-likelihood;
- multiclass Brier score;
- binary Brier score and binary log-loss at 6, 12, 24 and 48 time-step units; and
- the absolute predicted-versus-observed event-rate gap at each boundary.

All these quantities are losses or absolute gaps: a negative delta favours Cox PH, while a positive delta favours Weibull AFT. Each metric includes a paired percentile 95% interval and the descriptive fraction of bootstrap deltas below zero. That fraction is **not a p-value**.

These intervals are conditional on the fixed model predictions and observed class counts. They do not include base-model refitting, fold-assignment uncertainty, or changes in class prevalence. The boundary-specific intervals are pointwise and are not adjusted for multiple comparisons. The report does not automatically declare a winner; effect sizes, interval width, class imbalance and the validation landmark-sampling shift must be considered together.

## 8. Run locally

From the repository root with the existing Python 3.11.9 environment:

```powershell
uv run --locked --python 3.11.9 --group dev python -m py_compile src/prediction/scania/interval_calibration.py
uv run --locked --python 3.11.9 --group dev python -m pytest -q tests/prediction/test_scania_interval_calibration.py
uv run --locked --python 3.11.9 --group dev python -m src.prediction.scania.interval_calibration
```

The default command selects the latest complete training run under `data/processed/scania_rul_v1` and the latest schema audit under `data/processed/scania_validation_schema_audit_v1`. It uses the same default validation data directory as the schema audit:

`%USERPROFILE%\Documents\2024-34-2\data`

Optional explicit run and schema-audit paths are supported by `--run-dir` and `--schema-audit`.

The output is written only to:

`data/processed/scania_interval_calibration_v1/<UTC-run-id>/interval_calibration_report.json`

This path is Git-ignored. Do not commit the report, raw validation data, source sensor values, or fitted calibration parameters.

## 9. Acceptance gates

1. **Passed:** PR #82 and the paired-comparison follow-up public SCANIA CI passed on Linux and Windows without owner data; this follow-up completed 104 tests on each runner.
2. The owner runs the local calibration command and shares the aggregate JSON output for review; raw data and the full CSV files are not needed.
3. Both model baselines have structural support for all observed interval classes. If a baseline has no support for an observed interval, it is reported as blocked rather than smoothed with invented mass.
4. Intercept-only calibration is reviewed as the primary candidate. The free-slope sensitivity is not accepted if it is unstable or hits optimization bounds.
5. Out-of-fold interval NLL and Brier metrics are compared with the frozen uncalibrated models; the class imbalance and landmark-sampling shift are discussed.
6. The paired Cox-minus-Weibull comparison is reviewed using point estimates and paired confidence intervals; the bootstrap fraction is not treated as a p-value and no automatic winner is declared.
7. No model is declared the winner unless the prespecified validation comparison supports it.
8. Calibration parameters are frozen before the official test partition is opened. The official test is used once for final evaluation only.
9. No physical RUL, exact failure-time, arbitrary-horizon, or industrial-readiness claim is made without corresponding evidence.
