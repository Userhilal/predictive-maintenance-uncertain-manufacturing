# SCANIA — One-command pre-test selection and integration readiness gate

**Status:** Public implementation, owner-local execution pending. **No model freeze. No official test evaluation.**

## Why this is a gated workflow, not an automatic final release

The owner has already trained both kinds of original-data survival models:
- Terminal training landmark: `data/processed/scania_rul_v1/20261215T234934677787Z`.
- Pseudo-random **actual-row** training landmark: `data/processed/scania_rul_random_landmark_v1/20261216T110204006015Z`.

The random-landmark run's subsequent validation script also completed, but its
aggregate numerical results have not yet been scientifically compared with
the terminal-landmark run.

**The official SCANIA test partition must not be opened merely because a training command exited successfully.** The repository has not established a complete independent test-label availability audit, official test scoring contract, signed freeze protocol or tested "evaluate once" lock. There is no legitimate automatic final-test stage to call yet.

Furthermore, the original validation cohort is 4,910 / 16 / 14 / 30 / 76
vehicles across classes 0–4 (5,046 total). This can make a seemingly good
calibrated multiclass Brier score little better than a no-feature
prevalence-only predictor. On the observed cohort, the **in-sample**
constant-frequency reference would have multiclass Brier about 0.052898 and
NLL about 0.154826. These are NOT leak-free evaluation figures: the script
therefore computes **proper 5-fold out-of-fold training-frequency-only
predictions** before comparing them to any trained model. It uses only the
calibration-training folds' labels for each held-out vehicle's null forecast.

## One command, one authenticated validation comparison

Run from the project root on the follow-up GitHub branch using Python 3.11.9:

    uv run --locked --python 3.11.9 --group dev python -m pytest -q tests/prediction/test_scania_release_readiness.py
    uv run --locked --python 3.11.9 --group dev python -m scripts.scania_release_readiness

The runner:

1. Rechecks the original validation schema audit, SHA-256 source fingerprints,
   5,046 vehicle-ID alignment and the 105 sensor columns.
2. Loads the two **already trained**, authenticated terminal/random candidate
   model artifacts; refuses duplicate identical models or mismatched original
   training source hashes.
3. Uses each training run's saved **training-fit** feature preprocessing,
   never estimates medians, means or scales on validation.
4. Generates the identical 5-fold vehicle-level out-of-fold validation
   predictions for four **Power-calibrated** candidates:
   terminal Cox PH; terminal Weibull AFT; random-landmark Cox PH; random-
   landmark Weibull AFT. Each has an intercept-only counterpart retained for
   aggregate reference.
5. Independently generates a **prevalence-only, no-feature five-fold OOF**
   baseline trained only on each fold's fit-class frequencies. No validation
   label is used to construct its own forecast.
6. Reuses one 1,000-replicate class-stratified paired vehicle bootstrap across
   the candidate-versus-null, random-versus-terminal and Cox-versus-Weibull
   comparisons. Reports interval NLL, multiclass Brier and horizon-specific
   losses and absolute calibration-rate gaps at 6, 12, 24 and 48 anonymized
   time-step units.
7. **Fails closed** if any candidate's power calibration fails in any fold,
   optimizer hits a boundary, training provenance mismatches, or the test
   protection contract is violated.
8. Applies an **exploratory internal gate**: a candidate only clears the
   no-feature benchmark if **both** its interval NLL and multiclass Brier
   paired 95% percentile intervals, versus the fold-fit no-feature baseline,
   are strictly below zero.
9. Lists candidates that clear that gate, for **review**. It does **not**
   automatically select or deploy a winner, freeze calibration parameters,
   change a protected release branch, read the official test, or claim an
   end-to-end application is operational.

Results are saved as aggregate JSON, with no vehicle-level probabilities:

    data/processed/scania_release_readiness_v1/<UTC-run-id>/scania_pretest_selection_report.json

The entire output directory is required to be Git-ignored and is never pushed
to GitHub. Original raw SCANIA CSV data stay owner-local.

### Important limitations

