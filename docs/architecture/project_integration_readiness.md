# Project integration readiness — source-grounded audit (2026-12-16)

**Historical record.** This audit describes the repository on 2026-12-16, before the application, the document index and the picture model existed. Read [the platform architecture](platform.md) for the current state and [the acceptance record](../acceptance/README.md) for measured behavior. The audit script now reads current evidence and reports `RESEARCH_PROTOTYPE_INTEGRATED_NOT_APPROVED_FOR_OPERATION`. The [scientific acceptance protocol](../modeling/scania_scientific_acceptance_protocol.md) is still a draft and still blocks the official SCANIA Test.

**Decision:** `INTEGRATED_RELEASE_BLOCKED_REQUIRE_EVIDENCE_AND_OWNER_REVIEW`.

Scope: a **read-only source/code/evidence audit** on the `feat/project-acceptance-integration-audit` branch stacked on SCANIA PR #91. This is **not** an end-to-end execution with original raw data, deployed models, RAG corpus or a live application. Statuses below distinguish verified source existence, historical owner-local evidence and missing integration features. No external services or protected test partitions are used by the new audit.

## 1. What exists, what is missing

| Domain | Repository evidence | Audit outcome | Missing proof / engineering work |
|---|---|---|---|
| Independent three-source catalog | `Three_Source_Integration/build_integration.py`; `verify_integration.py`; `docs/datasets/three-source-integration.md` | **OWNER-LOCAL CATALOG ACCEPTED WITH STRICT INDEPENDENT EVIDENCE** | API integration preserving source identity, provenance and task-specific outputs. No linked machine identity across datasets. |
| AI4I | `src/prediction/ai4i/inference.py`; `freezes/ai4i/ai4i-rf-sigmoid-v1.0.0.json`; `docs/modeling/ai4i_step513_task_g1_release.md` | **INFERENCE CODE + ACADEMIC FREEZE EVIDENCE PRESENT** | Package availability, live input validation, output safety, regression and source-specific API contract; **AI4I G2 test release remains independently blocked**. |
| SCANIA | `scripts/scania_release_readiness.py`, `scania_discrimination_audit.py`, `scania_paired_ranking_capacity.py`; respective modeling docs | **INTERNAL VALIDATION ONLY; RANKING SIGNAL, PROBABILITY SKILL GATE FAILED 0/4** | Review acceptance protocol, model/calibration selection, official single-use test evaluator. Never claim physical RUL, exact failure date or a five-mode AI4I mechanism. |
| Vision | `src/prediction/vision/inference.py`; `docs/modeling/vision_v1_v8.md`; `vision_env/integration_checks.py` | **FIXTURE-SCOPE TECHNICAL REFERENCE** | Verified rights, genuine labeled real-image evaluation, image-to-equipment association, usable real inspection workflow. The current output has `rights=UNVERIFIED`, `rag_index_allowed=False`. |
| RAG | `src/rag/ingest.py`, `index.py`, `pipeline.py`, `visual_gate.py`; `docs/rag/README.md` | **RIGHTS-GATED LEXICAL/OCR SOFTWARE IMPLEMENTED** | Authentic owner-approved corpus, installed/verified OCR and local LLM, human-reviewed relevance, supported evidence citations. CLIP visual retrieval and dense semantic indexing remain disabled. |
| Decision Support | `src/decision_support/.gitkeep` | **NOT IMPLEMENTED** | Rules grounded in actual operating policy, uncertainty/abstention, human review, evidence provenance; real maintenance cost data. |
| Dashboard | `dashboard/README.md` | **README ONLY, NO UI IMPLEMENTATION** | Actual front-end/API, evidence cards, source-specific machine/context binding, calibration warnings, real integration tests. |
| End-to-end | `tests/` has AI4I / SCANIA / RAG component tests, but no dedicated full-system E2E suite | **NOT VERIFIED END-TO-END** | Smoke tests across source adapters, UI, local model availability, RAG permissions and refusal states. |

Important distinction: the **three-source catalog** was previously rebuilt and verified on original owner-local data (15 files and report; 9,973 AI4I eligible records, 33,641 SCANIA vehicle histories and 133 strict photo references). This validates a **catalog of independent evidence**, not a fused predictive model or a single physical machine history. Earlier catalog verification inspected original SCANIA test-split records for catalog provenance; **this is not final SCANIA survival-model official-test evaluation**. The new script does not read those records.

## 2. Integration contracts needed before UI implementation

### A. Source-specific case identity

Every future UI request must specify a source namespace and **source-specific entity identifier** (AI4I record; SCANIA vehicle/split/as-of readout; Kaggle image/rights record; RAG document chunk). A generic `machine_id` is **not** a cross-dataset join key. Reject or explicitly keep separate any case that tries to combine SCANIA’s truck with an AI4I item or photograph as though they were the same real machine. No fusion of independent probabilities.

