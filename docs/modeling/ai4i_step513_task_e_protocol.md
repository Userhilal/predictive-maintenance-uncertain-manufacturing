# AI4I E — Prespecified measurement sensitivity protocol

15 December 2026. Development only. All 1,497 Validation rows eligible before
physical checks. Keep the verified B candidate, Train transformation, class 1,
sigmoid, 0.16 and previous rankings. No fitting, tuning, Test, new data or
intervention. Check all B and C/D manifests and output hashes before and after,
match unique UDI and labels and require zero-shift reproduction within 1e-12
absolute, relative zero. Input copies only. The published synthetic benchmark
has no certified sensor tolerances in the inspected project documentation.
Original labels are held fixed exclusively under hypothetical measurement error.

## E1–2. Scale and design

Train-only physical summaries from the existing inverse transform (6,981 rows).
The publication resolution follows Task A PRECISION. No refitting.

| Variable | Min / median / max | Grid | Low / middle / high, both signs |
|---|---|---|---|
| Speed | 1181 / 1501 / 2886 | 1 rpm | 1 / 2 / 5 % |
| Torque | 3.8 / 40.1 / 76.6 | 0.1 Nm | 1 / 2 / 5 % |
| Wear | 0 / 108 / 253 | 1 min | 1 / 5 / 10 min |
| Air | 295.3 / 300.1 / 304.5 | 0.1 K | 0.1 / 0.5 / 1 K |
| Process | 305.7 / 310.1 / 313.8 | 0.1 K | 0.1 / 0.5 / 1 K |

Keep the proposed levels. At the medians speed shifts span about 15–75 rpm
and torque about 0.4–2.0 Nm. The largest absolute shifts are smaller than
each Train IQR. Smallest additive changes equal one published increment.
Round perturbed readings to the recorded grid (NumPy nearest, ties to even).
Only then apply the stored Train population mean and SD. Preserve all one-hot
values. Reject non-finite inputs. Exclude negative wear, nonpositive Kelvin
or nonpositive speed or torque in this positive-load regime. Record invalid
identities and reasons. Never clip to training ranges. Report per-variable
and any marginal range exceedances before and after, and separately departures
from the observed Train process-minus-air range [7.6,12.1] K. These empirical
flags neither establish joint support nor define physical impossibility.

30 one-at-a-time systematic biases, then 6 common thermometer offsets preserving
the temperature gap and 6 reciprocal speed/torque biases (multiply speed by
1+r, divide torque by 1+r, approximately preserve their product after rounding).
Finally one illustrative multichannel jitter draw per row. In ascending UDI
order use NumPy default_rng(42), independent uniform draws on [-1,1] in order
air, process, speed, torque, wear times middle levels. This stress case assumes
no known error covariance and supplies no sampling distribution.

## E3–4. Paired reporting

For each of 43 scenarios use the identical valid subset for original and
perturbed scores, decisions and ranks. Report N, failures, exclusions, mean,
median, p95 and max absolute changes of RF, sigmoid, entropy, population tree SD
and distance. Use linear quantiles. Report both crossing directions, changes/N,
AP (sigmoid), Brier, TN/FP/FN/TP, recall, precision and F2 before, after and
after minus before. Undefined ratios are null. Track the nine historical FN and
five highest FP using C/D membership throughout. Rank individual variables by
equal-weight mean of the six scenario means of absolute sigmoid changes.
The ordering depends on the chosen scales.

Use B ranking and tie rules. Measure absolute rank changes and top-149 overlap
for each indicator. For distance compare batch top 149 and an inclusive fixed
boundary equal to the original rank-149 distance 0.15076093003084715
(rank 150 is 0.1509970622844165). Re-rank the paired original subset at
constant capacity when exclusions occur. Also report overlap with the full
original B list to expose eligibility effects. Compare intersection, union,
Jaccard, entries, exits, workload, initial FN and top FP in review, auto TP,
FN and FP and pending failures. A pending case has no human outcome.

## E5–6. Local explanations and reporting

Use both directions of the high level for all seven systematic families
(14 scenarios, 28 fixed C/D cases subject to eligibility). Reuse stored original
contributions. Exact path-dependent TreeSHAP class 1 raw RF with unchanged
weighted Train reference, atol 1e-8, rtol 0. Record each signed and absolute
change, L1 sum, signed total, dominant absolute feature, top-three set, exact
order and overlap fraction, ties in contract order. Count strict sign reversals
with both magnitudes above 1e-4 RF probability separately from reversals near
zero. This practical reporting floor differs from numerical additivity tolerance.
Include separate FN and top FP summaries. No causal interpretation or additive
sigmoid claims. Save tables, figures and provenance only under an ignored new
UTC directory. Report aggregates in Git. Never treat incidental improvements
as corrections. No freeze, independent guarantee or Test release.
