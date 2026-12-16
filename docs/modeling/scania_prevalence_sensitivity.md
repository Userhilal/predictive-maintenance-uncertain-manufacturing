# SCANIA — Empirical prevalence and rare-class sensitivity

**Status:** OWNER-LOCAL EMPIRICAL PREVALENCE AUDIT COMPLETED; SCIENTIFIC REVIEW RECORDED; OFFICIAL TEST UNOPENED

## 1. Why this audit is needed

The SCANIA version-2 validation cohort has 5,046 vehicles but heavily
imbalanced labels: class 0 = 4,910, class 1 = 16, class 2 = 14,
class 3 = 30, class 4 = 76.

PR #85 already ran a paired, **class-stratified** bootstrap. By construction,
that audit holds the number of vehicles in each class fixed. PR #87 repeated
the OOF folds but also reused the same cohort and class counts. Neither
experiment addresses the effect of small class-count fluctuations.

This audit adds a paired **unstratified, empirical vehicle bootstrap**. Every
draw consists only of already-observed validation vehicles, sampled with
replacement. Class counts are allowed to vary naturally. This is **not**
an assumption about the unobserved deployment population, and no synthetic
source observations are generated.

## 2. Method and outputs

Use exactly the original version-2 validation labels and sensor values,
with the existing schema SHA-256 and explicit vehicle-ID alignment checks.
Reuse the authenticated terminal-landmark Cox PH and Weibull AFT models and
train-fit preprocessing statistics. Recompute deterministic 5-fold OOF
calibration predictions with seed 20261216, without refitting either base model.

Run **1,000 paired unstratified vehicle-level bootstrap replicates** by default.
The same integer vehicle-count matrix is used for every comparison:

- Cox PH power sensitivity minus Cox PH intercept-only.
- Weibull AFT power sensitivity minus Weibull AFT intercept-only.
- Cox PH power sensitivity minus Weibull AFT power sensitivity.

All deltas are *left minus right*; a negative value favours the left
candidate because all reported metrics are losses or absolute gaps.

Report:

- Empirical bootstrap class-count and event-by-horizon rate intervals.
- Interval NLL and multiclass Brier weighted by the observed cohort.
- The same two losses **per observed class**, including classes 1 and 2.
- **Equal-class-weight macro loss** as an exploratory rare-class stress
  diagnostic, not an estimate of deployment prevalence.
- Binary Brier, binary log loss, and absolute predicted-minus-observed event
  rate gaps at 6, 12, 24 and 48 anonymized time-step units.

A bootstrap draw containing zero observations from a class contributes
*no within-class estimate* for that class; no pseudocount or invented row is
created. The report counts missing draws. Macro metrics are evaluated only
on bootstrap draws where all five classes are represented. If fewer than
20 valid draws remain, no percentile interval is reported.

### Important scientific limitations

The unstratified bootstrap describes sampling variation **conditional on
the empirical official-validation cohort and fixed OOF predictions**. It
does not show how results would change under an unknown external deployment
prevalence. It does not include base-model refitting, fold-assignment or
calibrator-refitting uncertainty.

CIs are unadjusted, exploratory 95% percentile intervals, not formal
simultaneous inference. Bootstrap sign fractions are descriptive and are not
p-values. Equal-class-weight macro metrics intentionally over-represent the
observed rare classes; they must never be presented as population-weighted
performance estimates. The class 1 and 2 groups contain only 16 and 14
actual vehicles, so per-class results require special caution.

## 3. Owner-local execution

Run from the project root in PowerShell (Python 3.11.9):

    uv run --locked --python 3.11.9 --group dev python -m py_compile src/prediction/scania/prevalence_sensitivity.py
    uv run --locked --python 3.11.9 --group dev python -m pytest -q tests/prediction/test_scania_prevalence_sensitivity.py
    uv run --locked --python 3.11.9 --group dev python -m src.prediction.scania.prevalence_sensitivity

The runner uses the same local SCANIA validation directory, schema audit,
frozen training run, model parameters and hashes as PR #87. It does not
read the official test partition.

The output is saved only at the Git-ignored path:

    data/processed/scania_prevalence_sensitivity_v1/<UTC-run-id>/prevalence_sensitivity_report.json

Share the **aggregate JSON**, not raw validation records or per-vehicle
predictions.

## 4. Final calibration decision gates

1. Public GitHub Actions must pass on Ubuntu and Windows, including the
   new deterministic bootstrap/reference tests.
2. Owner-local audit must report all three paired comparisons completed;
   any unsupported rare class must be visibly flagged.
3. Review whether the primary NLL and Brier directional conclusions
   change under unstratified vehicle resampling.
4. Review rare-class loss, equal-class-weight diagnostic and variation in
   observed class/event rates; do not infer deployment prevalence.
5. Separately run/review **PR #86**, the already-implemented
   random-original-landmark training sensitivity, against the same official
   validation cohort. A change in the base training landmark cannot be
   assessed by this bootstrap audit alone.
6. Agree on the scientific decision and freeze both model and calibration
   parameters only after collaborator review, **before** opening the
   official test once for final evaluation.
7. Do not claim physical RUL, exact event-time accuracy or industrial
   readiness from these interval-censored results.


## 5. Owner-local evidence and scientific interpretation — 2026-12-16

