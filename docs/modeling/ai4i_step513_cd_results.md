# AI4I — Global and local explainability on Validation

[Prespecified protocol](ai4i_step513_cd_protocol.md) · 15 December 2026 · Tasks C and D

## Audit trail

Run `task_cd_20261215T032822751186Z` in ignored reports/ai4i/step513_local,
code 609478442e61ccb169b170c1f134b00d6accd426. The synthetic benchmark has
1,497 Validation rows including 50 failures. No Test, fit, recalibration, policy
change or final freeze. All six score comparisons had zero maximum error
(absolute 1e-12, relative 0), including the 200-tree mean. All Task B outputs
and code were pinned, with the original environment files verified from Git.
The new explain group preserved all earlier locked package versions.

| Evidence | SHA-256 |
|---|---|
| Candidate | `d7e372f2855d79fafb069697aad9ec31ea4ae12ff8c0d29c6cb0e9f0810f0a0a` |
| Task B manifest | `46dd06c28f4ea3c59c4d5ea74c7ae25ae97811ccc0592c43e066b5885c14eb02` |
| Validation-only physical measurements and flags | `1a4f9febc8cc703c8c30e0e9caf80d5ecff0ebfc9ceed2461344220044192e0d` |
| C/D manifest | `d82940eba031da2b92512cd941249a52cedbdf386c06bea2d2318cc1fea9373e` |
| report.json | `b2717edf9a8f309981329fcdf43a55bc2e0ebd27e76ab3c3ae16ba6b07a4a254` |
| groups.csv | `ab803ec60b1a515886fc50f5f9e4c434c51e961e083b0e587da306a24d9097ef` |

SHAP 0.51.0 ran with Python 3.11.9, NumPy 2.4.6, pandas 3.1.1,
scikit-learn 1.9.1 and Matplotlib 3.11.2. The separate explain group is
required for C/D execution and the expanded local suite. SHAP's color map
initialization raises three pending deprecation warnings. No warning concerns
the prediction interface or numerical decomposition.

Owner-local prediction suite verified 243 passes, 3 warnings in 25.67 seconds.
All 42 output digests and 20 implementation, protocol and environment digests
matched. All 33 PNGs passed format and resolution checks. The post-run test
also checked the 28 case links and permutation means and standard deviations.

## Global findings

The path-dependent TreeSHAP base is 0.500459819510099, a weighted reference
from the fitted Train trees, unrelated to a direct estimate of failure prevalence.
Maximum error reconstructing class 1 RF probabilities was 3.28e-15 (limit 1e-8)
over all 1,497 rows. Contributions are in raw probability units. The archived
sigmoid acts on the sum including the base. Applying it to each term would
invalidate the decomposition. The exploratory calibrated threshold 0.16
corresponds to a raw score of approximately 0.506439.

| Feature | MDI | Mean absolute SHAP | AP loss ± SD | Calibrated Brier increase ± SD |
|---|---:|---:|---:|---:|
| Speed | .330638 | .155907 | .464780 ± .037657 | .013696 ± .001259 |
| Torque | .317952 | .155366 | .295712 ± .035038 | .008416 ± .000728 |
| Wear | .196220 | .114308 | .230328 ± .033230 | .005625 ± .000932 |
| Air | .086528 | .065965 | .290505 ± .036929 | .008397 ± .001138 |
| Process | .056357 | .023872 | .097115 ± .037523 | .002818 ± .001044 |
| Type grouped | .012305 | .016438 | .037969 ± .030817 | .001239 ± .001046 |
| H | .001894 | .001475 | joint only | joint only |
| L | .005990 | .011072 | joint only | joint only |
| M | .004421 | .004565 | joint only | joint only |

Baseline AP .733577 and calibrated Brier .016280. Both permutation rankings
place air before wear. Torque and air have particularly close mean Brier effects.
SHAP and MDI favor wear. Frequent large local score changes need not imply
equally large changes in ranking. Speed and torque have almost equal mean absolute
SHAP yet speed disrupts AP more. Joint type permutations sometimes improve AP
(minimum loss −.025704). All 180 raw differences are in permutations.csv and
five-number summaries in groups.csv. SD reflects random shuffles on the same
sample. Correlated temperature and load variables can share information and
permutations can break physical relationships. MDI favors many candidate splits.

