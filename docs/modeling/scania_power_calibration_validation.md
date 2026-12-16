# SCANIA — Paired validation of power-sensitivity calibration

**Status:** OWNER-LOCAL RUN COMPLETED; SCIENTIFIC REVIEW RECORDED; CALIBRATION ACCEPTANCE PENDING

## 1. Purpose

This follow-up statistically reviews the positive-power calibration sensitivity already produced by interval_calibration.py. It does not automatically accept a calibration or declare a model winner.

It evaluates three paired comparisons on deterministic, vehicle-level out-of-fold (OOF) predictions:

1. Cox PH: power sensitivity minus intercept-only calibration.
2. Weibull AFT: power sensitivity minus intercept-only calibration.
3. Cox PH power sensitivity minus Weibull AFT power sensitivity.

A negative left-minus-right delta favours the left candidate because all reported metrics are losses or absolute event-rate gaps.

## 2. Efficient paired bootstrap

The default remains 1,000 vehicle-level bootstrap replicates. Resampling is stratified by the five observed interval classes, preserving each observed class count in every replicate.

One deterministic integer-weight matrix is generated once and reused for all three comparisons. The same resampling weights are applied to both candidates in every comparison. Metrics are calculated from per-vehicle loss contributions using NumPy matrix operations rather than a Python loop over replicates.

The report includes:
- interval negative log-likelihood;
- multiclass Brier score;
- binary Brier and log-loss at 6, 12, 24 and 48 anonymized time-step units;
- absolute predicted-versus-observed event-rate gaps at those boundaries;
- paired percentile 95% intervals and a descriptive bootstrap fraction below zero;
- fold-level alpha/beta stability summaries and boundary-hit fold identifiers.

The bootstrap fraction is descriptive, not a p-value. The intervals are conditional on fixed OOF predictions and observed class counts; they do not include base-model refitting, fold-assignment uncertainty, or class-prevalence uncertainty.

## 3. Safeguards

- Reuse the original schema-audit, source-hash, model-artifact, and train-fit preprocessing checks.
- Keep Cox PH and Weibull AFT base-model parameters frozen.
- Use deterministic stratified five-fold vehicle-level cross-fitting.
- Do not retrain either base model.
- Do not open the official test partition.
- Do not modify source rows or create synthetic observations.
- Keep OOF vehicle-level predictions in memory only; serialize aggregate metrics and fold summaries only.
- Write the report only under the Git-ignored data/processed/ tree.

Power sensitivity remains exploratory, especially because interval classes 1 and 2 are rare. A boundary hit, failed fold, wide interval, or inconclusive comparison must be reported rather than hidden.

## 4. Run locally

From the repository root, using the existing Python 3.11.9 environment:

    uv run --locked --python 3.11.9 --group dev python -m py_compile src/prediction/scania/power_calibration_validation.py
    uv run --locked --python 3.11.9 --group dev python -m pytest -q tests/prediction/test_scania_power_calibration_validation.py
    uv run --locked --python 3.11.9 --group dev python -m src.prediction.scania.power_calibration_validation

Default inputs match interval_calibration.py:
- validation data: %USERPROFILE%\Documents\2024-34-2\data;
- latest passing validation schema audit under data/processed/scania_validation_schema_audit_v1;
- latest complete frozen training artifact under data/processed/scania_rul_v1.

The aggregate output is written to:

data/processed/scania_power_calibration_validation_v1/<UTC-run-id>/power_calibration_validation_report.json

Share only the aggregate JSON report for review. Do not share raw validation rows or vehicle-level predictions.

## 5. Owner-local validation evidence (2026-12-16)

The owner executed the command on `feat/scania-power-calibration-validation` with Python 3.11.9 and 1,000 bootstrap replicates.

- Python compilation: passed.
- Targeted tests: **5 passed**.
- Public SCANIA GitHub Actions: Ubuntu and Windows jobs both succeeded (109 tests per runner).
- Public AI4I verification: Ubuntu and Windows jobs both succeeded.
- Validation cohort: 5,046 vehicles; class counts 4,910 / 16 / 14 / 30 / 76.
- Base models: frozen; no retraining.
- Power-sensitivity folds: 5/5 successful for both models; no optimizer failures and no boundary-hit folds.
- Official test partition: not opened.
- Source rows: not modified; synthetic observations: none.

### 5.1 Power sensitivity versus intercept-only

All deltas below are **power sensitivity minus intercept-only**. Negative values favour power sensitivity.

