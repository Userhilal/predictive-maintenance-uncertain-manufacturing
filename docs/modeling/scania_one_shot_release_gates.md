# SCANIA — One-shot Scientific Acceptance → Calibration → Freeze → Official Test gates

**Status on 2026-12-16:** IMPLEMENTED AS A FAIL-CLOSED READ-ONLY GATE.
**No model accepted; calibration freeze blocked; official test unopened.**

This protocol intentionally consolidates the *readiness decisions*, not the
protected final-test execution. It is **not scientifically legitimate** to
freeze or evaluate a model on the official holdout when the chosen internal
acceptance rule is still failed and the operating objective has not been
authorized. The runner **never** opens official test data and cannot be
turned into a test executor by an option.

## 1. Inputs already completed (no more training)

The following are three actual, owner-local, completed aggregate validation
reports. No raw sensors, predictions or test labels are needed by this runner.

1. **Selection/readiness:** 
   `data/processed/scania_release_readiness_v1/20261216T111947471097Z/scania_pretest_selection_report.json`
   — 4/4 frozen-model Power calibrations, 5-fold vehicle OOF, paired proper
   losses against fold-trained no-feature class-prevalence reference.
   **0/4** candidate models passed the simultaneous NLL+Brier improvement rule.
2. **Discrimination:** 
   `data/processed/scania_discrimination_audit_v1/20261216T112744663674Z/discrimination_audit_report.json`
   — exploratory ROC-AUC/AP and top-k against no-feature at 6/12/24/48 steps.
3. **Paired rank/capacity:** 
   `data/processed/scania_paired_ranking_capacity_v1/20261216T114200327537Z/paired_ranking_capacity_report.json`
   — all six pairwise candidate contrasts with 1,000 paired vehicle
   bootstraps, including review capacities 1%, 5%, 10%.

All three reports were produced from the **same 5,046** validation vehicles
(class counts 4,910/16/14/30/76), frozen original-source SHA-256 fingerprints
and fixed model artifacts. The one-shot runner independently compares their
cohort, source/model hashes, fold seeds, selected-horizon ROC/AP and stored
proper-loss gate flags, refusing contradictions.

## 2. Working research scenario, NOT an approved operational policy

In 
`configs/scania_one_shot_acceptance_proposal_v1.json`,
we propose **horizon 48 anonymized time steps** and **review top 5% of 5,046
vehicles (253 vehicles)** only as a **retrospective academic workload scenario**.

WHY THESE VALUES ARE **NOT** predeclared scientific acceptance:
the researcher has already seen the 6/12/24/48 and 1/5/10% validation
results. The business has not supplied authentic review capacity, false-alarm
cost, missed-event cost or physical mapping from time steps to days/hours.
An after-the-fact choice is **exploratory** and must not be presented as a
pre-registered confirmatory criterion or real maintenance planning policy.

The target is the publisher's **recorded Component X repair/replacement proxy**.
Its anonymized time-step horizons are **not physical remaining useful life**.

A future confirmatory protocol must obtain independent collaborator and
operational approval of its horizon, review capacity, objective, costs,
population and metrics *before* any independent final evaluation.

## 3. Probability calibration and model-selection gate

We preserve the already declared internal benchmark rather than relaxing it
to make a candidate pass. For *each of four candidates*, the runner checks:

- Interval NLL **candidate minus fold-fit no-feature reference**: negative
  point estimate **and paired 95% upper percentile bound < 0**.
- Multiclass Brier candidate minus the **same no-feature reference**:
  negative point estimate **and paired 95% upper percentile bound < 0**.
- Identical vehicle-level 5-fold OOF calibration and 1,000+ paired
  class-stratified vehicle bootstrap replicates.
- At the proposed academic horizon 48, positive paired average-precision
  difference versus the same no-feature reference with conditional paired
  95% lower bound > 0, as *additional exploratory evidence*.
- Original sensor feature ordering, source/model provenance and class
  counts must agree across all three existing verified reports.

**Observed result (2026-12-16): 0/4 satisfy the joint proper-loss gate.**
Ranking skill does **not** override calibration/probability-quality failure.

Scientific caution: this benchmark is internal validation, not an
independent test; pointwise bootstrap intervals condition on frozen OOF
predictions and observed class prevalence. Inspecting many candidate/horizon
combinations increases selection optimism. Re-fitting more calibrators until
one passes on the **same repeatedly inspected validation set** is not a
valid scientific shortcut.

**Decision: no approved model, no calibrated-parameter freeze.** A new model
proposal requires a properly separated selection protocol or genuinely new
evaluation data and collaborator review; do not touch official test for tuning.

## 4. Official test: metadata availability is not access authorization

The **publisher's SCANIA Component X version 2 catalog** publicly lists
`test_labels.csv`:
https://researchdata.se/en/catalogue/dataset/2024-34/2

The file's listed availability does not prove its presence, ID alignment,
validity or permitted use **in the owner-local project**. This protocol
never opens, downloads or hashes test data and never claims test metrics.

A separate *future* independently reviewed official-test evaluator must
first verify, **without outcome-driven tuning**, all of:

1. Formal scientific and operational authorization and a versioned,
   immutable approval record.
2. A chosen **single** base model and training run with original SHA-256
   fingerprints, exact ordered features, train-fit preprocessing, loss
   interpretation and fixed four-horizon interval label mapping.
3. A **single frozen calibration function and parameters**, estimated only
   from allowed training/calibration data, with no test-based refit.