Signed mean contributions by observed low/high quartile, including ties, are
−.0062/−.1537 for speed, −.1586/−.0788 for torque, −.1162/+.0161 for wear,
−.0728/+.0322 for air and −.0273/−.0246 for process temperature. These
marginal summaries mask individual reversals. The high torque quartile is
less negative on average, not uniformly positive. See quartiles.csv and the
physical-value plots. No effect is a physical causal estimate.

## Local findings and uncertainty

There were 28 unique selections after combining 29 tags. All nine missed
failures had above-Train-mean wear, seven above +1.5 standard deviations.
Their mean standardized air, process, speed, torque and wear were .0418,
.1757, −.2635, .6061 and 1.6262. This reproduces the historical Step 5.1.2
profile. The earlier raw 0.50 cutoff had 44 FP, while the current decision
has 41. Nine of the highest ten current FP still combine below-average
speed with above-average torque. The Validation-only flag file was joined
by unique identities with label, one-hot and physical round-trip checks.
No global lineage scan or image information was needed.

| Group | n | Mean RF | Mean sigmoid | Tree SD | Air SHAP | Process | Speed | Torque | Wear |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| TN | 1406 | .0415 | .0064 | .1058 | −.0532 | −.0202 | −.1364 | −.1543 | −.0883 |
| TP | 41 | .7936 | .6517 | .3224 | .0526 | .0117 | .1516 | .0671 | .0077 |
| FP | 41 | .6497 | .4013 | .4056 | .0154 | −.0064 | .0633 | −.0433 | .1135 |
| FN | 9 | .3053 | .0397 | .3871 | −.0853 | −.0557 | −.1384 | −.0932 | .1948 |
| FN with TWF | 4 | .3009 | .0366 | .3522 | −.0757 | −.0266 | −.1535 | −.1899 | .2664 |
| FN with OSF | 3 | .3083 | .0360 | .4084 | −.1115 | −.0462 | −.2043 | −.1292 | .2923 |
| FN with PWF | 2 | .3098 | .0512 | .4251 | −.0651 | −.1285 | −.0093 | .1541 | −.0944 |
| Top FP | 5 | .8578 | .7904 | .2972 | .1025 | .0322 | .1630 | .1125 | −.0793 |
| Highest dispersion | 5 | .4693 | .1272 | .4768 | −.0269 | −.0584 | −.0500 | .1249 | −.0195 |

The table omits the small type terms. Average sigmoid is computed after
transforming each score. Seven TWF/OSF misses show positive wear opposed by
speed and torque. Both PWF misses show positive torque but negative wear
and temperatures. These flags describe published labels and were excluded
from prediction. The nine misses average only 32.11% of trees at or above .5.
Wide tree spread can accompany a low mean. All raw scores stay below .506439,
with calibrated scores .01287–.08946. All nine remain pending in the 10% scenario.

All five selected TP show positive speed effects. Selected TN show negative
speed, torque and wear effects. The five highest FP have positive speed and
torque effects and negative wear, distinct from the average FP. None would
be reviewed by distance at 10%. The five highest-dispersion cases include
two TN, one TP, one FP and one FN. All five are pending, including the one
overlap with the mandatory FN set. Disagreement is not an error probability.
These small selected subsets cannot estimate generalization or human accuracy.

## Reuse

The following commands are for authorized local reproduction. The last command
creates a new ignored run. It does not train a model.

```powershell
uv sync --locked --group plots --group explain
uv run --locked --group plots --group explain python -m pytest tests/prediction/ -q
uv run --locked --group plots --group explain python -m src.prediction.ai4i.evaluate_explanations --authorize-cd
```

See local cases.md, selected.csv, validation.csv, cohorts.csv and figures/
for technician notes, signed contributions, physical values, flags and ranks.
Do not commit individual outputs. For a later sensitivity protocol prioritize
speed, torque, wear and temperature relationships, including missed failures
and high-scoring false alarms. No sensitivity experiment was run here.
