# AI4I F — Candidate freeze proposal only

No freeze performed. Test remains locked. This proposal confers no access.
[Task E evidence](ai4i_step513_task_e_results.md) informs the choices below.

## Recommended for a future freeze

- Retain the exact local B binary, fitted once on 6,981 Train rows. Use the
  200-tree RF with historical class weights and complete parameters in the
  authenticated B manifest (depth 10, split 5, leaf 2, sqrt features, bootstrap,
  Gini, seed 42, one job). Keep Validation out of training.
- Pin the Stage 6 ordered H/L/M one-hot columns then air K, process K, rpm,
  torque Nm and wear minutes using only stored Train population transforms.
  Reject missing, nonfinite or malformed values. Flag support violations.
  Never use UDI, product ID, labels, review status or mechanisms as predictors.
- Use the archived OOF sigmoid with C=100, slope 8.502521599874305 and
  intercept −5.964236375404795 on aggregate raw RF probability only.
  Keep p >= 0.16 as the proposed binary alert. This was selected on reused
  Validation for F2, with no measured industrial cost optimum. Keep isotonic's
  better Validation Brier and log loss in the record. Sigmoid preserved AP
  and decisions and avoids exact observed extremes.
- Report predictive entropy, raw population tree SD and distance from .16.
  Keep raw class-one path-dependent TreeSHAP at atol 1e-8, rtol 0 with
  weighted Train reference .500459819510099. Disclose rank instability,
  especially for high FP. No additive sigmoid or causal interpretation.

## Exploratory review proposal requiring a separate decision

For one valid observation compute d = abs(p − .16). If d <= .15076093003084715,
queue for human assessment. Otherwise issue the binary decision. Use the
unrounded values in implementation. The original boundary reproduces the
149 Validation selections, but load varied from 105 to 218 in E. Do not
recompute the boundary on future batches. Retain batch ranking only as a
research comparator. A review is pending and must be visible as a third state.

Do not claim this rule is ready for deployment. It left the five highest
false alerts outside review at baseline. In E each rule still left 190 of
215 priority FP comparisons as automatic alerts. Preserve the model alert
and present supporting measurements, data quality flags and explanations.
Propose a separate technician confirmation before consequential action and
a prospective audit of high alarms. This downstream safeguard has no measured
benefit or staffing cost here. Do not silently count those confirmations as
part of the 149 or suppress high alerts. Before operational adoption measure
capacity, delays, reviewer accuracy, missed-failure cost and false-alert burden.
If unapproved, keep binary prediction primary and label review exploratory.

## Evidence pins for the future manifest

- Binary SHA-256 `d7e372f2855d79fafb069697aad9ec31ea4ae12ff8c0d29c6cb0e9f0810f0a0a`
- B manifest `46dd06c28f4ea3c59c4d5ea74c7ae25ae97811ccc0592c43e066b5885c14eb02`
- C/D manifest `d82940eba031da2b92512cd941249a52cedbdf386c06bea2d2318cc1fea9373e`
- E manifest `1962cd28da226caff5054baea6ed224a173ae043a6d881a05dd9b4b3665aa9de`
- Stage 6 contract `679b2922a5ac9fcc0c55d263201cfb7755c9bca83b5aaa78d89d8a2a3bf0bbba`

Retain Python 3.11.9, numpy 2.4.6, pandas 3.1.1, scikit-learn 1.9.1,
SciPy 1.17.1, joblib 1.6.0, SHAP 0.51.0 and Matplotlib 3.11.2. Verify
the full uv.lock, code, configs, feature version, source and output digests
against the chained manifests before signing. Pin a reviewed future release
commit and the exact approved evaluation protocol. No artifact has final status.

## Proposed final evaluation gate

Require scientific signoff, a signed immutable configuration and a separate
explicit owner release before any protected analysis. No code here enables
release. Validate fingerprints and software environment first. After release,
evaluate once on the intact original holdout with no tuning or re-fitting.
Report AP as primary, ROC-AUC, Brier, log loss, reliability counts, the binary
confusion matrix, recall, precision, F1, F2, balanced accuracy and MCC.
If approved in advance, apply the fixed distance rule separately and report
coverage, conditional risk, retained recall, TP and FN over all failures,
pending positives and negatives, false alerts and total workload. Undefined
ratios remain null. Use prespecified 95% descriptive intervals, for example
10,000 paired stratified resamples of fixed predictions with seed 42 conditional
on class counts, subject to within-class exchangeability. Record all results
including unfavorable findings. No threshold revision, model reselection or
second holdout pass. Retain individual outputs locally and publish only approved
aggregates. The synthetic holdout cannot establish industrial performance.
