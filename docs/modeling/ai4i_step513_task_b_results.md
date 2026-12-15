# AI4I Task B — Validation review experiment

[Protocol fixed before scoring](ai4i_step513_task_b_protocol.md) · 15 December 2026 · Development candidate only

**Finding.** At the 10% batch budget, distance to 0.16 sent all nine original misses
to review while keeping 34 automatic detections. This leaves 16 failures and 133
normal cases unresolved. Conditional recall is 100% on the 34 retained failures,
but automatic detection is 68% of the original 50. No reviewer outcomes exist.

## Reproduction

Run `task_b_20261215T031028510736Z` under ignored reports/ai4i/step513_local.
Code commit a4156619469f1c79c247e4ab8ac5c7565911275b. One Train-only fit of the
fixed 200-tree weighted RF (6,981 rows, 231 failures). No baseline comparison,
OOF fitting or Test access. Pinned Task A run 20261209T020820416532Z supplied
C=100, coefficient 8.502521599874305 and intercept -5.964236375404795.
All five archive digests matched. On 1,497 unique matched Validation UDI with
verified labels, max absolute error was 0.0 for both RF references, sigmoid and
tree mean. Zero decision changes at 0.16. Same four checks passed at 0.0 after
reloading without fitting. All 13 output and 17 code/configuration file hashes
in the two output and code dictionaries verified locally. All eight PNGs decoded
by the image integrity check. Test access remains prohibited.

| Local file | SHA-256 |
|---|---|
| candidate.joblib | `d7e372f2855d79fafb069697aad9ec31ea4ae12ff8c0d29c6cb0e9f0810f0a0a` |
| provenance.json | `46dd06c28f4ea3c59c4d5ea74c7ae25ae97811ccc0592c43e066b5885c14eb02` |
| uncertainty_report.json | `da8c8f1367ca296a4de70e5fda8875fd39cc17a2ff77935fddb98e922e809a6c` |
| selective_metrics.csv | `7fc4990e408480e6be0497ee056a29b90381f5d3fbd2e84f123283edbaea363a` |
| validation_uncertainty_scores.csv | `0f5f7657486ac3abde4d98cb6d4468cfdd0d416f6c4ca39e33be4e9d682504ee` |

Python 3.11.9, NumPy 2.4.6, pandas 3.1.1, scikit-learn 1.9.1, SciPy 1.17.1,
joblib 1.6.0, Matplotlib 3.11.2. Keep the local contract, provenance, original
scores, per-case ranks and missed.csv private. Figures 01–08 cover calibrated
scores, three confusion-group distributions, entropy vs dispersion, selective
risk, automatic misses and retained detections. Use figures 06–08 together.

## Indicators

| Indicator | Mean | Median | Min | Max | Mean TN | Mean TP | Mean FP | Mean FN |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Entropy | .088942 | .027653 | .025750 | .999798 | .047023 | .736744 | .847500 | .230799 |
| Tree SD | .121614 | .068245 | 0 | .483071 | .105777 | .322405 | .405642 | .387117 |
| Distance | .165052 | .157250 | .001588 | .757464 | .153587 | .491742 | .241342 | .120339 |

The nine original misses have probabilities .012872–.089458 (median .032044).
Even the closest is .070542 below the decision boundary. Their review ranks
span 35–132 for distance, 5–163 for dispersion and 102–189 for entropy.
Distance captures four at 74 cases and all nine at 149. The fifth ranks 75th,
illustrating sensitivity to capacity. Below 0.16 distance orders cases by
decreasing probability. Its success partly reflects the concentration of normal
scores near zero. This is a relative batch ordering, not evidence that all misses
sit close to the threshold or that an absolute live cutoff will transfer.

## Batch results

All TN/FP/FN/TP counts below are automatic. P and N are pending failures and
pending normal cases. Recall uses retained failures. Detection uses all 50.
Capture is the fraction of nine initial FN sent to review. Dashes indicate
zero denominators. The random comparator uses expected counts, rounded here.
No ties occurred at nonzero budget boundaries.