**Result status:** \`EMPIRICAL_PREVALENCE_SENSITIVITY_COMPLETED_PENDING_REVIEW\`.
The owner ran the version-2 original-data audit on the dedicated PR #88 branch.
The aggregate JSON remains **owner-local and Git-ignored**:

\`data/processed/scania_prevalence_sensitivity_v1/20261216T105347769469Z/prevalence_sensitivity_report.json\`

- Targeted local tests: **8 passed**.
- Public SCANIA profile: **123 passed on Ubuntu, 123 on Windows**.
- The 5,046 original validation vehicles were matched to the original schema/provenance hashes.
- Paired unstratified vehicle bootstrap: **1,000 replicates**, seed 20261267; three comparisons completed, each with 1,000 valid overall draws.
- Observed label counts: class 0 = 4,910 (97.305%), class 1 = 16, class 2 = 14, class 3 = 30, class 4 = 76.
- No resample completely omitted any class in this particular 1,000-draw run. This does **not** resolve sparse-class sample-size uncertainty.
- Frozen Cox PH/Weibull AFT fitted parameters and train_fit preprocessing were reused; no base-model retraining, synthetic rows, source modifications, or official test access.
- Recorded duration: **27.951 seconds**.

### 5.1 Power versus intercept-only calibration

All differences below are **Power minus Intercept-only** (negative = lower Power loss).

| Model | Loss | Difference | Unstratified paired bootstrap 95% interval |
|---|---|---:|---:|
| Cox PH | Interval NLL | −0.109120 | [−0.248170, −0.034593] |
| Cox PH | Multiclass Brier | −0.002600 | [−0.003950, −0.001518] |
| Weibull AFT | Interval NLL | −0.190884 | [−0.481843, −0.038996] |
| Weibull AFT | Multiclass Brier | −0.002939 | [−0.004548, −0.001515] |

The cohort-weighted comparison supports Power calibration for both models.
The equal-class-weight exploratory NLL and Brier differences also favour Power,
with intervals below zero, but these should **not** be interpreted as estimates
of deployment class prevalence or performance.

### 5.2 Cox PH versus Weibull AFT after Power

Here differences are **Cox PH Power minus Weibull AFT Power**. Positive means
Weibull has lower loss.

| Loss | Paired difference | Unstratified bootstrap 95% interval |
|---|---:|---:|
| Cohort-weighted interval NLL | +0.003313 | [+0.000728, +0.005982] |
| Cohort-weighted multiclass Brier | +0.000531 | [+0.000036, +0.001024] |
| Equal-class-weight interval NLL (exploratory) | +0.383568 | [+0.363832, +0.402608] |
| Equal-class-weight multiclass Brier (exploratory) | −0.003384 | [−0.008072, +0.000176] |

The **overall** metrics favour Weibull AFT by small margins, conditional
on the empirical validation cohort and the fixed OOF predictions. The
equal-class-weight multiclass Brier interval includes zero, so that
exploratory stress diagnostic is inconclusive.

Crucially, the within-class comparison is **not uniform**:

| Original class | Vehicles | Cox-minus-Weibull NLL | Interpretation |
|---|---:|---:|---|
| 0 | 4,910 | +0.000141 | Interval spans zero; no clear difference |
| 1 | 16 | +0.973134 | Weibull has lower NLL on observed class 1 |
| 2 | 14 | +0.930637 | Weibull has lower NLL on observed class 2 |
| 3 | 30 | +0.296411 | Weibull has lower NLL on observed class 3 |
| 4 | 76 | −0.282484 | Cox has lower NLL on observed class 4 |

The within-class paired percentile intervals for classes 1, 2, 3 and 4
exclude zero for NLL; however these are **unadjusted intervals**, conditional
on the fixed very small observed rare-class groups. Do not extrapolate them
to independent datasets or declare a class-conditional clinical/industrial
winner. The class 0 NLL interval is [−0.000779, +0.001565].

For boundary-specific binary Brier, the differences at time-step 6 and 12
have intervals spanning zero, while 24 and 48 favour Weibull AFT. All four
binary log-loss intervals cross zero. Thus overall aggregate improvement
does **not** establish superiority at every decision horizon.

### 5.3 Empirical class-count variation

Class 1 (observed 16 vehicles) had bootstrap count 95% interval **[9, 25]**;
class 2 (14 vehicles) had **[7, 22]**. In the 1,000 draws, no class was
entirely absent. The observed event-by-horizon rates were approximately
1.51%, 2.10%, 2.38% and 2.70% for horizons 6, 12, 24 and 48 respectively.

These empirical-bootstrap distributions hold the observed validation cohort
as the data-generating empirical distribution. They do not describe unknown
deployment class frequencies.

### 5.4 Decision and remaining gates

- **Supported:** Power calibration improves both frozen base models on the
  reported aggregate internal validation losses. The improvement remains
  supported when class counts are allowed to fluctuate within the empirical
  bootstrap.
- **Provisional:** Weibull AFT Power is modestly ahead on overall interval
  NLL and Brier, but class 4 favours Cox PH and boundary evidence is mixed.
  There is **no universal model winner**.
- **Pending:** run the separate real original-readout random-landmark training
  sensitivity from **PR #86** and compare with the original terminal-landmark
  model using the same official validation class labels, fold assignment and
  scoring procedure.
- **Not yet authorized:** freezing a model/calibrator, opening the official
  test partition or merging the draft stacked PRs solely on these results.

The new empirical-bootstrap evidence also does not include uncertainty from
retraining the base survival models or recalibrating them in each bootstrap
replicate. The label endpoints are interval-censored and represent recorded
Component X repair/replacement rather than independently verified physical
remaining useful life.
