# AI4I E — Paired measurement sensitivity on Validation

[Prespecified protocol](ai4i_step513_task_e_protocol.md) · 15 December 2026
· [Proposal for F](ai4i_step513_task_f_proposal.md)

## Scope and evidence

The verified B candidate was reloaded once for the experiment. No new fit,
calibration, threshold change or Test access. Historical prediction, tree-mean,
C/D indicator and physical zero-shift checks all had maximum absolute error
0 at atol 1e-12, rtol 0. The tracked C/D report was reviewed and contains
aggregate summaries without individual records or case explanations.

Local folder `reports/ai4i/step513_local/task_e_20261215T034359901551Z`.
Execution commit ff3e88995a1b8a85884860e81a23327a254acd81.
Local regression suite with both groups passed 254 tests in 37.88 s with
three pre-existing SHAP palette warnings. All 15 output and 29 source,
protocol, environment and test file digests were checked.

| File | SHA-256 |
|---|---|
| provenance.json | `1962cd28da226caff5054baea6ed224a173ae043a6d881a05dd9b4b3665aa9de` |
| report.json | `7f7ccb5c4236c9dd77bb88482343a4035b6120b6589f51a68794446265ba308d` |
| scenarios.csv | `aaab5893f1f3c3de98c6ade19be4e21793922d44458956dbcaac73f929732f94` |
| reviews.csv | `5c779364052da9d013a2c0e091ea913db98a428797c2c20b2fd9177da4312086` |
| shap.csv | `ffa2a43437211d89723e475f822bca2191d6af68bff467c0deccfbe006e25b7f` |

For authorized reproduction from the root, the final command creates a new
ignored folder. Preserve the original preflight inputs and Git history.

```powershell
uv sync --locked --group plots --group explain
uv run --locked --group plots --group explain python -m pytest tests/prediction/ -q
uv run --locked --group plots --group explain python -m src.prediction.ai4i.evaluate_robustness --authorize-e
```

## Validity and denominators

43 scenarios × 1,497 observations gave 64,371 possible pairs. There were
64,231 valid comparisons. All 140 invalid row-scenario combinations had
negative wear. These are repeated uses of Validation, not independent runs.
For −1, −5, −10 minutes and multichannel jitter respectively, exclusions
were 15, 37, 76 and 12, leaving 1,482/50, 1,460/49, 1,421/47 and 1,485/50
rows/failures. All other scenarios retained 1,497/50. Original counts and
metric deltas use the matched subset in each scenario. No clipping.
Original Validation was inside all five Train ranges and the observed thermal
gap. Common +1 K placed 74 rows beyond at least one Train marginal range.
Air −1 K or process +1 K put 243 outside the empirical thermal gap. These
cases stayed in the analysis. Marginal checks cannot verify joint support.

## Predictive sensitivity

Equal-weight means over both directions and three levels per variable.
Columns RF through distance are mean absolute changes. The final column
averages decision change percentages. Rankings depend on the chosen scales.

| Variable | RF | Sigmoid | Entropy | Tree SD | Distance | Changed % |
|---|---:|---:|---:|---:|---:|---:|
| Speed | .02070 | .01223 | .02118 | .02231 | .00844 | 2.037 |
| Air | .01289 | .00873 | .01437 | .01845 | .00662 | 1.381 |
| Process | .01108 | .00689 | .01134 | .02022 | .00605 | .924 |
| Torque | .00840 | .00517 | .01014 | .01013 | .00444 | .768 |
| Wear | .01076 | .00437 | .01176 | .01058 | .00357 | .825 |

High global importance does not imply large responses to small shifts.
Torque ranked second in C/D but fourth for calibrated drift. Even speed
−1% and +1% changed 18 and 13 decisions. For reciprocal scenarios the sign
below is the speed change, with torque divided by the speed multiplier.

