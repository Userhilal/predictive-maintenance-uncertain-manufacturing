# AI4I Step 5.1.2 — Baseline validation results and technical acceptance

Date: 2026-12-09  
Project: Predictive Maintenance in an Uncertain Manufacturing Process  
Status: **Train/Validation baseline experiment completed; final Test release NOT authorized.**

## 1. Evidence and reproducibility

This report transcribes actual owner-provided Windows CMD outputs, not an independent execution by the report author. The supervisor's instruction to advance was reported by the owner; it is not a formal final Test release or retrospective signoff of all preceding stages.

- Implementation: [PR #69](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/69), merged into main at `4316f1fddce8a9e1bcb48ccab5d1be1e0add8447`.
- Owner checked out PR head `dfb97264339d6757d410972fc7ef7753dfc5b4c0` on local branch `verify-step512` using FETCH_HEAD. The owner subsequently confirmed the local HEAD in Section 9.
- [Linux CI run 48203708772](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/actions/runs/48203708772): success, data-independent checks only.
- Owner-local `uv sync --locked`: successful; `uv run --locked python -m pytest tests/prediction/ -q`: **198 passed in 20.75s**.
- Owner-local authorized run: `uv run --locked python -m src.prediction.ai4i.train_validate_baselines --authorize-step512`; reported status `STEP512_LOCAL_TRAIN_VALIDATION_RESULTS`, train_rows 6981, validation_rows 1497, test_partition_loaded false.
- Git status was subsequently clean. Raw source files and per-row predictions remain local.
- Original local evidence: `reports/ai4i/step512_local/validation_report.json` and `validation_predictions.csv`. Retain these files and full CMD outputs; Report-file hashes are recorded in Section 8; the local commit is confirmed in Section 9. The execution runner records source fingerprints and baseline configuration hash in the JSON. No trained model persisted.

## 2. Experimental scope and data contract

AI4I is a publisher-synthetic benchmark, not independently observed industrial future failures. The target is original binary Machine failure. The eight approved inputs are type_H, type_L, type_M, air_temperature_K_train_z, process_temperature_K_train_z, rotational_speed_rpm_train_z, torque_Nm_train_z, tool_wear_min_train_z. UDI is metadata, never a predictor. Mechanism labels are excluded from training.

| Partition | Observations | Normal | Failure |
|---|---:|---:|---:|
| Train | 6981 | 6750 | 231 |
| Validation | 1497 | 1447 | 50 |
| Protected Test (prior verified manifest only) | 1495 | 1446 | 49 |

Original 27 quarantined observations remain excluded. Existing Stage 5/6 splits and Train-fitted normalization preserved. No additional datasets, synthetic augmentation, external resampling, tuning of model hyperparameters, or new normalization. Fixed Dummy prior, weighted Logistic Regression and weighted Random Forest reuse the approved factory; weights derived solely from Train. No SCANIA, images, RAG or dashboard work. No calibration model fitted.

## 3. Observed Validation results

### Threshold-independent metrics

| Model | AP (primary) | ROC-AUC | Brier score (lower better) |
|---|---:|---:|---:|
| Dummy | 0.03340013 | 0.50000000 | 0.03228466 |
| Logistic Regression | 0.36160549 | 0.87288182 | 0.11775012 |
| Random Forest | 0.73357673 | 0.98315135 | 0.02506334 |

AP is average precision, not accuracy or trapezoidal PR-AUC. Dummy AP equals Validation prevalence (50/1497). Random Forest ranks first among these fixed candidates only.

### Common reference threshold 0.50

| Model | Precision | Recall | F1 | F2 | Balanced accuracy | MCC | TN | FP | FN | TP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Dummy | 0 | 0 | 0 | 0 | 0.5000 | 0 | 1447 | 0 | 50 | 0 |
| Logistic Regression | 0.1269 | 0.6800 | 0.2138 | 0.3632 | 0.7591 | 0.2429 | 1213 | 234 | 16 | 34 |
| Random Forest | 0.4824 | 0.8200 | 0.6074 | 0.7193 | 0.8948 | 0.6130 | 1403 | 44 | 9 | 41 |

### Exploratory model-specific Validation thresholds

| Model | Threshold | Precision | Recall | F1 | F2 | Balanced accuracy | MCC | TN | FP | FN | TP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Dummy | 0.95 | 0 | 0 | 0 | 0 | 0.5000 | 0 | 1447 | 0 | 50 | 0 |
| Logistic Regression | 0.85 | 0.3333 | 0.4400 | 0.3793 | 0.4135 | 0.7048 | 0.3585 | 1403 | 44 | 28 | 22 |
| Random Forest | 0.50 | 0.4824 | 0.8200 | 0.6074 | 0.7193 | 0.8948 | 0.6130 | 1403 | 44 | 9 | 41 |

Model selection uses AP, not threshold-dependent metrics. Thresholds selected by F2 from 0.05 through 0.95 in increments of 0.05 (ties by precision then higher threshold). This is an exploratory operational preference, not an observed monetary optimum. Same Validation used for comparison and threshold selection; these estimates are selection-conditioned. No threshold is finally frozen.

## 4. Threshold sensitivity

| RF threshold | TP | FN | FP | F2 |
|---|---:|---:|---:|---:|
| 0.05 | 50 | 0 | 297 | 0.457038 |
| 0.10 | 50 | 0 | 199 | 0.556793 |
| 0.15 | 50 | 0 | 156 | 0.615764 |
| 0.20 | 48 | 2 | 139 | 0.620155 |
| 0.25 | 48 | 2 | 112 | 0.666667 |
| 0.30 | 46 | 4 | 89 | 0.686567 |
| 0.35 | 44 | 6 | 75 | 0.689655 |
| 0.40 | 42 | 8 | 67 | 0.679612 |
| 0.45 | 41 | 9 | 54 | 0.694915 |
| 0.50 | 41 | 9 | 44 | 0.719298 |
| 0.55 | 38 | 12 | 33 | 0.701107 |
| 0.60 | 35 | 15 | 24 | 0.675676 |
| 0.65 | 32 | 18 | 17 | 0.642570 |
| 0.70 | 29 | 21 | 12 | 0.601660 |
| 0.75 | 26 | 24 | 7 | 0.557940 |
| 0.80 | 24 | 26 | 6 | 0.521739 |
| 0.85 | 19 | 31 | 3 | 0.427928 |
| 0.90 | 14 | 36 | 0 | 0.327103 |
| 0.95 | 5 | 45 | 0 | 0.121951 |

Dummy outputs constant score 231/6981 = 0.0330898152. All 19 thresholds therefore predict normal; 0.95 is a degenerate tie-break, not a useful threshold. Analytical endpoint at threshold 0: all positive (TP=50, FP=1447, FN=0, TN=0; precision=50/1497, recall=1, F2=250/1697=0.14732). At threshold 1: all negative. These endpoint calculations are analytical, not additional executed experiments. Preserve original baseline results unchanged.

## 5. Probability reliability

Five quantile bins were requested; Dummy collapses to one. Observed mean score / empirical positive frequency pairs:

| Model | Mean score | Observed positive fraction |
|---|---:|---:|
| Dummy | 0.033090 | 0.033400 |
| Logistic | 0.014708 | 0 |
| Logistic | 0.055086 | 0 |
| Logistic | 0.138600 | 0.013378 |
| Logistic | 0.318363 | 0.033445 |
| Logistic | 0.700283 | 0.120000 |
| RF | 0.002426 | 0 |
| RF | 0.005283 | 0 |
| RF | 0.009997 | 0 |
| RF | 0.031150 | 0 |
| RF | 0.352395 | 0.166667 |

Weighted models overestimate observed frequency in these groups. RF has lower Brier loss than the other candidates, but Brier mixes calibration and discrimination and does not prove calibration. Bin counts were not emitted in the original runner; do not invent them. With 50 positives total, reliability estimates are limited. No probability recalibration or uncertainty interval has been established. Raw scores must not be presented as verified industrial failure probabilities.

## 6. Error analysis and ground truth

At RF threshold 0.50: 41 of 50 positive labels detected, 9 missed; 44 of 85 alerts are false relative to the original binary labels. Nine missed scores range from 0.191064 to 0.428574; the largest false-positive score is 0.870487. Scores alone are not certainty.

Mean Train-standardized input values by outcome (owner-reported):

| Feature | TN (1403) | FP (44) | FN (9) | TP (41) |
|---|---:|---:|---:|---:|
| Air temperature | -0.0337 | 0.5629 | 0.0418 | 0.7703 |
| Process temperature | -0.0155 | 0.3490 | 0.1757 | 0.3469 |
| Rotational speed | 0.0509 | -0.3172 | -0.2635 | -0.4690 |
| Torque | -0.0902 | 0.5304 | 0.6061 | 1.1372 |
| Tool wear | -0.0374 | 1.0323 | 1.6262 | 0.0755 |

All nine FN have positive standardized tool wear; seven exceed 1.5. Nine of ten highest-score FP have below-mean speed and above-mean torque. These are descriptive associations, not causal explanations or feature attributions. Product-type recall H: 2/3, L: 29/35, M: 10/12; small groups prevent strong conclusions.

### Mechanism-conditioned binary detection

Owner's post-hoc join matched verified Validation UDI sets, original binary labels and Stage 4 lineage, reporting VALIDATION LABEL CONSISTENCY: PASS. The global Stage 4 CSV was streamed through a UDI filter; only Validation records were retained for analysis, but the physical global file includes other partitions and was traversed. No Test partition CSV was loaded or scored; this is application-level protection, not physical isolation. Mechanism labels were not model inputs. The lineage file's later owner-local SHA-256 is recorded in Section 8.

| Mechanism | Positive support | Detected | Missed | Binary recall |
|---|---:|---:|---:|---:|
| TWF | 6 | 2 | 4 | 0.3333 |
| HDF | 23 | 23 | 0 | 1.0000 |
| PWF | 11 | 9 | 2 | 0.8182 |
| OSF | 15 | 12 | 3 | 0.8000 |
| RNF | 0 | 0 | 0 | undefined |

55 positive mechanism occurrences across the 50 positive observations; categories overlap and cannot be summed to obtain binary recall. Nine missed observations each had one reported positive mechanism: four TWF, three OSF, two PWF. TWF is the weakest observed subgroup, but n=6 is very small. RNF has no observed positive support and cannot be evaluated. This is NOT a trained mechanism classifier or evidence of causal failure identification. No per-row predictions or identifiers are published in this report.

## 7. Technical acceptance and next gates

**Completed:** implementation merged, local fixed baseline training and Validation scoring, 198 local tests, aggregate comparison, threshold sensitivity, descriptive calibration, individual error investigation, and mechanism-conditioned binary recall.

**Limitations and outstanding evidence:** preserve and archive owner-local output files against the fingerprints in Section 8; no independent remote reproduction of the original data-dependent run; historical loader summary contains its own training/evaluation=false flags describing loading only, not the outer training run. Output files can be overwritten by a rerun: archive before further experiments. Model weights were not serialized. No final Test evaluation, trained production model, calibration model, uncertainty quantification or feature attribution has been validated.

**Provisional choice:** Random Forest, raw-score threshold 0.50 for the original baseline comparison only. Preserve this reference experiment. Subsequent uncertainty/explainability work must predefine its protocol, avoid treating previously used Validation as independent, and use disjoint calibration or fold-safe Train-only out-of-fold predictions if feasible; never use protected Test for development. Do not introduce new preprocessing or split changes without separate authorization. Any calibration or threshold change requires documenting the new operating point. Freeze estimator, feature contract, calibration (if selected), threshold, evaluation protocol and fingerprints before explicit final Test release. Test remains closed.

Technical completion of the baseline comparison does not imply formal academic signoff or permission to open Test.

## 8. Owner-local evidence fingerprints (2026-12-09)

The owner supplied the following actual Windows CertUtil SHA-256 outputs after the experiment, each with successful exit reported. These are byte-level fingerprints of the local files at the time of hashing, not independently verified remote contents or proof of their state at training time.

| Local path | SHA-256 |
|---|---|
| `reports/ai4i/step512_local/validation_report.json` | `4d3123c7efc1adc86d45e301834602a16daa767494cc2589bdcc00e39f4dd5cc` |
| `reports/ai4i/step512_local/validation_predictions.csv` | `89e1889eb890e0a49febba88354048c1ff573a28c1aab210b54d49e28ecec3a2` |
| `data/processed/stage4_label_verification/ai4i_original_10000_label_lineage.csv` | `4721e0286937c30c50bad2a7dd79acfa4ae5410796bf955f48a890fc319459b6` |

Runtime confirmed by owner with uv run --locked: Python 3.11.9 (MSC v.1938, AMD64, 64-bit), NumPy 2.4.6, pandas 3.1.1, scikit-learn 1.9.1. Git status --short was empty. The owner supplied the local branch/HEAD in the subsequent evidence recorded in Section 9. Archive baseline results before any new run. No Test evaluation release granted.

PR #70 containing the initial report was merged into main at `61e566061ded007cf57e76a19d5980126c350363`.

## 9. Final owner-local provenance and archive

The owner subsequently supplied the actual Windows CMD outputs:

- `git branch --show-current`: `verify-step512`.
- `git rev-parse HEAD`: `dfb97264339d6757d410972fc7ef7753dfc5b4c0` (matches PR #69 head).
- `mkdir reports\\ai4i\\step512_local\\archive_baseline`: completed without reported error.
- Both copy commands for `validation_report.json` and `validation_predictions.csv` into that archive returned one file copied. Archive byte hashes have not yet been independently checked; compare them against Section 8 before future experiments. The archived files remain local and ignored by Git. Do not overwrite them.

PR #71 merged at `1ad23ba96387f82fa4a96200d5925ed2e14fb2f8`. The baseline comparison and its documented technical provenance are now complete at the evidence level reported by the owner. Formal academic acceptance and protected Test release are not inferred. Future calibration/uncertainty/explainability work requires a separate protocol, with the original baseline preserved and Test excluded.