| Method | Budget % | Pending | Coverage % | TN | FP | FN | TP | P | N | Risk % | Recall % | Detection % | Capture % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| entropy | 0 | 0 | 100.00 | 1406 | 41 | 9 | 41 | 0 | 0 | 3.34 | 82.00 | 82.00 | 0.00 |
| entropy | 1 | 14 | 99.06 | 1406 | 33 | 9 | 35 | 6 | 8 | 2.83 | 79.55 | 70.00 | 0.00 |
| entropy | 2 | 29 | 98.06 | 1406 | 23 | 9 | 30 | 11 | 18 | 2.18 | 76.92 | 60.00 | 0.00 |
| entropy | 5 | 74 | 95.06 | 1403 | 0 | 9 | 11 | 30 | 44 | 0.63 | 55.00 | 22.00 | 0.00 |
| entropy | 10 | 149 | 90.05 | 1346 | 0 | 2 | 0 | 48 | 101 | 0.15 | 0.00 | 0.00 | 77.78 |
| entropy | 15 | 224 | 85.04 | 1273 | 0 | 0 | 0 | 50 | 174 | 0.00 | — | 0.00 | 100.00 |
| entropy | 20 | 299 | 80.03 | 1198 | 0 | 0 | 0 | 50 | 249 | 0.00 | — | 0.00 | 100.00 |
| dispersion | 0 | 0 | 100.00 | 1406 | 41 | 9 | 41 | 0 | 0 | 3.34 | 82.00 | 82.00 | 0.00 |
| dispersion | 1 | 14 | 99.06 | 1398 | 38 | 8 | 39 | 3 | 11 | 3.10 | 82.98 | 78.00 | 11.11 |
| dispersion | 2 | 29 | 98.06 | 1392 | 33 | 8 | 35 | 7 | 22 | 2.79 | 81.40 | 70.00 | 11.11 |
| dispersion | 5 | 74 | 95.06 | 1369 | 18 | 7 | 29 | 14 | 60 | 1.76 | 80.56 | 58.00 | 22.22 |
| dispersion | 10 | 149 | 90.05 | 1315 | 7 | 3 | 23 | 24 | 125 | 0.74 | 88.46 | 46.00 | 66.67 |
| dispersion | 15 | 224 | 85.04 | 1256 | 1 | 0 | 16 | 34 | 190 | 0.08 | 100.00 | 32.00 | 100.00 |
| dispersion | 20 | 299 | 80.03 | 1188 | 0 | 0 | 10 | 40 | 259 | 0.00 | 100.00 | 20.00 | 100.00 |
| distance | 0 | 0 | 100.00 | 1406 | 41 | 9 | 41 | 0 | 0 | 3.34 | 82.00 | 82.00 | 0.00 |
| distance | 1 | 14 | 99.06 | 1400 | 36 | 9 | 38 | 3 | 11 | 3.03 | 80.85 | 76.00 | 0.00 |
| distance | 2 | 29 | 98.06 | 1389 | 32 | 9 | 38 | 3 | 26 | 2.79 | 80.85 | 76.00 | 0.00 |
| distance | 5 | 74 | 95.06 | 1358 | 24 | 5 | 36 | 9 | 65 | 2.04 | 87.80 | 72.00 | 44.44 |
| distance | 10 | 149 | 90.05 | 1291 | 23 | 0 | 34 | 16 | 133 | 1.71 | 100.00 | 68.00 | 100.00 |
| distance | 15 | 224 | 85.04 | 1216 | 23 | 0 | 34 | 16 | 208 | 1.81 | 100.00 | 68.00 | 100.00 |
| distance | 20 | 299 | 80.03 | 1142 | 22 | 0 | 34 | 16 | 283 | 1.84 | 100.00 | 68.00 | 100.00 |
| random | 0 | 0 | 100.00 | 1406 | 41 | 9 | 41 | 0 | 0 | 3.34 | 82.00 | 82.00 | 0.00 |
| random | 1 | 14 | 99.06 | 1392.85 | 40.62 | 8.92 | 40.62 | 0.47 | 13.53 | 3.34 | 82.00 | 81.23 | 0.94 |
| random | 2 | 29 | 98.06 | 1378.76 | 40.21 | 8.83 | 40.21 | 0.97 | 28.03 | 3.34 | 82.00 | 80.41 | 1.94 |
| random | 5 | 74 | 95.06 | 1336.5 | 38.97 | 8.56 | 38.97 | 2.47 | 71.53 | 3.34 | 82.00 | 77.95 | 4.94 |
| random | 10 | 149 | 90.05 | 1266.06 | 36.92 | 8.1 | 36.92 | 4.98 | 144.02 | 3.34 | 82.00 | 73.84 | 9.95 |
| random | 15 | 224 | 85.04 | 1195.62 | 34.87 | 7.65 | 34.87 | 7.48 | 216.52 | 3.34 | 82.00 | 69.73 | 14.96 |
| random | 20 | 299 | 80.03 | 1125.18 | 32.81 | 7.2 | 32.81 | 9.99 | 289.01 | 3.34 | 82.00 | 65.62 | 19.97 |

At 1–2% dispersion alone catches one miss. At 10% it leaves fewer automated
false alerts than distance (7 vs 23) but also three misses. Entropy favors
scores near 0.5 and removes every automatic alert at 10%. At 15% it defers
every failure, yielding zero selective risk with undefined recall. At the same
capacity dispersion retains 16 detections with one false alarm. Distance
retains 34 detections at 10–20% with little change in false alarms.
The most promising scenario for missed-failure triage with retained detection
is distance at 10% on this batch. No unique optimum follows without operating
costs, response times and reviewer accuracy. Nine misses give coarse resolution
(11.11 percentage points each). Selection on reused Validation and the synthetic
benchmark limit generalization. No policy, threshold or model frozen.

## Local reproduction and reuse

From the project root, with the owner-local inputs and trusted run present,
use PowerShell. The last command is optional and creates a fresh result folder
without fitting. Omitting --reuse requests a fresh fit and needs separate
authorization for any future training. Never load untrusted joblib files.
The digest must come from a trusted record independent of the binary.

```powershell
uv sync --locked --group plots
uv run --locked --group plots python -m pytest tests/prediction/ -q
uv run --locked --group plots python -m src.prediction.ai4i.evaluate_uncertainty --authorize-task-b --reuse task_b_20261215T031028510736Z d7e372f2855d79fafb069697aad9ec31ea4ae12ff8c0d29c6cb0e9f0810f0a0a
```

Final local regression run passed 230 tests in 55.22 s (206 prior and 24 added).
For C–F use candidate_model.load_candidate(OUTPUT_ROOT / run_name, trusted_sha256).
The bundle contains model, versions, features, threshold and sources including
sigmoid parameters. Preserve input order and feature units. Explain the raw
forest and the scalar calibration transformation separately.
