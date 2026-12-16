# SCANIA — Empirical prevalence and rare-class sensitivity

**Status:** IMPLEMENTED IN DRAFT FOLLOW-UP; OWNER-LOCAL RUN PENDING; OFFICIAL TEST UNOPENED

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
