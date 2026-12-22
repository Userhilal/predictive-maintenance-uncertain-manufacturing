# SCANIA — Scientific acceptance protocol (DRAFT, NOT APPROVED)

**Status:** `DRAFT_NOT_APPROVED` — research and review protocol only. **No selected SCANIA survival model, no calibration freeze, no official-test model evaluation, no industrial-ready claim.**

This protocol follows owner-local research evidence from **16 December 2026**, which must remain visible even when later exploratory experiments produce positive rankings.

## 1. Established evidence, without cherry-picking

- The real, verified SCANIA version-2 validation cohort contains **5,046** independent vehicles with interval classes 0/1/2/3/4 = **4,910 / 16 / 14 / 30 / 76**, 105 original sensor columns, and four evaluation boundaries at **6, 12, 24, 48 anonymized time-step units**.
- PRs #85, #87, #88: Power calibration improved *internal validation* likelihood and Brier versus intercept-only for frozen Cox PH and Weibull AFT base models. This is not independent external validation.
- PR #89: **0/4 Power-calibrated candidates** met the exploratory gate requiring paired 95% intervals below zero for **both** interval NLL and multiclass Brier compared with a **fold-fit, no-feature class-prevalence predictor**. The null model had OOF NLL **0.154859** and Brier **0.052898**. This negative result is a retained blocker.
- PR #90: all four candidates showed exploratory ROC-AUC and AP ranking improvements over the no-feature baseline at all four horizons, with **unadjusted, conditional bootstrap intervals** positive. The best observed aggregate ranking scores came from *terminal-landmark Cox PH Power*.
- PR #91: directly paired ROC-AUC/AP and top 1%, 5%, 10% event-capture comparisons on the same vehicles. Terminal Cox's direct AP point differences versus Terminal Weibull were positive at all horizons with conditional pointwise intervals above zero; **fixed-capacity event-capture advantages were uncertain**. At 48 steps and top 5% review workload, terminal Cox captured 11/136 events while random-original Weibull captured 15/136; the conditional paired CI for the difference crossed zero. Neither is a justified universal winner.
- Labels identify a **recorded Component X repair/replacement proxy** with interval censoring. They do not identify verified causal physical failures, the AI4I five failure types, physical hours or exact remaining useful life.

These results are retrospective **internal validation**. Bootstrap analysis fixes the already fitted base models and observed OOF predictions; it does not cover full model/calibrator retraining uncertainty, independent future cohorts, repeated selection effects or multiple-comparison correction.

## 2. Choose the intended decision *before* future model acceptance

The project's intended action has not been supplied or approved. It could involve requesting inspection, prioritizing diagnostic investigation, or eventually making a maintenance recommendation. It **cannot be inferred from a higher ROC-AUC**, and replacement/repair actions need real failure/cost/rights evidence.

A scientific collaborator and project owner must explicitly record:

| Decision | Required evidence | Current value |
|---|---|---|
| Primary prediction boundary | Operational meaning of 6 / 12 / 24 / 48 anonymized steps | **UNDECIDED** |
| Inspection capacity | Real available workload or review budget, not selected to maximize validation scores | **UNDECIDED** |
| Objective | Risk-ranking-only inspection triage versus calibrated absolute-probability forecast | **UNDECIDED** |
| Cost/utility | Documented actual costs of review, false alerts, missed repairs, downtime | **UNAVAILABLE** |
| Acceptable uncertainty | Class imbalance, selection multiplicity, bootstrap scope, train/validation landmark shift | **REVIEW PENDING** |
| External testing | Explicit official test label contract, pre-registered single-run evaluator, access approval | **BLOCKED** |

**Do not fill unresolved values with invented costs, assumed days/hours or whichever horizon/capacity showed the largest validation statistic.** The machine-readable `configs/scania_scientific_acceptance_v1.json` deliberately stores unresolved values as null and access flags as false.

## 3. Separate ranking skill from probability skill

Two distinct tasks require separate acceptance:

