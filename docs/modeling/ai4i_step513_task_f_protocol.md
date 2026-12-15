# Task F — Internal academic freeze, ai4i-rf-sigmoid-v1.0.0

Decision date 2026-12-15. This is an internal experimental lock for the
publisher-synthetic AI4I benchmark. No supervisor signoff, industrial
certification, Test access, or deployment is implied. The B joblib and its
development status stay unchanged. The separate versioned JSON binds its
digest to all choices and the [G protocol](ai4i_step513_task_g_protocol.md).
The G protocol is a specification only. The original access policy still applies.

## Evidence and reproducibility

Start at the unchanged B–E history through d6b6886. Use the locked Windows
Python 3.11.9 environment with plots and explain. Verify trusted binary, B,
C/D and E digests before deserialization. Verify linked outputs, historical
source/config hashes, Train and Validation only, feature contract, A scores,
original lock from Git, current lock and installed versions. Keep historical
raw byte checks. Store a separate immutable-by-digest JSON in freezes/ai4i
without individual measurements or predictions. Publish only aggregate
documentation in Git. Pin its SHA-256 separately in the verification record.
Verify again after scoring. Revisions require a new version and explicit
review. Do not replace the v1 bytes. Never load an untrusted joblib.

## Input and model

Train only, 6,981 rows including 231 failures, 200 weighted trees. Preserve
every fitted estimator parameter in the manifest. UDI stays metadata.
Product ID, labels and mechanism flags never enter the eight predictors.
H/L/M are three int64 indicators in order with exactly one 1. Five float64
standard scores follow in the order air K, process K, rpm, torque Nm, wear min.
Use the recorded means and population SD without fitting, rounding or clipping.
Original measurement resolution is 0.1 K, 0.1 K, 1 rpm, 0.1 Nm and 1 min.
Reject wrong types, columns, categories, missing or nonfinite data, nonpositive
Kelvin, negative wear and nonpositive speed or torque in this positive-load
domain. Report marginal Train range and thermal-gap departures (7.6 to 12.1 K)
without automatic correction or silent exclusion. These ranges are empirical.
On invalid evaluation input stop and report the discrepancy.

## Locked outputs

Apply scipy.special.expit(8.502521599874305 * RF - 5.964236375404795) only
to aggregate class 1 RF probability. C=100 comes from the Train OOF fit.
Retain the sigmoid's ranking and historical decisions. Isotonic won on Brier
and log loss. Keep p >= 0.16 for primary classification on every case. This
Validation F2 threshold used the 0.01 grid, breaking ties by precision then
higher threshold. It does not encode industrial costs.

Separately evaluate abs(p - 0.16) <= 0.15076093003084715 first in binary64.
True gives REVIEW. Otherwise p >= 0.16 gives ALERT, else NORMAL. Never use
rounded endpoints or recompute a quantile. The 149-case batch is historical.
Review is pending with no human outcome. Retain B normalized binary entropy
with 0 log 0 = 0, population SD of 200 raw tree probabilities and distance.
These diagnostics do not separate aleatoric and epistemic uncertainty.
No composite. Keep path-dependent TreeSHAP for class 1 RF raw probability
with fitted Train node weights only. No additive calibrated or causal claim.

## Acceptance

Match all 1,497 Validation identities and labels, historical binary decisions,
B and C/D RF, sigmoid, tree mean and three diagnostics within absolute 1e-12
(relative zero). Verify the exact B review identity set, binary TN/FP/FN/TP
1406/41/9/41, automatic 1291/23/0/34 and pending normal/failure 133/16.
Verify all eight signed C/D attributions for every row and additivity at
absolute 1e-8, relative zero. Reference 0.500459819510099. No selection.

## Interpretation

Task E fixed load ranged from 105 to 218 with up to 15 automatic misses.
Speed +5% retained all nine historical FN in review yet missed 13 other
failures automatically. The five highest FP were outside review initially,
and 190/215 stressed comparisons remained automatic false alarms. Preserve
alerts. Future technical confirmation before costly action must be distinct
from REVIEW and confers no measured human performance. No deployment approval.