- This is a model/candidate **selection audit** on the same validation cohort.
  Multiple candidate selection on validation may be optimistic; report intervals
  are descriptive, pointwise and unadjusted.
- The bootstrap does not resample model training or calibrator fitting; PR #87
  separately audits fold-assignment sensitivity and PR #88 audits empirical
  class-count fluctuation.
- The random-landmark training row is an original observed row, not a synthetic
  sensor record; uniform selection is an approximation to the publisher's
  validation sampling.
- Passing the no-feature gate is **necessary here, but not sufficient** for
  scientific acceptance, external transportability, or official test opening.
- Model outputs estimate probability of a recorded Component X repair/replacement
  proxy across the published anonymized horizons, **not exact physical RUL**.

## Freeze and independent official test — explicit stop conditions

**Freeze currently blocked.** An approved release needs all of:
- Completed model-selection report and scientific review, including no-feature
  baseline, class-conditional results, model comparison and landmark shift.
- A recorded choice of a single model/training-run identifier and one selected
  calibrated parameter pair, fitted only from allowed calibration data.
- A **signed/versioned** immutable freeze manifest containing code version,
  preprocessing source, feature order, training data and parameter hashes,
  four supported horizons, calibration method, labels semantics and acceptance
  rationale. None of these is claimed to be completed by this script.
- A separate test schema/label accessibility audit and official **single-use**
  evaluator with a verified lock to prevent hidden test-driven iteration.

Only after the above may the official test be evaluated **once**. If the
publisher's test labels are unavailable, report test metrics as
**unavailable**; never fabricate labels or claim a computed score.

## What "integration" can and cannot mean here

Already represented by code: three-source independent-evidence catalog,
AI4I modeling, SCANIA survival/censoring baselines, RAG lexical software
components and a Vision exploratory component. These are **different datasets
with no common physical machine identifiers**. No join can attribute the
Kaggle image, AI4I outcome and SCANIA readout to one real machine.

Separate components that still require explicit evidence and implementation:
- **RAG**: authentic rights-cleared technical/company PDF/image corpus,
  approved indexing and human-checked retrieval results.
- **Decision support**: an evidence-based route for inspection/repair
  recommendations and cost/downtime data (or explicit blocked states).
- **Dashboard**: working UI wired to independently identified model outputs,
  provenance, uncertainty and supported decision boundaries.
- **End-to-end**: automated integration tests, data/source permissions,
  environment reproducibility and report/slide preparation.

The present runner reports those **as incomplete**, rather than claiming
that all project modules have been integrated.

## Next review step

Share the aggregate `scania_pretest_selection_report.json` from this
runner. We can evaluate whether either training-landmark design exhibits
out-of-fold skill over the fold-fit prevalence-only baseline and whether
the paired differences justify a scientific model selection.

**Do not use the official test or merge stacked draft PRs as a shortcut
for a missing acceptance condition.**


## Owner-local selection-readiness outcome — 2026-12-16

**Run:** `20261216T111515590626Z`
**Local aggregate report (not committed):**
`data/processed/scania_release_readiness_v1/20261216T111515590626Z/scania_pretest_selection_report.json`

**Audit status:** `VALIDATION_ONLY_REVIEW_REQUIRED_NO_CANDIDATE_BEATS_NULL_ON_BOTH_LOSSES`.
The owner ran the module locally after **6/6 targeted tests passed**. Public
SCANIA CI passed on both Ubuntu and Windows (**119/119 each**). Runtime: 31.19 s.
All 5,046 original validation vehicles and the published 105-sensor contract
were authenticated; both training runs have the same verified source hashes
and distinct model-parameter hashes. The official test was **not** opened.

### No-feature control versus four Power-calibrated candidates

Lower NLL/Brier is better. Scores are **out-of-fold on the same official
validation cohort**, not independent official test scores.

| Candidate | OOF interval NLL | OOF multiclass Brier | Clears strict null skill gate? |
|---|---:|---:|---|
| Fold-fit prevalence-only (no sensor features) | 0.154859 | **0.052898** | Reference |
| Terminal landmark — Cox PH Power | 0.156769 | 0.053517 | No |
| Terminal landmark — Weibull AFT Power | **0.153456** | 0.052986 | No |
| Random original landmark — Cox PH Power | 0.155828 | 0.053096 | No |
| Random original landmark — Weibull AFT Power | 0.153608 | 0.053006 | No |

