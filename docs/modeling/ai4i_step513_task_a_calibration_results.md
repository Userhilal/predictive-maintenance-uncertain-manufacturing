# Step 5.1.3 Task A — Calibration validation evidence

Owner-reported Windows CMD run, 2026-12-09. PR #73 verified merged; tested head b04fbe0074ef8fe77fab5246096b45b072e8eaa9. Locked environment sync succeeded; 8 helper tests passed in 8.99s; complete prediction suite 206 passed in 18.64s. Explicit authorized calibration run reported STEP513_TASK_A_VALIDATION_COMPARISON; raw baseline maximum score difference 0.0; test_loaded false. The successful runner checks archive and development-source fingerprints before/after. This is reported local evidence, not independently reproduced here.

## Results (Validation, 1497 rows, 50 positives)

| Mapping | Brier | Log loss | AP | ROC-AUC | Exploratory F2 threshold |
|---|---:|---:|---:|---:|---:|
| Raw | 0.025063337229 | 0.089239460878 | 0.733576725139 | 0.983151347616 | 0.51 |
| Sigmoid | 0.016280431626 | 0.057445637596 | 0.733576725139 | 0.983151347616 | 0.16 |
| Isotonic | 0.015674808844 | 0.052523397272 | 0.710260369511 | 0.983462335867 | 0.22 |

At their respective exploratory thresholds all three have TN 1406, FP 41, FN 9, TP 41; precision .5, recall .82, F1 .6212121212, F2 .7269503546, balanced accuracy .8958327574, MCC .6251379280. Identical aggregate counts do not independently establish identical row decisions. Relative to Step 5.1.2 raw threshold .50, the new raw .51 gives 3 fewer false alerts with the same detected count; new grid is finer, not evidence of improved discrimination. All threshold selection on Validation is exploratory.

## Reliability groups

| Mapping | Count | Failures | Mean score | Observed fraction |
|---|---:|---:|---:|---:|
| Raw | 300 | 0 | .0024263883 | 0 |
| Raw | 299 | 0 | .0052828511 | 0 |
| Raw | 299 | 0 | .0099972674 | 0 |
| Raw | 299 | 0 | .0311498586 | 0 |
| Raw | 300 | 50 | .3523954733 | .1666666667 |
| Sigmoid | 300 | 0 | .0026157651 | 0 |
| Sigmoid | 299 | 0 | .0026799030 | 0 |
| Sigmoid | 299 | 0 | .0027896331 | 0 |
| Sigmoid | 299 | 0 | .0033654766 | 0 |
| Sigmoid | 300 | 50 | .1637450275 | .1666666667 |
| Isotonic | 771 | 0 | 0 | 0 |
| Isotonic | 312 | 0 | .0012705286 | 0 |
| Isotonic | 414 | 50 | .1240209120 | .1207729469 |

Isotonic bins collapse due to ties; 771 exact zero predictions, maximum score 1. These are not guarantees of impossibility/certainty. Groups differ across mappings, so comparing top bins as if identical is invalid. Sigmoid preserves AP and ROC-AUC exactly and brings the same top group mean close to observed rate. Isotonic improves Brier and log loss most, but AP decreases by .0233163556; tied scores alter ranking metrics. Brier includes discrimination and calibration; coarse reliability groups do not prove perfect calibration. Only 50 validation failures and previously reused Validation; no independent final evaluation.

## Provisional decision and next checks

Predeclared ranking by Brier then log loss is isotonic, sigmoid, raw. Isotonic is therefore the provisional metric winner, not a frozen deployment choice. Sigmoid is a strong alternative due to preserved ranking, smooth mapping and absence of exact 0/1 in reported Validation scores. Before final selection review paired score uncertainty (e.g. stratified paired bootstrap conditional on fixed fitted mappings), row-wise decision agreement, exact-0/1 outcomes, and threshold tradeoffs; do not reinterpret bootstrap as independent Test or full training uncertainty. No new fit necessary for these checks. Do not select solely by small Brier difference. No operational costs established; no final threshold frozen. No Test release.