4. A written fixed evaluation protocol and allowed test labels verified for
   cohort/ID alignment by a protected single-use execution mechanism.
5. An **audited lock** preventing repeated final-test evaluations or adaptive
   model updates after any official test outcome.
6. Locked report template with proper-loss, discrimination, calibration,
   class-frequency and rare-class uncertainty and correct failure
   interpretation. If any test labels are missing, report unavailable metrics,
   never invent them.

**No such signed freeze + verified independent test executor exists in the
current branch, so the gate reports BLOCKED.** No test file is opened.

## 5. Single command on the owner's original environment

From the repository root on `feat/scania-one-shot-release-gates`:

    uv run --locked --python 3.11.9 --group dev python -m pytest -q tests/prediction/test_scania_one_shot_release_gates.py
    uv run --locked --python 3.11.9 --group dev python -m scripts.scania_one_shot_release_gates

The runner is **read-only** except for a small aggregate output JSON. It reads
exactly the three allowlisted owner-local validation JSONs and this
repository's proposed protocol. It explicitly rejects test file names,
alternate source directories, inconsistent model SHA-256s and ambiguous
validation results. The output is written only into Git-ignored:

    data/processed/scania_one_shot_release_gates_v1/<UTC-run-id>/scania_release_gates_report.json

A successful process exit means the **gate checked correctly**, not that
model selection, freeze or official test succeeded. The expected present
scientific result is:

    BLOCKED_NO_CANDIDATE_PASSES_PROPER_LOSS_GATE
    OFFICIAL_TEST_UNOPENED True

If any audit report is absent or contradictory, execution raises an error
rather than substituting a fake report.

## 6. Separate project integration readiness — no false completeness

The current repository has source-specific AI4I, SCANIA, Vision, RAG and
three-source catalog code. The independent-evidence catalog has a recorded
prior owner-local verification with original source hashes; it is **not**
a synchronized machine record and has no physical link between AI4I,
SCANIA and the Kaggle photographs.

- AI4I: independent academic model/inference and its own test-access policy;
  do not conflate AI4I and SCANIA labels.
- SCANIA: internal validation ranking signal, unpassed proper-loss benchmark;
  only Component X anonymized repair-proximity proxies.
- Vision: existing image embedding/retrieval pipeline is a scoped
  synthetic-reference **prototype**, not validated physical defect diagnosis.
- RAG: rights-gated local document/text/OCR software baseline, with **no
  authenticated rights-cleared company/technical corpus confirmed indexed**
  on this branch; do not claim reliable real-corpus retrieval.
- `src/decision_support/`: placeholder only; no approved real-cost model.
- `dashboard/`: README only; no implemented integrated UI.
- No API/frontend end-to-end test route is established.

The one-shot report records these readiness limitations. An actual app
integration sprint is still required, distinct from freezing a SCANIA
scientific model.

**Project policy:** real observations only; no fabricated sensor data, fault
mechanisms, rights, costs or test labels. Draft stacked PR only, no automatic
merge and no premature deployment claim.


## 7. Owner-local one-shot verification (2026-12-16)

The owner executed the actual one-shot command in the repository checkout on
`feat/scania-one-shot-release-gates` after a clean Git status and fast-forward
pull. The targeted public contract tests passed **11/11**; the Python CLI
exited successfully and wrote the following **Git-ignored, owner-local** report:

`data/processed/scania_one_shot_release_gates_v1/20261216T120714750142Z/scania_release_gates_report.json`

The report was supplied for audit and its observed aggregate result is:

- `BLOCKED_NO_CANDIDATE_PASSES_PROPER_LOSS_GATE` (scientific outcome, **not** a software crash).
- Proposed academic scenario **48 anonymized steps / top 5% = 253 of 5,046 vehicles**; this is post-hoc, **not** an approved capacity or maintenance policy.
- **0/4** Power-calibrated candidates meet the joint paired interval-NLL + multiclass-Brier improvement criterion versus the fold-fit no-feature baseline.
- At horizon 48, **136 observed repair-proxy events**; top-253 retrospective captures: terminal Cox **11/136**, terminal Weibull **11/136**, random-original Cox **15/136**, random-original Weibull **15/136**. These exploratory counts do **not** authorize selecting a model.
- No model chosen; no calibration parameters written or frozen; no official test file read, no official test executed; integration is not verified end-to-end.
- Remaining blockers: failed proper-loss criterion; post-hoc horizon/capacity without operational signoff; missing independent scientific approval; no immutable calibrator freeze; no audited single-use official-test evaluator.

Owner-local aggregate output SHA-256:
`b67889210c820631ab986bc3b871520a35dfac08a292cd96d59e2ad856de3fcb`.
Verified input aggregate SHA-256s (not raw datasets):

- Selection: `db8ec9c749f9f333fcafef8d5c9c31e83315436feb79b16bae78ef528fcc849e`.
- Ranking/capacity: `2ebe8fe987a540518a9b24b9398861002de8c7fbd2f7ae8d25243d424ad06322`.
- Discrimination: `d16175c001f96c3f971adf7398953540f191b74fe8dbfb1cd8545ed65b648e28`.

**Release decision:** continue as validation-only exploratory research. Do not
merge as a deployable model, relax probability-quality gates, fabricate
operational costs or labels, sign a model freeze, or open the official test.
Any future model or calibration redesign requires independent review and a
non-test-driven evaluation plan, with the full limits of repeated validation
inspection disclosed.
