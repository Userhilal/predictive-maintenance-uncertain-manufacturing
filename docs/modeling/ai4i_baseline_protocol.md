# AI4I Step 5.1.1 — Baseline evaluation and reproducibility protocol

**Status:** Specification and pre-training verification only. **No fitting, prediction, evaluation, resampling, or protected-Test release is authorized.**

## Scope and existing assets

This document completes the *specification* for Task E and provides a reproducibility/preflight process for Tasks F and G. It does not replace the existing Stage 5 eligible split assignments, Stage 6 feature CSVs, training-only normalization, or validated pipeline code.

Authoritative model inputs are `data/processed/stage6_ai4i_features/ai4i_{train,validation,test}_features.csv` with `ai4i_train_only_feature_contract.json`; Stage 5 assignments and the 27-quarantine manifest remain in `data/processed/stage5_eligible_splits/`. The development loader reads **Train and Validation only**. The Test is available only to the isolated read-only source-integrity audit, never to development, fit, selection, calibration or threshold choice.

The original data and protected Test files are owner-local, not uploaded by these changes. No AI4I/Kaggle or SCANIA files or links are modified.

## Metrics and evaluation decision (Task E)

**Primary:** `average_precision_score` (Average Precision, AP) computed from continuous positive-class scores. AP is not identical to trapezoidal area under the precision–recall curve. If both are later displayed, label the trapezoidal integral **trapezoidal PR-AUC** and explain its different interpolation rule.

**Secondary:** precision, recall, F1, F2 (beta=2), ROC-AUC, balanced accuracy, Matthews correlation coefficient, confusion matrix, Brier score and calibration curve. Document the binary-positive definition (`Machine failure=1`), evaluated partition, threshold, support, score direction, and probability source for each computed metric. Undefined metrics must be reported as undefined—not silently substituted with accuracy or zero.

The positive prevalence in eligible AI4I is 330 / 9,973. Train: 231 positive out of 6,981; Validation: 50 / 1,497; protected Test: 49 / 1,495. The small number of positives means point estimates and calibration curves will have large uncertainty; report positive support and describe stability limits.

### Future model-selection sequence (Step 5.1.2 ONLY after authorization)

1. Verify source fingerprints, versions, feature order, split membership and current approval before running any training.
2. Fit the **predefined** DummyClassifier, class-weighted LogisticRegression and class-weighted RandomForest **on Train only**, using the existing validated eight-feature representation. No new resampling or scaling.
3. Obtain scores on the existing **Validation** set. Compare the fixed candidates primarily by validation **Average Precision**. Record secondary ranking metrics and tie-breaking rule, without considering Test.
4. For the selected candidate, decide and **freeze a validation-based decision threshold** after documenting the trade-off between missed failures (false negatives) and unnecessary alerts (false positives). A value of 0.5 is only the starting reference, never an assumed optimal threshold. There are no verified financial costs: do **not** optimize with invented maintenance costs. Where needed, predeclare a constrained recall/precision criterion; account for the dependence of results on that choice.
5. Inspect probability quality with Brier score and reliability curves on **Validation**; class weights do not guarantee calibrated probabilities. Any calibration model must use disjoint or out-of-fold fitting data: do not fit and assess on the same predictions. With only 50 Validation positives, calibration feasibility and uncertainty require explicit review before a choice is finalized.
6. Freeze model, feature contract, settings, score conversion, calibration strategy (if supportable), decision threshold, and the evaluation script. After formal release, perform **one final untouched Test evaluation**. No additional tuning or Test-based changes after viewing Test results.

**Stratified cross-validation:** Optional **inside Train only** if specifically approved. Existing numeric features were standardized using the whole original Train split; naive stratified CV on those standardized files leaks statistics across folds. Fold-safe CV would require fitting transformation parameters separately inside each fold on original Train-only raw numeric values, with explicit authorization and without overwriting any validated Stage 5/6 output. Until that design is approved, use fixed Train/Validation comparisons; do not claim an unbiased CV result.

## Reproducibility and environment (Task F)

The committed `.python-version`, `pyproject.toml` and `uv.lock` define the Python 3.11.9 / scikit-learn 1.9.1 local environment, subject to platform availability. Global estimator seed is **42** and the existing feature contract version is **1.0.0**. Source and validation SHA-256 fingerprints already live in the existing feature-contract and historical report infrastructure.

Run **on the owner Windows PowerShell computer** from the repository root:

```powershell
git status --short
uv sync --locked
uv run --locked python -m pytest tests/prediction/ -q
uv run --locked python scripts/check_ai4i_step511_readiness.py
uv run --locked python scripts/check_ai4i_step511_readiness.py --full-audit
```

The default preflight checks committed configurations and historical report statuses **without loading the owner-local data**; it prints machine-readable JSON and explicitly marks the local source audit as pending. The `--full-audit` variant executes the existing **read-only** verified Stage 5/6 data audit, including Test **integrity** only. No source file is written; the script does not fit, predict, score, create synthetic data, or change partitions.

The preflight prints JSON to stdout; it never writes a JSON report to an existing path and never rewrites historical evidence. If the user wants a local log, PowerShell can redirect the command's stdout to a newly named file outside `data/` and outside tracked historical reports. Keep full paths and filenames private when sharing logs.

GitHub Actions is configured only for the new **data-independent protocol and readiness tests**. A passing GitHub workflow is **not evidence that the full 167 local-data tests ran in CI**. Owner-local original data is required for the complete suite and hash/provenance audit.

## Task G — Acceptance gate

| Gate | Evidence | Status |
| --- | --- | --- |
| A–D pre-training pipeline and baseline configuration | Three existing local audit reports; 167/167 tests in previous owner-local run | Previously validated |
| E protocol defined, protected Test policy | `configs/ai4i_evaluation_protocol.json` + `evaluation_protocol.py` + protocol contract tests | Added; new tests require execution |
| F environment/reproducibility | `uv.lock`, fixed seed, contract and fingerprints, read-only preflight, CI smoke checks | Added; local rerun pending |
| G final integrity/regression suite | `uv run --locked python -m pytest tests/prediction/ -q` | **Pending new local execution** |
| G full original data audit | `uv run --locked python scripts/check_ai4i_step511_readiness.py --full-audit` | **Pending new local execution** |
| Formal Stage 5/6 signoff | Supervisor decision | **Not granted** |
| Step 5.1.2 training authorization | Explicit supervisor authorization | **Not granted** |

**Do not mark Step 5.1.1 complete until the expanded local suite, source fingerprints, reviewer feedback and formal required approvals have been checked.** The PR is a review package, not a training authorization.

## Boundaries

No XGBoost, no new datasets, no synthetic examples, no artificial labels or confirmed AI4I-photo event pairing, no SCANIA modeling, computer vision, RAG, backend or frontend. The current AI4I binary benchmark does **not** establish actual future industrial failure risk, time-to-event prediction or empirically calibrated probabilities.
