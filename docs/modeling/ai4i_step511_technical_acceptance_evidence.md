# Step 5.1.1 — Final technical verification evidence

**Project:** Predictive Maintenance in an Uncertain Manufacturing Process  
**Date:** 9 December 2026  
**Scope:** AI4I model input pipeline, class imbalance, fixed unfitted baselines, evaluation protocol, reproducibility and integrity testing (Tasks A–G).  
**Technical verdict:** **PASS** on the reported owner-local environment; **formal signoff and Step 5.1.2 authorization remain pending**.

## Evidence source and limits

This document records **actual output supplied by the owner** from Windows Command Prompt using original, locally held Stage 5/6 files. GitHub cannot directly reproduce that data-dependent run because the validated originals are not in the remote repository. No assumption is made that the owner data is publicly available. The owner must retain the full terminal output as evidence.

The owner used `git fetch origin fix/ai4i-baseline-construction-sha-guard` followed by `git switch -c verify-step511-sha-fix FETCH_HEAD`, `uv sync --locked`, the complete prediction test suite and read-only audit. `git status --short` produced no output before and after the run. The tested branch corresponded to the code reviewed in PR #67, merged into `main` later.

### Actual observed local results

| Check | Reported result |
| --- | --- |
| Python / scikit-learn | Python 3.11.9, scikit-learn 1.9.1 |
| Local locked environment | `uv sync --locked` succeeded |
| Complete prediction tests | **193 passed in 6.00s** |
| Owner-local original-data integrity audit | `AI4I_MODEL_INPUT_DATA_VALIDATED` |
| Read-only audit summary status | `PASS_LOCAL_AUDIT_NO_FORMAL_SIGNOFF` |
| Failed checks | `[]` |
| Strict canonical baseline fingerprint | **PASS**; `matches_expected: true` |
| Canonical LF SHA-256 | `ca56ba2e72e40e90e17e9510f15a568004e44312f8006847e60ef755f3d7a274` |
| Local raw Windows SHA-256 | `e974bb972168347a436b8b9f1ff6f61735a650e753d04e9452a3679732a4786e` |
| Model training/evaluation | Both `false` |
| Change to original Stage 6 files | `original_stage6_files_preserved: true` |
| Owner-local Git working tree | Clean before and after check |

### Integrity reconciliation

- Publisher-synthetic source observations: **10,000**; eligible: **9,973**; quarantined: **27**.
- Eligible classes: normal **9,643**, failure **330**. The 27 quarantined cases do not enter approved partitions.
- **8** approved predictors, **79,784** predictor values verified.
- Original Train: **6,981** (6,750 normal, 231 failure).
- Original Validation: **1,497** (1,447 normal, 50 failure).
- Protected Test: **1,495** (1,446 normal, 49 failure).
- Duplicate UDI count **0** in each partition; cross-partition overlap **0**; quarantine overlap **0**.
- One-hot and binary target checks pass; missing or nonfinite predictor count **0**.
- Stage 5 assignment provenance and Stage 6 source/fingerprint audits pass without reconstructing new splits. Protected Test used **only for integrity**, not model selection or scoring.
- SCANIA native readouts not resplit (`1,516,819`); no image supervised splits or fabricated cross-source associations.
- No resampling, synthetic observations, altered original labels, additional training datasets, or model fitting.

## Resolution of the cross-platform SHA-256 regression

PR #66 introduced a canonical LF fingerprint for approved baseline JSON; Windows raw CRLF bytes and Linux LF bytes produce the same canonical fingerprint. The owner-local full suite uncovered a leftover raw-versus-canonical comparison at the end of `build_baseline_estimators()` (7 failed / 12 errors, diagnostic run only). PR #67 replaced that comparison with two separate guards:

1. raw byte-for-byte SHA-256 before/after constructing *unfitted* estimators, detecting any file change during construction;
2. approved canonical LF SHA-256, preserving cross-platform integrity.

Regression tests cover CRLF/LF equivalence, content tampering and mid-construction mutation with an isolated copy. **No original input files were modified by these tests.**

- PR #67: https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/67 — **merged**.
- GitHub Actions: https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/actions/runs/48192466672 — **success** on Linux, including 21 protocol checks, 3 canonical SHA checks and 3 baseline-construction regression checks. CI is intentionally data-independent; the local 193-test pass is separate evidence.

## Task-by-task completion assessment

| Task | Technical state | Evidence |
| --- | --- | --- |
| A — Repository inspection | Previously completed | Existing repo and Stage 5/6 contracts |
| B — AI4I model input | PASS | Full local audit and regression suite |
| C — Imbalance strategy | PASS | Train-only class weighting policy; no resampling |
| D — Three baseline configurations | PASS | Dummy, Logistic Regression, Random Forest, **unfitted** |
| E — Evaluation protocol | PASS (specification) | Primary Average Precision, validation-only selection/threshold and protected Test policy |
| F — Reproducibility | PASS (technical) | Locked Python/dependencies, fingerprints, corrected cross-OS validation, local/CI checks |
| G — Automated verification | PASS (technical) | 193/193 local tests; original-data audit; clean working tree |

## Approval gate — do NOT infer authorization

The preflight explicitly reported `formal_signoff_granted: false` and `step_5_1_2_training_authorized: false`.

Accordingly:

- **Implementation and technical verification of Step 5.1.1: complete within the reported scope.**
- **Formal academic acceptance:** not yet evidenced; Stage 5/6 review signoffs may still be required.
- **Step 5.1.2 training:** **NOT AUTHORIZED** unless the designated reviewer/supervisor approves.

This report does not contain model performance figures, trained-model files, optimized hyperparameters or calibrated probabilities. Those belong exclusively to subsequently authorized work.

### Suggested reviewer decision

Review original Stage 5/6 integrity evidence and this final technical evidence; confirm the test-policy restrictions and approve or request changes. Only after explicit approval should the project unlock Step 5.1.2 (Train-only fitting of the three fixed baselines and Validation-only model/threshold selection; protected Test remains sealed).
