# Step 5.1.3 — Task A: probability calibration protocol

**Status:** predeclared exploratory development experiment; no final Test release. Preserve the Step 5.1.2 reference results and immutable original partitions.

## Rationale and scope
Random Forest was selected by validation AP (0.7335767251). Its raw Brier score is 0.0250633372 and its highest quantile group mean score 0.352395 versus observed frequency 0.166667. Brier combines discrimination and calibration; calibration is not uncertainty quantification. Compare the unchanged RF against two fixed score mappings, not new failure-classification models.

## Data and leakage controls
- Original Train 6,981 rows / 231 failures; Validation 1,497 / 50; Test 1,495 / 49 protected. Only verified development loader used.
- Eight approved inputs, original targets, no new data, resampling, feature selection, partition regeneration or modified original files.
- Verify archived Step 5.1.2 JSON and CSV SHA-256 before/after. Verify source fingerprints before/after. Inverse the verified affine Train standardization for Train only and round to original precision (temperatures and torque one decimal, speed and wear integer). Reject residual >1e-8, range mismatch or roundtrip error >1e-10. Owner reported residuals zero except torque 5.33e-15. This establishes numerical reconstruction consistency, not independent raw-file verification.
- Five stratified folds, shuffled, seed 42, within original Train only. Fit fold means/population standard deviations and balanced class weights on fitting subset only; transform held fold with those parameters. Reuse fixed RF hyperparameters. Each row receives exactly one held-out score. No original partition changed.
- Fit unweighted calibrators using Train OOF scores and original binary targets only. Sigmoid: logistic regression on one raw score (C=100, lbfgs, 1000 iterations, seed 42), require increasing slope and convergence. This is a regularized sigmoid mapping, not classical Platt target smoothing. Isotonic: increasing mapping, clip extrapolation. No tuning of calibration hyperparameters.
- Refit original RF on unchanged full Train features and original approved weights. Compare its raw Validation scores against archived RF scores by UDI/label, max difference <=1e-10. Fail closed otherwise.
- Apply both mappings to those same Validation scores. OOF estimators use 80% of Train whereas final RF uses 100%; this distribution shift is a limitation. Validation was already used for RF selection, so all comparisons are development estimates, not independent evidence.

## Evaluation and selection
Report Brier score and log loss, AP and ROC-AUC, five quantile reliability intervals with counts, positives, predicted means and observed fractions (ties kept together), and common reference threshold 0.50. Log loss penalizes confident errors, including isotonic extreme values (sklearn clipping). Compare threshold trade-offs using fixed 0.00–1.00 grid, step 0.01, maximum F2 then precision then higher threshold. This is a separate exploratory grid, not a replacement of the original Step 5.1.2 19-point grid. Do not equate a probability threshold with a raw score threshold. Threshold 1 can still flag exact score 1. Report actual counts. Rank by lowest Brier, then log loss; review disagreement, AP changes, small positive support, and alert trade-offs before recommending a mapping. No automatic final selection or freeze. Monotone sigmoid should preserve ranking apart from numerical ties; isotonic may introduce ties.

## Execution and outputs
Windows CMD from project root, with baseline archive already verified:
```bat
uv sync --locked
uv run --locked python -m pytest tests/prediction/ -q
uv run --locked python -m src.prediction.ai4i.calibrate_random_forest --authorize-calibration
```
Only execute after tests pass and explicit project authorization for this development experiment. Outputs are stored in a new UTC timestamped subfolder under ignored reports/ai4i/step513_local/: calibration_report.json, validation_calibration_scores.csv, train_oof_scores.csv. No trained estimator serialized. Preserve run provenance and hashes. CI tests only helpers with mathematical fixtures; no generated source observations, training, or real predictive evidence in CI.

## Acceptance
Require full local tests, exact OOF coverage, no overlap, fold-only statistics and weights, unchanged input/archive fingerprints, reproduced raw RF scores, valid probability domains, complete actual comparative metrics and reliability counts. Review results before Task B. Test remains locked; no final model, calibration or decision threshold frozen yet.
