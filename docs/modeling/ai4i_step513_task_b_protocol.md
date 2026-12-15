# AI4I 5.1.3 B — Pre-execution protocol

Development only. The target is the published synthetic benchmark's binary failure.
Keep all historical contracts and Test restrictions. Verify the five archived SHA-256
digests and development sources before and after. With explicit opt-in fit only the
historical weighted RF on Train once. Recover the train-OOF sigmoid from the pinned
Task A report. Never refit calibration. Match unique UDI sets and labels, then compare
all 1,497 Validation RF scores with both archives, sigmoid with Task A, and RF with
the mean of its 200 positive tree probabilities. Require finite scores in [0,1],
atol 1e-12 and rtol 0. This allows double-precision summation and CSV roundoff
without relaxing checks for large scores. Require identical decisions at p >= 0.16.
Stop on mismatch. Save only a verified local candidate.

## Fixed analysis choices

- Rank by descending normalized binary entropy of sigmoid p (base 2, 0 log 0 = 0),
  descending population standard deviation of raw tree probabilities (ddof 0),
  or ascending absolute distance to 0.16, separately. Apply sigmoid only to mean RF.
- At each budget b in 0, 1, 2, 5, 10, 15, 20 percent take floor(N b / 100) so the
  capacity is never exceeded. Break exact ties by ascending SHA-256 of UTF-8
  "task-b:42:<integer UDI>", then ascending UDI. No labels in ranking. Record ties.
- For each original confusion cell c, random review without replacement expects
  k c / N pending cases. Report ratios of expected counts, not expected ratios.
- Count TN, FP, FN, TP separately for retained and pending cases. Coverage is
  retained/N, selective risk is retained errors/retained, conditional recall is
  retained TP/retained failures, automatic detection and miss rates use all 50
  failures. FN capture uses the nine original misses. Undefined ratios are null
  (empty CSV fields). Pending decisions are unresolved, with no assumed recovery.
- Compare missed failures, preserved automatic detections and workload together.
  No composite score, threshold optimization or definitive policy selection.

## Scope

These are retrospective batch rankings on reused Validation. A live system would
need separately fixed cutoffs, capacity rules, measured human performance and
independent evaluation. Entropy measures predictive ambiguity, maximal at 0.5.
Distance measures decision fragility. Correlated weighted trees share training
data. Their disagreement is neither a confidence interval nor an error probability.
Data noise (aleatoric) and model knowledge limitations (epistemic) may both
contribute. These diagnostics cannot isolate them. No causal or industrial claim.