| Scenario | N | Up / down | TP / TN / FP / FN | AP | Brier | Recall | Precision | F2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Original | 1497 | 0 / 0 | 41 / 1406 / 41 / 9 | .73358 | .01628 | .82 | .5000 | .7270 |
| Speed −5% | 1497 | 55 / 11 | 42 / 1363 / 84 / 8 | .46181 | .02612 | .84 | .3333 | .6442 |
| Speed +5% | 1497 | 1 / 36 | 24 / 1424 / 23 / 26 | .47133 | .02390 | .48 | .5106 | .4858 |
| Reciprocal −5% | 1497 | 75 / 7 | 44 / 1341 / 106 / 6 | .47694 | .02946 | .88 | .2933 | .6286 |
| Reciprocal +5% | 1497 | 4 / 47 | 20 / 1428 / 19 / 30 | .44750 | .02547 | .40 | .5128 | .4184 |
| Jitter | 1485 | 8 / 14 | 36 / 1395 / 40 / 14 | .66765 | .01848 | .72 | .4737 | .6522 |

Reciprocal −5% gave the most decision changes (82/1497). Mean, median,
95th percentile and maximum absolute shifts were .057867, .006429, .328230,
.884878 for RF and .035103, .000176, .252522, .888124 for sigmoid.
The calibration compresses many small scores while some large shifts remain.
Across scenarios AP ranged .44750–.74948, Brier .01587–.02946 and F2
.41841–.74074. Incidental improvements are not proposed corrections.
See scenarios.csv for all paired deltas and exclusions.csv for invalid cases.

## Uncertainty, review and priority cases

Worst top-149 Jaccard was .4752 for entropy, .4258 for tree SD and .4680
for distance, all under reciprocal −5%. Even small absolute shifts may
reorder many low scores. The two exploratory distance policies gave these
ranges across 43 scenarios, relative to matched original cases.

| Metric | Batch 149 | Fixed distance ≤ .15076093003084715 |
|---|---:|---:|
| Pending | 149 | 105–218 |
| Intersection | 95–146 | 96–146 |
| Jaccard | .4680–.9605 | .4280–.9605 |
| Entries / exits | 3–54 / 3–54 | 2–108 / 3–49 |
| Automatic TP / FN | 15–41 / 0–14 | 15–40 / 0–15 |
| Pending failures | 9–23 | 10–24 |
| Scenarios retaining all nine initial FN | 28 | 30 |
| Scenarios with any automatic miss | 19 | 16 |

For speed +5% both lists retained all nine historical FN but missed 13
other failures automatically. For reciprocal +5%, batch gave 15 automatic
detections, 14 misses and 21 pending failures. Fixed gave 15, 15 and 20.
Only the batch enforces a hard capacity. Full original list overlaps and
matched overlaps are both available in reviews.csv.

The nine initial FN contributed 387 paired instances, with 16 crossings to
alert across four distinct cases. Of these 387, batch left 367 pending,
9 automatically alerted and 11 missed. Fixed gave 372, 8 and 7 respectively.
The top five FP remained alerts in 191/215 comparisons. Each policy sent
18/215 to review and left 190 automatic false alerts and seven automatic
normal decisions. Distance alone therefore misses confident false alerts.
A pending case is never counted as recovered.

## Explanation stability

14 high-amplitude scenarios on 28 C/D cases yielded 391/392 valid pairs
(one negative wear at −10 min). The reference remained .500459819510099
and the maximum raw RF class-one additivity error was 3.67e-15 or less.
The 8-feature L1 sum captures changes even if signed contributions cancel.

| Subset | Pairs | Mean L1 | Dominant retained | Same top 3 set | Same top 3 order |
|---|---:|---:|---:|---:|---:|
| Selected | 391 | .13603 | 83.63% | 76.98% | 59.85% |
| Initial FN | 126 | .09018 | 88.10% | 80.95% | 71.43% |
| Highest FP | 70 | .21308 | 67.14% | 70.00% | 40.00% |

There were 200 sign reversals away from zero and 22 involving a magnitude
≤1e-4 across 3,128 feature comparisons. At least one material reversal
occurred in 139 pairs. Mean L1 was greatest for reciprocal shifts (.2255)
and smallest for wear (.0508). Mean top-three overlap was .9199. Local
ranking is less stable for the five highest FP. TreeSHAP explains raw RF,
not additive sigmoid effects or mechanical causation. See shap.csv for
feature changes and paired.csv for scores, rankings and empirical flags.

The single jitter realization cannot infer field error rates. The synthetic
benchmark, reused Validation, small failure count, hypothetical measurement
biases, uncertain correlations and selected explanation cases preclude
independent or industrial robustness claims. The tracked report contains
aggregate evidence only. All individual files and eight plots stay local.
