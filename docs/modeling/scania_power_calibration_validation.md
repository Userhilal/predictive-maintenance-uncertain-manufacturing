# SCANIA — Paired validation of power-sensitivity calibration

**Status:** IMPLEMENTED IN FOLLOW-UP BRANCH; OWNER-LOCAL RUN PENDING

## 1. Purpose

This follow-up statistically reviews the positive-power calibration sensitivity already produced by interval_calibration.py. It does not replace the primary intercept-only candidate and does not automatically accept a calibration or declare a model winner.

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
- Use the same deterministic stratified five-fold vehicle partitions as the existing calibration run.
- Do not retrain either model.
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

## 5. Review gates

1. Public SCANIA CI passes on Linux and Windows.
2. Both models produce complete OOF power-sensitivity predictions, or the affected comparison is explicitly blocked.
3. No fold has a power-calibration optimizer failure or boundary hit before considering the sensitivity stable.
4. Review paired point estimates and 95% intervals for power versus intercept-only separately for Cox PH and Weibull AFT.
5. Review Cox PH versus Weibull AFT after power sensitivity without choosing a winner from the bootstrap fraction alone.
6. Keep the intercept-only calibration as the primary candidate unless the paired evidence and fold stability justify changing that decision.
7. Freeze any chosen calibration before opening the official test partition once for final evaluation.
8. Make no physical RUL, exact failure-time, arbitrary-horizon, or industrial-readiness claim without corresponding evidence.
