# Task G v1.0.0 — Predeclared single holdout assessment (LOCKED)

Bound to ai4i-rf-sigmoid-v1.0.0. Specification only. No runner or access
permission. Require review of F, explicit separate owner authorization for
G and all formal release conditions of the historical access policy, including
source integrity and approved final phase. No automatic unlock. Verify the
trusted freeze digest, exact binary, dependencies, code, feature and data
contracts before any scoring. Only after authorized release use the original
untouched holdout once, preserve row order and identity alignment, and fail
closed on inconsistency. No imputation, exclusions, refitting, recalibration,
new threshold, batch quantile, feature selection, perturbation or policy revision.
No second holdout pass. Retain scores privately and report all outcomes.

## Primary assessment — all eligible holdout observations

Use the frozen aggregate RF class 1 score and sigmoid probability p.
Classify p >= 0.16 as positive, including all subsequently deferred cases.
Primary measure is sklearn average_precision_score on p, the sum of precision
weighted by increases in recall, distinct from trapezoidal area. Also report
ROC-AUC, mean squared probability error (Brier), natural log loss with sklearn
float64 clipping and explicit labels [0,1], PR and ROC curves, confusion matrix
in order [[TN,FP],[FN,TP]], precision, recall, F1, F2, balanced accuracy
and Matthews correlation coefficient (MCC). Use unweighted observed rows.
No curve-based operating point selection. Plot reliability using the historical
five quantile bins with linear quantiles, unique boundaries, internal ties
assigned right and empty bins omitted. Report support, positives, observed
fraction and mean score per bin, including collapsed bins. No bin optimization.

## Secondary assessment — individual abstention

From the same predictions apply the absolute distance rule in F exactly.
Do not adjust for capacity. Report automatic count A, coverage A/N, pending
count and fraction, pending failures and normals, automatic TN/FP/FN/TP,
selective risk (FP+FN)/A, retained recall TP/(TP+FN), automatic detection
TP/P and misses FN/P with P all observed failures. Check counts sum to N
and automatic TP + FN + pending failures equals P. Pending is unresolved.
No human success, intervention or causal benefit is inferred.

## Conditional 95% descriptive intervals

For AP, ROC-AUC, Brier, log loss, precision, recall, F1, F2, balanced accuracy,
MCC, coverage, review fraction, selective risk, retained recall, TP/P and
FN/P report marginal percentile intervals from 10,000 replicates using
NumPy default_rng(42) initialized once. For each replicate draw with replacement
first from original indices of label 0 then label 1, each in original order,
using rng.choice with size equal to its original class count. Concatenate in
that order. Use the same indices for both outputs and every metric. Resample
fixed paired labels, predictions and decisions only. Never invoke a fit or
rescore the model. No intervals for counts, individual curve points or bins.

Apply denominator checks to point estimates and replicates. Precision uses
TP/(TP+FP), recall TP/P, F-beta uses (1+beta²)TP divided by
(1+beta²)TP + beta² FN + FP. Balanced accuracy averages both class recalls.
For MCC require all four confusion margins positive. AP, ROC-AUC, balanced
accuracy and their curves require both true classes. Any zero denominator or
nonfinite result yields null for that metric only, never zero substitution.
If a true class is absent report unsupported stratification and suppress
bootstrap intervals. Otherwise report valid and invalid counts per metric,
no replacement draws for invalid replicates. Require defined original point
and at least 9,500 valid replicates to report an interval, otherwise null with
reason. Use numpy.quantile on finite valid values at [0.025, 0.975] with
method="linear". Record exact versions, seed, input and result hashes.
No individual data, links to protected files or predictions in Git.

These are pointwise descriptive intervals conditional on the class counts
and fixed trained model. Within-class exchangeability is an assumption.
Dependence, repeated selection on Validation, training uncertainty, prevalence
changes, sensor shifts and external validity are not captured. This synthetic
holdout cannot certify industrial robustness.