### B. Separate typed outputs, never universal “failure probability”

- **AI4I:** source is publisher-synthetic manufacturing data. Use only verified physical feature inputs and frozen-academic model contract. Return its native output, calibrated reliability status, and limitations. Its protected G2 test is a separate approval gate.
- **SCANIA:** if eventually authorized, show **recorded repair/replacement event risk** at explicitly approved anonymized time-step boundaries, model and calibration provenance, human-review status, and explanatory limits. Never silently convert steps to hours/days or claim physical RUL. Current acceptance **BLOCKED**.
- **Vision:** currently `TECHNICAL_DEMO_ONLY`; synthetic reference bank similarity / review-required is *not* a validated fault label or a failure probability. No real photo diagnostic claim and no RAG permission inference.
- **RAG:** every substantive answer must trace to actual retrieved **approved** document chunks. Missing corpus, absent citations, unapproved image rights, confidential remote transmission or insufficient evidence must produce explicit refusal/abstention states.

### C. Decision support and dashboard state machine (proposal, not yet implemented)

A future API/UI must show both **component availability** and **evidence status**. Suggested fail-closed statuses: `NOT_IMPLEMENTED`, `INSUFFICIENT_EVIDENCE`, `REVIEW_REQUIRED`, `RISK_RANKING_EXPLORATORY_ONLY`, `RIGHTS_NOT_APPROVED`, `MODEL_NOT_FROZEN`, `DATASET_CONTEXT_MISMATCH`.

Do not turn any of these into an automated repair/replacement recommendation. Human review remains required until operational policies and authentic costs exist. This document specifies contracts, **not a working dashboard**.

## 3. Safe, reproducible repository audit

A new read-only audit is implemented at `scripts/project_integration_readiness.py`.

Run on the repository branch:

```powershell
uv run --locked --python 3.11.9 --group dev python -m pytest -q tests/integration/test_project_integration_readiness.py
uv run --locked --python 3.11.9 --group dev python -m scripts.project_integration_readiness
```

The auditor reads only an allowlist of tracked repository code, protocol documents and an explicitly **unapproved** acceptance-policy JSON. It computes their SHA-256 fingerprints, verifies a few critical static safety invariants, checks whether Decision Support and Dashboard have actual code, and detects whether a named full-system E2E test suite exists. It does **not** execute models or infer runtime success from source presence. Raw datasets, output reports, model artifacts, RAG user documents and official test files remain untouched.

JSON output (aggregates only) is under the Git-ignored:

`data/processed/project_integration_readiness_v1/<UTC-run-id>/integration_readiness_report.json`

The public unit tests use no owner-local data. The output's `status` intentionally stays **BLOCKED** until separate real-data/runtime evidence and a reviewed acceptance path exist. Editing the draft policy or adding files alone cannot authorize an official test.

## 4. Prioritized remaining engineering work

**Priority 1 — human-review-only minimum vertical slice:** Build an explicit source-identity API with output contracts, source-specific safe refusal states, provenance IDs, and no source fusion. Add contract-level tests, including mismatched source IDs and unapproved RAG/vision rights.

**Priority 2 — a real dashboard:** Show each independent source in separate cards/tabs, the applicable prediction task, evidence source, uncertainty and currently blocked readiness. Clearly show that SCANIA is *exploratory risk ranking* and that AI4I is publisher-synthetic.

**Priority 3 — authentic RAG validation:** Owner supplies legitimately usable technical/company docs. Verify actual OCR/LLM environment, permission manifest, and human-checked relevance. Until then, return `INSUFFICIENT_EVIDENCE` rather than fabricated cited advice.

**Priority 4 — operational Decision Support:** Obtain real inspection and downtime costs and approved workflow. Implement human review and refusal states, with proper unit and E2E tests. Without these, any repair/purchase recommendation is invalid.

**Priority 5 — model release decisions:** Separately review the SCANIA scientific acceptance protocol. A successful integration smoke test **does not unlock** SCANIA Official Test or change the 0/4 model-vs-null probability-quality result. Model freeze and official single-use evaluation require independent evidence and formal approval.

## 5. Next completion criteria

Before calling the project integrated, require a verified runnable UI/API slice, source-traceable evidence contracts, real environment checks, genuine rights-cleared RAG corpus or explicit disabled-mode acceptance, deployed-model package integrity, robust refusal tests, and one owner-local genuine end-to-end acceptance report.

This report is a **source inventory with explicit missing gates**. It is not the end-to-end acceptance report.
