# SCANIA — Validation-only diagnostic of four-horizon discrimination

**Status:** Public CI and owner-local real-data discrimination audit completed; scientific review pending. Official test unopened.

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


## Owner-local results — 2026-12-16

**Status:** `VALIDATION_ONLY_RISK_RANKING_COMPLETED_PENDING_REVIEW`

Owner-supplied aggregate evidence: `discrimination_audit_report.json`
(run identifier `20261216T112744663674Z`). Original validation cohort:
**5,046** vehicles, labels **4,910 / 16 / 14 / 30 / 76**.
The report authenticated the two earlier training-run/source fingerprints and
uses train-fit preprocessing only. Both base model families are frozen; **no
new model was trained**, no synthetic observations were introduced, and the
official test remained unopened. The audit used 5-fold vehicle OOF
calibration, 1,000 paired class-stratified bootstrap samples and took
**33.535 seconds**.

The previously completed public SCANIA CI passed **135/135 on Ubuntu** and
**135/135 on Windows**; those public fixtures are not this real-data run.

### Real validation discrimination

ROC-AUC and AP: larger is better. AP (the reported PR-AUC statistic) depends
on the event frequency, so the number of positive vehicles is shown for
every published horizon. All rows below reuse the exact same validation
cohort and held-out-fold design.

| Horizon (anonymized units) | Events / vehicles | No-feature ROC-AUC | No-feature AP | Terminal Cox ROC-AUC / AP | Terminal Weibull ROC-AUC / AP | Random Cox ROC-AUC / AP | Random Weibull ROC-AUC / AP |
|---|---:|---:|---:|---:|---:|---:|---:|
| 6 | 76 / 5,046 | 0.4947 | 0.0149 | **0.7203 / 0.0387** | 0.7133 / 0.0361 | 0.6943 / 0.0313 | 0.7000 / 0.0326 |
| 12 | 106 / 5,046 | 0.4962 | 0.0209 | **0.6914 / 0.0423** | 0.6825 / 0.0396 | 0.6664 / 0.0355 | 0.6727 / 0.0367 |
| 24 | 120 / 5,046 | 0.4933 | 0.0234 | **0.6943 / 0.0465** | 0.6847 / 0.0438 | 0.6719 / 0.0410 | 0.6777 / 0.0422 |
| 48 | 136 / 5,046 | 0.4971 | 0.0268 | **0.6843 / 0.0487** | 0.6773 / 0.0463 | 0.6668 / 0.0442 | 0.6716 / 0.0455 |

All **16 candidate-horizon** comparisons against the no-feature reference
have positive point differences for both ROC-AUC and AP; the **pointwise
conditional paired-bootstrap 95% intervals are strictly above zero** for
both metrics in all 16 comparisons. Their reported bootstrap-above-zero
fractions equal 1.000. These are **descriptive exploratory intervals, not
multiplicity-adjusted significance claims**. In particular, the reference
has near-constant fold-fit class-frequency scores with many exact ties;
ROC-AUC near 0.5 is an appropriate ranking comparator but its top-k
membership is tie-policy-dependent.

**Highest observed aggregate ranking metric across these four candidates:**
terminal-landmark Cox PH Power on all four horizons. It is **not an
approved model winner**: no direct paired Cox-versus-Weibull or
terminal-versus-random bootstrap intervals were generated by this report,
and model-selection after viewing validation introduces optimism.

### Operational top-k capture remains modest

| Horizon | Event prevalence | Terminal Cox top 1% events / 51 vehicles | Terminal Cox top 5% events / 253 vehicles | Random Weibull top 5% events / 253 vehicles |
|---|---:|---:|---:|---:|
| 6 | 1.51% | 4 / 51 | 10 / 253 | 11 / 253 |
| 12 | 2.10% | 4 / 51 | 10 / 253 | 12 / 253 |
| 24 | 2.38% | 4 / 51 | 11 / 253 | 15 / 253 |
| 48 | 2.70% | 4 / 51 | 11 / 253 | 15 / 253 |

At horizon 6, terminal Cox captures 4 of 76 events by prioritizing the
top **51 vehicles**: precision 7.84%, recall 5.26%, lift 5.21× over
observed prevalence. **72 of 76 events are outside that top 1%**.
At horizon 48, terminal Cox's top 5% captures 11 of 136 events
(8.09% event recall); random Weibull's top 5% captures 15 of 136
(11.03% recall). Ranking and intervention capacity are not the same
target; the 5% numerical difference alone is not a paired significance test
and no real inspection costs/benefits are supplied.

### Scientific interpretation and decision

**Evidence of discrimination is present**, conditional on this original
validation cohort and frozen model/calibrator design. A weak global
probability-loss result can coexist with useful event ordering. However:

1. The **PR #89 global model-versus-null NLL-and-Brier acceptance gate
   remains failed (0/4 candidates)**. Better ROC-AUC/AP does **not**
   repair unproven calibrated probability quality.
2. Top-k event precision is still low in absolute terms because the
   measured event prevalence is only 1.5–2.7%; a risk-ranked list should
   not be described as a reliable failure diagnosis.
3. Rare classes 1 and 2 have just 16 and 14 observations; OOF uncertainty
   intervals fix class counts and model predictions, not model/refit
   uncertainty. Multiple inspected horizons/candidates are unadjusted.
4. Model ranking and selected-horizon top-k ordering are not uniformly
   identical. Any operational target needs predeclared false-alarm cost,
   review capacity, risk threshold and calibration plan **before** final
   model selection.
5. This is interval-defined recorded Component X repair/replacement,
   **not exact failure date or physical RUL**.

**Decision:** record a genuine *exploratory internal ranking signal*, but
**no model selection, no parameter freeze, no official test opening,
no production-readiness declaration and no automatic merge**.

Recommended next scientific stage: a predeclared calibration/risk-ranking
acceptance protocol with the collaborator, a directly paired comparison
between the leading candidates at an agreed event horizon, and a
capacity-dependent false-positive/true-positive tradeoff. Separately,
audit integration readiness of AI4I, SCANIA, Kaggle images and rights-cleared
RAG, without assuming shared physical machine identity.