Paired differences below are **candidate minus no-feature baseline**.
A negative delta means lower model loss.

| Candidate | NLL delta [paired bootstrap 95% interval] | Brier delta [paired bootstrap 95% interval] |
|---|---|---|
| Terminal Cox PH Power | +0.001910 [−0.001254, +0.004981] | +0.000619 [−0.000403, +0.001629] |
| Terminal Weibull AFT Power | −0.001403 [−0.003495, +0.000433] | +0.000088 [−0.000439, +0.000744] |
| Random Cox PH Power | +0.000968 [−0.002192, +0.005411] | +0.000198 [−0.000336, +0.001031] |
| Random Weibull AFT Power | −0.001251 [−0.003229, +0.000863] | +0.000108 [−0.000364, +0.000846] |

**None** has both NLL and Brier deltas credibly below zero.
The Weibull candidates have slightly lower NLL point estimates than the
no-feature reference, but their NLL paired intervals include zero and their
Brier point estimates are worse. The default no-feature prevalence baseline
has the best *observed multiclass Brier* among all five rows.

**Interpretation:** the available internal validation results do not establish
meaningful sensor-based predictive skill over a basic class-frequency
predictor. This does **not** prove that the sensor data have zero predictive
information. It is a negative result for the current model/protocol,
calibration and metric gate under extreme class imbalance.

### Landmark design and between-model effects

**Random minus terminal training design**, within the same base-model family:

| Model | Delta NLL [95% interval] | Delta Brier [95% interval] |
|---|---|---|
| Cox PH Power | −0.000941 [−0.003114, +0.001360] | −0.000421 [−0.001018, +0.000298] |
| Weibull AFT Power | +0.000151 [−0.000917, +0.001214] | +0.000020 [−0.000207, +0.000264] |

The paired intervals overlap zero in both metrics for both models.
**No convincing overall benefit of random-original-landmark training** is
established by this single-seed comparison.

Within the random-original-landmark design, Weibull Power has lower NLL
than Cox Power (Cox minus Weibull = +0.002220; paired 95% interval
[+0.000942, +0.004605]) and lower multiclass Brier
(+0.0000896; paired interval [+0.0000222, +0.0001962]).
Within the terminal design, Weibull has lower NLL (Cox minus Weibull
+0.003313; interval [+0.002107, +0.004680]), but the Brier
difference interval includes zero. These *relative* comparisons do
not override the absolute failure to beat the no-feature benchmark.

### Scientific decision — BLOCKED

- **No final SCANIA survival/calibration model selected or approved**.
- **No power-calibration parameter freeze** and no signing of a release
  manifest; keep all stacked PRs draft and unmerged pending collaborator
  review.
- **No official test access**: the independent test evaluation remains blocked
  by both the failed exploratory skill gate and the missing signed freeze /
  audited single-use test evaluator.
- **Not yet verified end-to-end**: independent AI4I, SCANIA, image and
  rights-gated RAG modules must not be portrayed as aligned observations
  from the same machine. The repository has no verified integrated dashboard
  or evidence-based decision-support execution.
- **Next appropriate research task:** evaluate whether the survival models
  discriminate better than no-feature baselines *at the actionable horizons*
  using properly defined, vehicle-grouped validation discrimination,
  within-class/risk-stratified diagnostics and model-vs-null horizon losses.
  Check whether the chosen endpoint and random-as-of training/validation
  sampling are suited to the operational question. Any attempted model
  change must be designed without test access, with a new pre-declared
  acceptance rule; do not tune on the official test.

All intervals here are paired, *class-stratified* bootstrap intervals on
fixed OOF predictions and observed class counts, not independent test
inference or proof of deployment readiness. Class 1 has 16 vehicles and
class 2 has 14; multiple-candidate selection and sparse-class uncertainty
remain material limitations.

**Freeze gate outcome: failed / blocked. Official Test: unopened.**
