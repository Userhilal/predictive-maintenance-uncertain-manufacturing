# SCANIA — Validation-only diagnostic of four-horizon discrimination

**Status:** Implementation drafted; GitHub CI and owner-local real-data audit required.

## Context

The 2026-12-16 owner-local PR #89 report established that **none of four
Power-calibrated Cox PH / Weibull AFT candidates** met the exploratory paired
NLL-and-multiclass-Brier gate against an out-of-fold, no-feature class-frequency
baseline. Source class counts were **4,910 / 16 / 14 / 30 / 76**
(5,046 vehicles). This must remain a documented negative result.

This follow-up does **not** change the outcome of that gate. It asks the
narrower, exploratory question: do these frozen base survival models assign
higher risk to vehicles that actually experience the observed Component X
repair/replacement proxy within one of the four published anonymized intervals?

## Design

- Original schema-audited SCANIA validation cohort, exactly **one last
  supplied readout per vehicle**; do not access original test files.
- Two separately authenticated training designs: terminal original readout
  and pseudo-random **original** training readout (never fabricated).
- Frozen Cox PH and Weibull AFT models under both designs, four candidates.
- Identical deterministic **five-fold vehicle-level out-of-fold calibration**
  for each candidate, using the same fit-only scaling contract.
- A **five-fold, no-feature class-prevalence** reference estimated from each
  fold's complement, never from the corresponding held-out vehicles.
- Risk-by-horizon equals the sum of probability mass for labels representing
  a repair/replacement within **6, 12, 24 and 48** anonymized time-step units.

At each horizon report event count and prevalence, **ROC-AUC, average
precision (AP, often called PR-AUC)** and ranking capture in the top 1%, 5%
and 10% of vehicles:

- precision@k;
- event recall@k;
- lift over the observed cohort event prevalence;
- a warning when exact predicted-score ties cross the top-k boundary.

The top-k tie convention uses the original stable vehicle-row order for
descriptive reproducibility, not an externally justified physical priority.
A reported top-k performance difference may be sensitive to the tie policy.

## Efficient paired uncertainty audit

For each published horizon, create the original **1,000 class-stratified
paired vehicle bootstrap** samples. Every model and the no-feature reference
uses **identical resampled vehicle multiplicities**.

ROC-AUC and average precision bootstrap calculations use a vectorized,
tie-aware weighted implementation matched against explicit scikit-learn
row-resampling in public tests. For each candidate, report its ROC-AUC/AP
minus no-feature-reference point difference, paired percentile 95% interval,
and a **descriptive** bootstrap fraction above zero.

Larger ROC-AUC and AP are better. No automatic model winner or model
acceptance rule is derived from these exploratory diagnostics.

**Limitations:** intervals are conditional on already fitted base models,
fixed calibrated OOF predictions and fixed interval-class counts. They do
not incorporate calibration-refitting, base-model-training, class-prevalence
or fold-assignment uncertainty. Results are not simultaneous multiple-test
intervals (four candidates × four horizons × two metrics); comparisons
were added only after inspecting the original global skill failure, so
they should be treated as exploratory rather than confirmatory. AP depends
strongly on the underlying event frequency; report prevalence alongside AP.

Classes 1 and 2 have only 16 and 14 observed vehicles. No score implies
physical RUL or an operationally verified maintenance decision.

## Owner-local execution

From the project root, on branch `feat/scania-discrimination-audit`:

    uv run --locked --python 3.11.9 --group dev python -m py_compile scripts/scania_discrimination_audit.py
    uv run --locked --python 3.11.9 --group dev python -m pytest -q tests/prediction/test_scania_discrimination_audit.py
    uv run --locked --python 3.11.9 --group dev python -m scripts.scania_discrimination_audit

Run on the owner's same authenticated 2026-12-16 terminal and random
original-landmark model directories; no model retraining. The default
is 1,000 paired bootstrap replicates. The report is written under a
Git-ignored path and contains only aggregate metrics:

    data/processed/scania_discrimination_audit_v1/<UTC-run-id>/discrimination_audit_report.json

Only share the aggregate JSON report. Never upload the original CSV data
or per-vehicle predictions.

## Review and release gates

1. Python compilation and mandatory public CI on Ubuntu and Windows.
2. Owner-local risk ranking audit and evidence that original model/source
   hashes are unchanged.
3. Assess whether the models discriminate better than the no-feature
   benchmark at each horizon, and whether AP/lift remain meaningful relative
   to observed event prevalence and tied-score behavior.
4. Keep the **global NLL/Brier failure from PR #89 visible**: ROC/AP skill,
   even if observed, does not overturn an unpassed pre-test probability
   skill gate or establish deployable calibration.
5. Require collaborator review and an explicit new acceptance design before
   any new model training, freeze or official test opening.
6. Continue separate RAG, AI4I, Images, Dashboard and Decision Support
   integration checks; datasets must **not** be treated as measurements of
   the same underlying machine without verified linking evidence.

**No Freeze. No Official Test. No fabricated data. No automatic merge.**
