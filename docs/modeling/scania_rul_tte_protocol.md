# SCANIA — RUL / Time-to-Recorded-Repair protocol

**Status:** `PARTIAL — OWNER-LOCAL TRAINING EXECUTED; CALIBRATION AND INDEPENDENT VALIDATION PENDING`

## 1. Target semantics

The source `train_tte.csv` contains `length_of_study_time_step` and `in_study_repair`.

- `in_study_repair = 1`: a first Component X repair was recorded during the observed study.
- `in_study_repair = 0`: no repair was recorded before the end of follow-up. This is right-censoring, not a confirmed healthy/no-failure label.

For vehicle \(i\), the first RUL-oriented experiment uses its **last actual sensor readout** at time \(t_i\) as a retrospective landmark:

\[
Y_i = \text{length\_of\_study\_time\_step}_i - t_i
\]

\[
\delta_i = \text{in\_study\_repair}_i
\]

When \(\delta_i=1\), \(Y_i\) is time to first **recorded repair**. When \(\delta_i=0\), \(Y_i\) is the remaining observed follow-up until right-censoring. This is **not a validated physical RUL** and does not imply a physical breakdown time.

No anonymized time-step is converted to hours or days.

## 2. Owner-reported read-only data audits

The owner ran the following checks locally against the original SCANIA v2 files. These are terminal outputs supplied in the project conversation; no source files were available to the remote implementation environment.

| Check | Result |
|---|---:|
| TTE vehicles | 23,550 |
| TTE recorded-repair events | 2,272 |
| TTE right-censored vehicles | 21,278 |
| Original operational readouts | 1,122,452 |
| Original sensor features | 105 |
| Vehicles present in both sources | 23,550 |
| Readout vehicles missing TTE | 0 |
| TTE vehicles missing readouts | 0 |
| Duplicate consecutive timestamps | 0 |
| Backward timestamp transitions | 0 |
| Readouts after TTE endpoint | 0 |
| Invalid numeric / non-finite sensor values | 0 |
| Median readouts per vehicle | 43 |
| Readouts per vehicle, min–max | 5–303 |
| Median consecutive readout gap | 4.4 source time-step units |
| P90 consecutive readout gap | 7.6 source time-step units |
| P99 consecutive readout gap | 26.4 source time-step units |
| Maximum consecutive readout gap | 387.8 source time-step units |

The local audit found small overall missingness fractions, but missingness must still be handled feature-by-feature and fitted only on training vehicles. The source's original sensor values are not edited.

## 3. Cohort and leakage controls

- Read only `train_operational_readouts.csv`, `train_tte.csv`, the existing owner audit and the existing `train_original_observation_manifest.csv`.
- Authenticate the two original CSVs against the SHA-256 values in `data/processed/scania_audit.json`.
- Reconcile the raw operational CSV and existing observation manifest row-for-row, including vehicle ID, time step, original CSV row and observation ordinal.
- Verify the existing `manifest_report.json` provenance/counts and independently recompute each vehicle's existing SHA-256 split assignment using `scania-v2-vehicle-internal-split-v1`.
- Reuse the existing vehicle split: `train_fit` (18,869 vehicles) and `internal_holdout` (4,681 vehicles).
- Use exactly one last-observed-readout landmark per vehicle. This avoids treating repeated readouts as independent vehicles.
- Fit median imputation and standardization on `train_fit` only. Add native missingness indicators. Include current `time_step` as the component's observed age at the landmark.
- Do not include vehicle ID, TTE endpoint, repair/censor event, horizon target, future observations, or manifest outcome columns as predictors.
- Do not open official validation/test files. Do not access protected test labels.
- Do not generate or modify source sensor rows.

The terminal-landmark design is retrospective. The timing and frequency of source observations may be informative, so this first experiment is not an unbiased online evaluation at arbitrary operating times.

## 4. Models and evaluation

The reproducible local runner fits:

