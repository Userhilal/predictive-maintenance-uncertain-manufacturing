# Codex recovery checkpoint

## Phase A | SCANIA software verification

- Branch `feat/scania-train-only-interval-feasibility`; verified implementation `c18ac1e949f1c36d977c5c671813cacec7503cfd`. Run `git log -1 --oneline` for the checkpoint commit.
- Draft PR [#93](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/93) is stacked on [#92](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/92).
- Windows focused tests: 8 passed. Locked Windows public profile: 168 passed, 40 checkout paths verified. GitHub reported success for SCANIA run 49793836582 and AI4I run 49793836610 at the implementation commit.
- Phase B completed the authenticated original-training-only feasibility audit: 18,543/23,550 complete interval labels; 5,007 early-censored unknowns at step 48. The output and SHA-256 are recorded in the modeling document. Phase B redesign awaits independent censoring and sparse-bin protocol review. Phase C remains blocked by the owner-observed 0/4 joint loss gate and missing approval. Official Test remains unopened for model evaluation.

## Baseline sprint inventory

Only Sprint 1 and Sprint 2 are numbered in the approved status document and GitHub sprint titles. Remaining names follow the approved workflow and the supplied execution roadmap.

| Sprint or workstream | Starting status | Evidence or first blocker |
| --- | --- | --- |
| Sprint 1 — SCANIA time to recorded repair | PARTIAL | #78 merged; real validation gate failed in #92; train-only follow-up #93 |
| Sprint 2 — Multimodal RAG | PARTIAL | #79 merged; authentic approved corpus, OCR/LLM evaluation and visual retrieval blocked |
| SCANIA scientific improvement and release | BLOCKED | Authenticated train-only feasibility underway; new experiment and acceptance depend on results and approval |
| AI4I failure prediction | PARTIAL | #75 merged; binary academic freeze. Five native labels do not establish a five-output model. RNF held-out evaluation and G2 are gated |
| Vision | PARTIAL | #77 merged; technical demo and photo provenance audit. Authentic reuse rights and fault ground truth missing |
| Decision Support | NOT STARTED | Human review and abstention feasible. Impact and repair/purchase need policies and real operating evidence |
| Dashboard | NOT STARTED | README placeholder. Independent source views feasible |
| Integration | PARTIAL | #63 merged for the independent-evidence catalog. Runtime and UI absent |
| Testing and final delivery | PARTIAL | Component checks present. Cross-module CI and readiness report pending |

## Resume

```powershell
uv run --locked --python 3.11.9 --group dev --group plots python -B -m scripts.run_scania_public
Get-ChildItem data/processed/scania_train_only_interval_feasibility_v1 -Recurse -Filter train_only_interval_feasibility_report.json
```

Build the independent source-specific API and human-review routing on a draft branch stacked on #93. Review a predeclared censor-aware protocol before any new SCANIA fitting.
