# Step 5.1.2 — AI4I Train-only baseline training and Validation-only comparison

**Authorization:** Supervisor has told the project team to advance. This branch adds an opt-in command, which does not execute without `--authorize-step512`. The historical Step 5.1.1 policies and files remain unchanged. No training is run on GitHub: original data reside only on the owner's computer.

## Scientific scope

Predict **binary Machine failure** in AI4I's publisher-synthetic benchmark using the already validated 8 Stage 6 features and original split assignments:

| Partition | Rows | Failure | Permitted use now |
| --- | ---: | ---: | --- |
| Train | 6,981 | 231 | Fit fixed approved baselines |
| Validation | 1,497 | 50 | Compare scores, choose an exploratory threshold, inspect errors |
| Test | 1,495 | 49 | **No access for model development** |

The first three estimators are DummyClassifier(strategy=prior), weighted Logistic Regression and weighted Random Forest. They reuse the existing hashed configuration and **unfitted estimator factory** from Step 5.1.1. None of the existing data, normalization, features, original Step 5.1.1 policies, or model configuration are replaced. We explicitly avoid XGBoost, SMOTE, new observations, new preprocessing, SCANIA modeling, images, RAG and dashboard work.

## Reproducible local execution — Windows CMD

From your existing project root, first ensure `git status --short` is empty. Fetch the PR branch into a temporary local verification branch using commands presented in the PR conversation. Then:

```bat
uv sync --locked
uv run --locked python -m pytest tests/prediction/ -q
uv run --locked python -m src.prediction.ai4i.train_validate_baselines --authorize-step512
```

**Warning:** the last command WILL fit three approved baselines on original Train and score Validation. It has not been run by GitHub or the assistant, because the original Stage 6 datasets are local. Only run following the approved Step 5.1.2 transition. Without the explicit authorization flag, no training occurs.

Outputs are local, untracked and never copied to GitHub:
- `reports/ai4i/step512_local/validation_report.json`: actual AP-first scores, threshold analyses, confusion matrices, calibration points and source provenance.
- `reports/ai4i/step512_local/validation_predictions.csv`: per-observation original Validation UDI, actual target and model scores / threshold predictions. Treat as protected project output.

**Important:** No trained estimator is saved; this first controlled run is for reproducible baseline comparison. It performs only in-memory fitting, then writes derived results. GitHub CI is never proof of actual predictive performance on your local files.

## Evaluation details

- **Primary ranking**: Average Precision (AP), from positive-class estimated probabilities on Validation.
- **Other metrics**: thresholded Precision, Recall, F1, F2, balanced accuracy, MCC, confusion matrix; threshold-free ROC-AUC; Brier score and five-quantile calibration diagnostics.
- **Threshold selection**: inspect the preregistered 0.05–0.95 grid and select exploratory validation F2, with ties broken by precision then higher threshold. This criterion is transparent, but **not an industrial maintenance-cost optimum**. The table includes false-positive and false-negative counts, making the trade-off observable.
- **Reference threshold**: 0.5 is reported separately for context.
- **Calibration**: only diagnostic, no calibration fit. Especially with 50 positive cases in Validation, probability reliability is uncertain.
- **Protected Test**: *not loaded*, evaluated, used for thresholds or calibrated against. An eventual final test run requires separate approved release and frozen choices.

## Acceptance checks

1. The complete pre-existing 193-test suite must still pass on the owner's original data.
2. Data-source SHA-256 and Stage 5/6 assignment integrity are checked again via the existing loader before training.
3. The new opt-in runner must fail closed without the explicit `--authorize-step512` flag.
4. The resulting outputs must show 3 models, exactly the original Train/Validation populations, valid positive-class probabilities, real observed metrics and no Test access.
5. Review error cases and threshold selection; record any model-selection bias and calibration limitations before requesting a protected Test release.

**Status at authoring:** implementation awaiting owner-local run. No numeric performance claims have been made.