1. Kaplan–Meier baseline with Greenwood pointwise 95% confidence bands.
2. L2-regularized Cox proportional-hazards model using Breslow handling of tied event times.
3. L2-regularized Weibull accelerated-failure-time model using the right-censored likelihood.

Evaluation uses only the existing internal vehicle holdout:

- Harrell's concordance index.
- IPCW Brier scores over training-supported time horizons.
- Integrated Brier score over the supported horizon grid.

The censoring distribution for IPCW weights is estimated on `train_fit`, never on holdout outcomes.

The Weibull q10/q50/q90 outputs are **model-implied parametric quantiles**, not calibrated predictive intervals. Kaplan–Meier Greenwood bands quantify uncertainty in the non-parametric survival estimate. Calibration of individual model probabilities and intervals remains an explicit acceptance gate.

## 5. Run locally

From the repository root, in the existing Python 3.11.9 environment:

```powershell
py -3.11 -m src.prediction.scania.train_survival
```

Defaults:

- Original data: `%USERPROFILE%\Documents\2024-34-2\data`
- Owner source audit: `data/processed/scania_audit.json`
- Existing grouped manifest: `data/processed/scania_training_manifest/train_original_observation_manifest.csv`
- Local output: `data/processed/scania_rul_v1/<UTC-run-id>/`

The output path is Git-ignored. The script refuses to proceed if source hashes, schemas, row alignment, vehicle groups, source counts, or endpoint gaps do not match the established evidence. It writes model parameters and a JSON report locally; it never copies raw source CSVs. SciPy is available through the existing locked scikit-learn dependency; the frozen root `pyproject.toml` and `uv.lock` are intentionally left unchanged to preserve the authenticated AI4I package fingerprint.

## 6. Owner-local training result — 2026-12-15

The owner executed the training runner against the authenticated original SCANIA files with Python 3.11.9. The run completed with status `LOCAL_TRAINING_COMPLETED_PENDING_REVIEW`.

- Report: `data/processed/scania_rul_v1/20261215T234934677787Z/survival_report.json` (local, Git-ignored).
- Runtime reported by the runner: 72.629 seconds.
- Model input: 211 columns — 105 original sensor values, 105 missingness indicators and current age in source time-step units.
- Fit cohort: 18,869 vehicles. Internal holdout: 4,681 vehicles (441 recorded-repair events and 4,240 right-censored vehicles).
- Official validation and test partitions were not opened.

| Model | Harrell C-index | Integrated Brier score |
|---|---:|---:|
| Kaplan–Meier baseline | 0.500000 | 0.076291 |
| Cox PH | 0.693110 | 0.072513 |
| Weibull AFT | 0.697142 | 0.073017 |

The Weibull model's median holdout summaries for its model-implied q10/q50/q90 outputs were 5.515, 88.926 and 523.030 source time-step units, respectively. These are **not calibrated prediction intervals**. The C-index and Brier results are internal-holdout estimates only; the small C-index difference between Cox and Weibull does not establish a universal winner.

## 7. Acceptance status and limitations

- `COMPLETED_VERIFIED`: read-only TTE/readout alignment and temporal quality audits reported by the owner.
- `COMPLETED_VERIFIED`: public software tests for the survival estimators, metrics and source-manifest alignment.
- `COMPLETED_OWNER_LOCAL`: training and internal-holdout evaluation executed on the owner's authenticated local SCANIA data.
- `PENDING`: model calibration, bootstrap uncertainty analysis, review of the model report and independent external validation.
- `BLOCKED`: claim of physical remaining useful life. The available endpoint is a recorded repair/censoring endpoint, not a verified physical failure time.

The experiment uses one retrospective terminal landmark per vehicle, not a validated arbitrary-time online prediction protocol. Observation/follow-up processes may be informative; internal holdout is not independent external validation; anonymized time steps are not converted to hours or days. No calibrated individual interval, physical RUL claim, official test result or industrial deployment claim is made. Raw files, local reports and fitted model binaries remain outside Git.