## Provenance pending

Local output directory reports/ai4i/step513_local/20261209T020820416532Z. Preserve calibration_report.json, validation_calibration_scores.csv, train_oof_scores.csv locally and obtain SHA-256 fingerprints. Full JSON fold metadata and calibrator parameters were not included in terminal excerpt; verify before acceptance. No row-level data committed. Task B uncertainty work is separate from this comparison.

## Owner-reported OOF provenance

The owner supplied fold metadata confirming held counts 1397,1396,1396,1396,1396 and held positives 47,46,46,46,46; fitting counts 5584,5585,5585,5585,5585 and fitting positives 184,185,185,185,185. Totals: 6981 OOF rows and 231 positives; coverage reported exactly_once. Class weights for fold 1: 0.5170370370370371 and 15.173913043478262; for folds 2–5: 0.5171296296296296 and 15.094594594594595, consistent with fold-local balanced weighting. Five separate normalization parameter sets reported. Sigmoid C=100, slope 8.502521599874305, intercept -5.964236375404795. Isotonic knot count 52. Test loaded false.

Owner-reported SHA-256 fingerprints:
- validation_calibration_scores.csv: `82a74132766cf2570ee724806106c382a08a2950c3decaad479c752f9ee050ed`
- train_oof_scores.csv: `26e09d3577d641057fc3cdfed12c7b576e44335fe9d6dd1385d1ac896819268a`
- calibration_report.json: `cba1e909a10dfad0e481e31cada3a93574bdbd2b7b1ef6c2d122ee2f3961b5ad`

Fold metadata and fingerprints are transcribed local evidence, not independent verification. Paired comparison completed; see below.

## Final Task A comparative checks and recommended candidate

Owner-local read-only analysis of the saved Validation scores, 2026-12-09:

- At respective exploratory thresholds raw 0.51, sigmoid 0.16 and isotonic 0.22, all pairwise disagreement counts are zero. All 1497 row decisions agree.
- Isotonic exact zero: 771 rows, all observed normal; exact one: 2 rows, both observed failure. These observed outcomes do not establish impossibility or certainty for new data.
- Sigmoid score range: [0.0025624227360307498, 0.917463925119246].
- Paired stratified percentile bootstrap, 10,000 replicates, NumPy default_rng seed 42, separate resampling with replacement of 1447 negative and 50 positive indices, same indices for both mappings. Per-row difference = squared error sigmoid minus squared error isotonic. Observed mean 0.0006056227820811617; 95% percentile interval [-0.0002236, 0.00145788] (terminal precision); fraction positive 0.9239. Interval contains zero. This is conditional on fixed fitted mappings and fixed class counts, assumes exchangeability within class, ignores fitting and selection uncertainty, and is not a probability of superiority or an independent test. No equivalence claim.

The predeclared Brier/log-loss ranking remains isotonic > sigmoid > raw (best to worst). Do not rewrite that ranking. Recommend sigmoid as the provisional operational candidate for subsequent Task B–E development: smooth monotone mapping, preserved AP/ROC-AUC, identical validation decisions at corresponding exploratory thresholds, substantial improvement over raw, no exact zero/one on observed validation, and insufficient evidence of isotonic Brier superiority at the nominal 95% interval. This is a documented post-comparison multi-criterion recommendation, not a new predeclared statistical winner or frozen model. Sigmoid C=100, slope 8.502521599874305, intercept -5.964236375404795; exploratory threshold 0.16 remains subject to later decision and freeze. Isotonic remains a recorded comparator. No calibration method guarantees safe industrial probabilities.

Task A experimental and owner-local provenance evidence is complete at the reported level. All three output hashes recorded. No retraining in these post-hoc analyses; no Test access. Independent reproduction, final model freezing, uncertainty estimation, explainability, robustness, formal Test release and final assessment remain outstanding. No model serialized. Preserve run directory unchanged.