**A. Risk ranking for human triage.** Require an operationally chosen boundary, vehicle-level risk score, baseline, pre-declared review capacity, event recall@capacity, precision@capacity, and explicit non-event load. A ranking signal on original validation may be shown as **exploratory**, not as validated automatic diagnosis or maintenance recommendations. Compare all predeclared candidate pairs with paired uncertainty, document exact tie handling and multiplicity.

**B. Calibrated event probabilities.** Require a proper, leakage-free OOF validation loss comparison versus fold-fit prevalence-only reference (NLL and Brier), calibration intercept/slope and observed-versus-predicted event rates by supported horizon, and rare-class uncertainty. **The current validation probability skill gate failed; it must not be renamed as passed.** Any new methodology must predeclare acceptance rules and preserve protected test isolation. Ranking-only studies cannot silently substitute for this gate.

Class 1 and 2 each have only 16 and 14 original vehicles. Treat class-conditional uncertainty conservatively; no claim of a reliable detailed rare-class failure mode.

## 4. Review gates and explicit stop rules

**Gate A — Scientific objective**: Define source-specific event semantics, primary horizon and decision use before new selection. If unavailable: STOP / pending.

**Gate B — Genuine model-vs-baseline skill**: Demonstrate the chosen task on held-out, vehicle-grouped validation and relevant null baselines. If only ranking skill is justified, call it *exploratory human triage*, not accurate probability forecasting. Current probability acceptance: **FAILED**.

**Gate C — Operational consequences**: Show actual available inspection capacity and real measured costs/benefits. Do not invent maintenance costs or deploy an automated repair/replace policy. Current state: **UNAVAILABLE**.

**Gate D — Refit, calibration and reproducibility**: Explicitly record the frozen **training-run identifier, model parameter hash, train-fit sensor preprocessing, calibration formula/parameters, feature order, label closure, code commit, and all supported horizons**. Obtain scientific collaborator approval; a PR draft or a JSON file is not a signed approval. Current state: **NOT DONE**.

**Gate E — Official single-use evaluation**: Only after A–D are actually satisfied, verify legitimate test-label accessibility and create a **separate reviewed one-shot evaluator and durable access record**. A catalog provenance audit may have read original test *metadata*; it does **not** constitute final survival-model scoring and must not be presented as such. **Do not open the SCANIA official test for model evaluation now.** If test outcome labels cannot be used legitimately, report scores as unavailable.

**Gate F — Full application readiness**: Independently verify AI4I prediction contracts, SCANIA risk/uncertainty contracts, verified image usage rights, genuine approved RAG documents and citations, Decision Support, Dashboard and end-to-end integration. No shared real machine identity joins these sources. Current state: **NOT VERIFIED**.

## 5. Approval record — intentionally incomplete

| Role | Approval / dated evidence |
|---|---|
| Project owner — objectives, horizon, review capacity | **PENDING** |
| Scientific collaborator — acceptance metrics and restrictions | **PENDING** |
| Data/rights reviewer — source, label and corpus permissions | **PENDING** |
| Technical reviewer — immutable model/calibrator and single-use test process | **PENDING** |

**Release decision:** `NOT_APPROVED`. The Python integration audit checks this draft's null decisions and denies any attempt to treat merely editing the file as authorization.

## 6. Research-versus-application framing

Until these gates are met, describe SCANIA accurately as **research evidence of a moderate internal risk-ranking signal with unproven probability skill over a strong no-feature baseline**, not a validated physical RUL predictor. It can inform an *exploratory, clearly attributed* display after interface implementation, with warnings and source-specific provenance. It must **not** automatically trigger real maintenance or merge unrelated Kaggle/AI4I/SCANIA outcomes into one invented equipment history.

**Follow-up:** perform the separate integration readiness audit in `docs/architecture/project_integration_readiness.md`, then implement testable user-facing contracts and human-review fallback states in the next scoped development PR. Do not move to model Freeze/Official Test on the strength of the exploratory ranking PRs alone.