| Model | Metric | Point delta | Paired 95% interval |
|---|---|---:|---:|
| Cox PH | Interval NLL | -0.109120 | [-0.245782, -0.039259] |
| Cox PH | Multiclass Brier | -0.002600 | [-0.003795, -0.001543] |
| Weibull AFT | Interval NLL | -0.190884 | [-0.481701, -0.042037] |
| Weibull AFT | Multiclass Brier | -0.002939 | [-0.004502, -0.001515] |

The absolute event-rate calibration-gap differences also favour power sensitivity at every evaluated boundary for both models. Their paired 95% intervals are below zero at 6, 12, 24 and 48 time-step units.

Fold stability:

| Model | Alpha min / median / max | Beta min / median / max | Successful folds | Boundary hits |
|---|---|---|---:|---:|
| Cox PH | -3.768089 / -3.765394 / -3.737159 | 0.431342 / 0.442914 / 0.487619 | 5/5 | 0 |
| Weibull AFT | -3.846064 / -3.843382 / -3.818272 | 0.339089 / 0.351990 / 0.382082 | 5/5 | 0 |

**Interpretation:** this is consistent internal cross-fitted evidence that the power-sensitivity candidate improves on intercept-only calibration on the reported validation losses and calibration gaps. It is not an independent test result and does not by itself establish deployment readiness.

### 5.2 Cox PH versus Weibull AFT after power sensitivity

These deltas are **Cox PH minus Weibull AFT**. Positive values favour Weibull AFT because the metrics are losses.

| Metric | Point delta | Paired 95% interval | Reading |
|---|---:|---:|---|
| Interval NLL | +0.003313 | [+0.002107, +0.004919] | Favours Weibull AFT |
| Multiclass Brier | +0.000531 | [+0.000040, +0.001022] | Favours Weibull AFT |

Boundary-specific evidence is mixed: Weibull AFT has lower binary Brier at 24 and 48, while the 6 and 12 intervals include zero. Binary log-loss intervals include zero at all four boundaries. The absolute event-rate-gap comparison favours Weibull at 6, but is inconclusive at 12, 24 and 48.

**Interpretation:** Weibull AFT is modestly favoured on the two aggregate losses, but this report does not declare a universal model winner.

## 6. Published-data semantic review

The official SCANIA Component X data descriptor (Kharazian et al., *Scientific Data*, 2025, DOI: https://doi.org/10.1038/s41597-025-04802-6) states:

- Validation operational readouts are truncated at a randomly selected readout to simulate information available at prediction time.
- The validation class label corresponds to the last supplied readout for that vehicle. Therefore, selecting the maximum `time_step` among that vehicle's supplied validation rows is consistent with the published protocol; it does not mean opening the vehicle's unseen future.
- The five classes encode time-to-failure windows: class 0 (>48), class 1 (24–48), class 2 (12–24), class 3 (6–12), and class 4 (0–6) anonymized time-step units.
- The paper says a component changed or marked as repaired is treated as failed. The modeled event is therefore a recorded Component X repair/replacement proxy, not independently verified physical failure.
- Relative/anonymized time steps are used. No conversion to hours or days is justified by the source.

The paper does not explicitly define inclusion at exact interval endpoints. The right-closed interval convention used by this experiment remains an explicit modeling assumption and must be disclosed.

The validation specifications file is checksum-verified by the schema audit but its contents are not consumed by this operational-sensor-only survival model. If specification features are added later, they require a separate train/validation feature-contract and missingness audit.

## 7. Review gates and current decision

1. Public SCANIA CI passes on Linux and Windows. **Passed.**
2. Both models produce complete OOF power-sensitivity predictions. **Passed.**
3. No fold has a power-calibration optimizer failure or boundary hit. **Passed.**
4. Paired power-versus-intercept-only intervals and fold stability reviewed. **Completed; evidence favours power sensitivity.**
5. Cox-versus-Weibull comparison reviewed without using the bootstrap fraction as a p-value. **Completed; aggregate losses modestly favour Weibull AFT, boundary evidence mixed.**
6. **Decision:** retain intercept-only as the declared primary candidate for now; record power sensitivity as a strong challenger pending collaborator review and robustness checks for fold-assignment and prevalence uncertainty.
7. Freeze the selected calibration before opening the official test partition once for final evaluation.
8. Make no physical RUL, exact failure-time, arbitrary-horizon, or industrial-readiness claim without corresponding evidence.

The current bootstrap intervals are conditional on fixed OOF predictions and observed class counts. They do not include base-model refitting, fold-assignment uncertainty, or class-prevalence uncertainty. Classes 1 and 2 are rare, and the anonymized time-step scale is not a physical duration.
