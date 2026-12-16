# SCANIA — Paired ranking and inspection-capacity sensitivity

**Status:** Implemented in draft follow-up; public CI and owner-local audit to be verified. **No final model selected, no freeze, official test unopened.**

## 1. Scientific context

On 2026-12-16, PR #89's original-data cross-fitted validation reported that
**none of four calibrated candidates surpassed a no-feature fold-trained
class-prevalence reference simultaneously on interval NLL and multiclass
Brier**. Its owner-local report status was
`VALIDATION_ONLY_REVIEW_REQUIRED_NO_CANDIDATE_BEATS_NULL_ON_BOTH_LOSSES`.

PR #90 subsequently demonstrated **exploratory internal event-ranking
discrimination** above that no-feature reference at all four published
anonymized horizons. Terminal Cox PH Power had the highest observed ROC-AUC
and AP in all four horizon-specific tables, but that audit did **not**
compute directly paired Cox-vs-Weibull or terminal-vs-random bootstrap
intervals. Its top-k event-capture counts were not uniformly aligned with
aggregate ROC-AUC/AP rankings.

**This follow-up explicitly preserves both findings.** It cannot overrule
the failed global probability-quality gate or support final testing.

## 2. Candidate comparisons and review capacities

Use exactly the four authenticated frozen models, with deterministic original
validation vehicle-level 5-fold OOF Power calibration:

- Terminal Cox PH Power.
- Terminal Weibull AFT Power.
- Random original landmark Cox PH Power.
- Random original landmark Weibull AFT Power.

At anonymized event-by-boundary horizons **6, 12, 24 and 48**, compare
**all six unordered candidate pairs** (not only a cherry-picked preferred
pair). Each contrast is explicitly *left minus right*. A positive delta
favors the left candidate for **ROC-AUC, average precision, or top-k
observed event capture**, because higher values are better.

The report includes event counts, ROC-AUC, AP and the ability to capture
observed events when inspecting the top **1%, 5%, or 10%** of the original
validation cohort. Each capacity reports:

- Number of review slots.
- Observed events captured and non-events among reviewed vehicles.
- Precision / recall / lift in the full original cohort.
- Paired differences in captured events and recall.

**These three review capacities are illustrative workload scenarios, not
approved maintenance policies or cost-optimized thresholds.** Exact risk-score
ties are broken using the stable original vehicle-row order. This ranking
tie convention does not establish a physical inspection priority.

## 3. Paired uncertainty computation

One deterministic **1,000-replicate, class-stratified vehicle bootstrap**
is drawn from original observed validation vehicles. The identical
vehicle multiplicities are used for each candidate, comparison, horizon
and review capacity.

The code uses tie-aware, vectorized weighted ROC-AUC / AP calculations
from PR #90. It also computes top-k event capture using sorted,
cumulative vehicle multiplicities, with no explicit expansion of
1,000 × 5,046 sampled observations into a separate giant row table.
Unit tests compare the weighted result against explicit row-resampling,
both with and without exact score ties. Reports include percentile 95%
intervals and the **descriptive** proportion of replicate differences
favouring the left candidate.

Statistical restrictions: **all intervals are pointwise and unadjusted**,
and the sample is not an independent test. The same class distribution,
frozen models and held-out-fold predictions remain fixed. No base-model
refitting, calibration-fold reassignment, unknown deployment prevalence
or selected-candidate multiplicity is included. Since this analysis was
designed after inspecting PRs #89 and #90, all contrasts are **post-hoc
exploratory**, not pre-registered confirmatory tests.

## 4. Run locally

From the repository root, with original owner-local SCANIA files and
Python 3.11.9:

    uv run --locked --python 3.11.9 --group dev python -m py_compile scripts/scania_paired_ranking_capacity.py
    uv run --locked --python 3.11.9 --group dev python -m pytest -q tests/prediction/test_scania_paired_ranking_capacity.py
    uv run --locked --python 3.11.9 --group dev python -m scripts.scania_paired_ranking_capacity

Default authentic inputs are pinned to the same two already trained runs
and audit paths used in PRs #89 and #90. The script refuses unexpected
cohort sizes/class counts, mismatched saved training features or source
fingerprints, failed OOF calibration or non-Git-ignored output paths.

The aggregate report is saved as:

    data/processed/scania_paired_ranking_capacity_v1/<UTC-run-id>/paired_ranking_capacity_report.json

Share **only this aggregate JSON**, not source CSVs or individual vehicle
predictions. The official SCANIA test is not opened, and no synthetic
experimental observations are used.

## 5. Scientific acceptance protocol: remaining open questions

### A. Model validity and prediction task

The recorded class is an interval-censored Component X repair/replacement
proxy, not a verified physical failure time. The event horizons refer to
anonymized time-step units. No extrapolation to days, hours, or exact RUL
is allowed without independent physical mapping.

Before any definitive operational model is accepted, collaborators must
document the intended action (inspect, investigate, replace or maintain)
and whether **event ranking** or **calibrated absolute event probability**
matters for that action. Current evidence supports exploring ranking but
does **not** validate absolute probability estimates.

### B. Meaningful success criteria

A *future*, prospective acceptance protocol must be approved **before**
new model selection and before official test access. At minimum, specify:

1. A primary event horizon and a legitimate review capacity / workload
   selected from operational needs, **not from whichever validation result
   is numerically largest**.
2. A no-feature control and a prospective skill criterion for both
   calibration quality and ranking, or an explicitly justified ranking-only
   objective that will not be misrepresented as probabilistic maintenance
   forecasting.
3. Handling of class imbalance, interval censoring, confidence intervals,
   multiple comparisons, and uncertainty from model/calibrator fitting.
4. Costs and practical consequences of inspection workload and missed
   events, **measured from real context**, not invented penalty numbers.
5. A versioned release model/calibrator/provenance artifact that cannot be
   altered by results from the final test.
6. Audit of whether the published **official test** includes usable
   event labels; an independent evaluator with an enforceable single-use
   lock. If labels do not exist, do not fabricate test performance.

### C. Integration gate — explicitly separate

AI4I, SCANIA, Kaggle machine photographs and a rights-cleared RAG corpus
are independent evidence sources unless a verified device-level link
exists. Do not join their labels as one physical machine history.

Decision Support, Dashboard, RAG evidence validity and integrated UI/API
workflows still need separate real-data and end-to-end verification. This
follow-up only audits the SCANIA model-selection science; it does not
implement or claim the full application.

**Current decision: exploratory analysis only. NO model winner, NO freeze,
NO official test access, NO claimed integrated dashboard and NO automatic
merge of the stacked PRs.**
