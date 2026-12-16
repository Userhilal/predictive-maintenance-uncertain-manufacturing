# SCANIA — Paired ranking and inspection-capacity sensitivity

**Status:** Public cross-platform CI and owner-local paired ranking audit completed; scientific collaborator review pending. **No final model selected, no freeze, official test unopened.**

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


## 6. Owner-local real-data results — 2026-12-16

**Completed authentic validation run** (UTC `20261216T114200327537Z`):
`VALIDATION_ONLY_PAIRED_RANKING_COMPLETED_REVIEW_REQUIRED`.

Original aggregate JSON (kept owner-local and Git-ignored):
`data/processed/scania_paired_ranking_capacity_v1/20261216T114200327537Z/paired_ranking_capacity_report.json`.

- **5,046** schema-audited original validation vehicles; exact class counts **4,910 / 16 / 14 / 30 / 76**.
- Four authenticated frozen base-model candidates with identical underlying training-source hashes, original train-fit preprocessing, and stratified **5-fold** out-of-fold power calibration.
- **All six** direct candidate pairs at **6, 12, 24 and 48** anonymized horizon boundaries.
- **1,000** paired, class-stratified vehicle-bootstrap resamples; exact same weights reused across pairs, horizons and capacities.
- **61.5 seconds** reported runtime. No new base-model training, fabricated rows, original data mutation, exported vehicle-level predictions or official test access.
- Public SCANIA implementation verification: **149 passed on Ubuntu and 149 passed on Windows**. GitHub CI does not have the private real-data report.

### 6.1 ROC-AUC / Average Precision (AP) — descriptive point estimates

| Horizon | Events / 5,046 | Terminal Cox ROC / AP | Terminal Weibull ROC / AP | Random Cox ROC / AP | Random Weibull ROC / AP |
|---|---:|---:|---:|---:|---:|
| 6 | 76 | **0.7203 / 0.0387** | 0.7133 / 0.0361 | 0.6943 / 0.0313 | 0.7000 / 0.0326 |
| 12 | 106 | **0.6914 / 0.0423** | 0.6825 / 0.0396 | 0.6664 / 0.0355 | 0.6727 / 0.0367 |
| 24 | 120 | **0.6943 / 0.0465** | 0.6847 / 0.0438 | 0.6719 / 0.0410 | 0.6777 / 0.0422 |
| 48 | 136 | **0.6843 / 0.0487** | 0.6773 / 0.0463 | 0.6668 / 0.0442 | 0.6717 / 0.0455 |

Terminal Cox ranks first by both global ranking metrics at each published
horizon **as an observed validation point estimate only**. It is not an
accepted model selection or a prospective, adjusted inference.

### 6.2 Directly paired Terminal Cox minus Terminal Weibull

Positive difference favours Terminal Cox for ROC-AUC and AP.

| Horizon | ROC-AUC Δ [95% paired interval] | AP Δ [95% paired interval] |
|---|---|---|
| 6 | +0.00702 [−0.00283, +0.01648] | **+0.00264** [+0.00089, +0.00944] |
| 12 | +0.00888 [−0.00004, +0.01757] | **+0.00274** [+0.00132, +0.00787] |
| 24 | **+0.00965** [+0.00138, +0.01726] | **+0.00276** [+0.00135, +0.00746] |
| 48 | +0.00705 [−0.00135, +0.01442] | **+0.00246** [+0.00117, +0.00661] |

The unadjusted paired **AP differences** are positive with intervals above
zero at all four horizons; for **ROC-AUC**, only horizon 24 has an
entirely positive pointwise interval. This distinction matters. These are
post-hoc, repeated validation comparisons with no familywise multiplicity
correction: they do not establish that Cox is the universal best model.

All four Random-original Weibull-versus-Random-original Cox direct ROC
and AP intervals favour Weibull, though the observed between-training-
landmark differences usually have ROC intervals crossing zero. Thus
**the better base-model family can depend on the training design.**

### 6.3 Inspection-capacity tradeoff

Each entry counts **observed repair/replacement events** among the top-ranked
vehicles. The remaining reviewed vehicles were non-events in the available
validation labels; no economic inspection cost has been measured.

| Horizon | All observed events | Top 1% (51 vehicles): Terminal Cox / Random Weibull | Top 5% (253 vehicles): Terminal Cox / Random Weibull | Top 10% (505 vehicles): Terminal Cox / Random Weibull |
|---|---:|---:|---:|---:|
| 6 | 76 | 4 / 2 | 10 / 11 | 16 / 16 |
| 12 | 106 | 4 / 2 | 10 / 12 | 20 / 18 |
| 24 | 120 | 4 / 3 | 11 / 15 | 23 / 21 |
| 48 | 136 | 4 / 3 | 11 / 15 | 23 / 22 |

At horizon 48 and a 5% workload, Random Weibull captures **15/136
(11.03%)** events while Terminal Cox captures **11/136 (8.09%)**.
Terminal-Cox-minus-Random-Weibull captured-event delta is **−4**;
the paired 95% interval is approximately **[−9.03, +1]** and crosses
zero. The 5% workload point differences at 6, 12 and 24 also have paired
intervals crossing zero. This is **not** persuasive evidence that either
candidate improves event capture at 5% capacity.

At horizon 48, Terminal Cox top-10% captures **23/136 (16.91%)**
events, leaving 113 events outside the reviewed 505 vehicles. Even the
higher-risk list misses most recorded events under this restricted workload.

**No single model dominates all workloads and all metrics.** ROC/AP
aggregate ranking does not define which operational capacity a user can
afford, nor a valid maintenance action.

### 6.4 Scientific interpretation / decision

The paired audit confirms **relative differences in exploratory internal
ranking**, while demonstrating **uncertain practical capture gains at fixed
inspection capacity**. No actual capacity constraints, labor cost,
equipment downtime cost, service costs or intervention utility were supplied.
The three capacity percentages are hypothetical review workloads, not a
measured operations policy.

**Crucially unchanged:** PR #89's pre-test probability-quality gate failed:
**0/4** fitted candidates jointly beat the fold-fit no-feature benchmark
on both interval NLL and multiclass Brier. Direct ROC/AP comparisons cannot
reverse that finding. With severe class imbalance, limited rare-class
support, many post-hoc comparisons and conditional resampling, it would be
scientifically premature to declare a model winner or deployment readiness.

**Decision recorded:**
- **NO final model winner, NO parameter freeze, NO official test opening.**
- Keep this PR a **draft**, stacked on PR #90, awaiting collaborator review.
- Before any future acceptance rule, define the real action, prioritised
  horizon, observed inspection capacity, measurable cost/benefit assumptions,
  a predefined model-vs-baseline skill criterion and uncertainty/multiplicity
  handling.
- Independently review model probability calibration and preserve the
  negative baseline result. No fabricated costs or observations.
- Keep AI4I, SCANIA, photographs and RAG as independent evidence sources
  without asserting a real shared machine identifier; implement/verify
  Dashboard, Decision Support and end-to-end links separately.

All reported time horizons are **anonymized SCANIA steps**, not physical
hours/days. The published outcome is a recorded Component X
repair/replacement proxy, not an independently verified exact failure time.
