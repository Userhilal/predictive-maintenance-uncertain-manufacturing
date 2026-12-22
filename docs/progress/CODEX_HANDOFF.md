# Codex recovery checkpoint

**Historical log.** For the current state, read [the README](../../README.md) and [the acceptance record](../acceptance/README.md).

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

## Phase D | Independent sources and human review

- Branch `codex/source-evidence-integration` stacked on `feat/scania-train-only-interval-feasibility` at `ff58592`. Run `git log -1 --oneline` for the checkpoint commit.
- Source-specific contracts support optional verified AI4I binary inference, original Kaggle metadata lookup, a SCANIA release-status view and RAG abstention. The review policy exposes frozen AI4I signals and support warnings without authorizing maintenance.
- Windows source-contract and RAG tests: 20 passed. Real AI4I runtime needs the owner-authenticated H1 package. Vision image use, real RAG retrieval, operational actions and both protected final evaluations remain gated.
- Next: wire the source contracts into a loopback-only dashboard with an HTTP smoke test.

```powershell
uv run --locked --group dev python -m pytest -q tests/integration/test_source_evidence.py tests/rag/test_rag_core.py
```

## Phase D | Dashboard

- Branch `codex/source-evidence-integration`, draft PR [#94](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/94). Run `git log -1 --oneline` for the dashboard commit.
- Local dashboard and HTTP API show independent source, uncertainty, provenance, blocked and empty states. AI4I inputs remain disabled until its H1 package is verified at startup.
- Windows integration and RAG tests: 25 passed. AI4I public profile: 79 passed. JavaScript syntax and headless Edge render smoke passed in the absence of the H1 package and corpus.
- Next: add Windows/Linux integration CI, update the launch guide and publish the final readiness matrix.

```powershell
uv run --locked --group dev python -m pytest -q tests/integration tests/rag/test_rag_core.py
uv run --locked python -m dashboard.server
```

## Phase E | Academic delivery checkpoint

- Branch `codex/source-evidence-integration`, dashboard implementation `c7d8f66`, draft [#94](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/94). Its parent draft [#93](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/93) at `ff58592` passed both Windows/Linux SCANIA and AI4I workflow runs.
- Delivered the [sprint completion matrix](SPRINT_COMPLETION_MATRIX.md), Windows/Linux integration CI, the [local launch guide](../../dashboard/README.md) and architecture updates. The integration PR checks link to the current run.
- Final locked Windows selection: 32 passed, including 25 integration/RAG checks and seven additional SCANIA survival/loader checks. JavaScript syntax and headless Edge smoke passed. Earlier locked profiles: SCANIA 168 and AI4I 79.
- Operational release is blocked. The next feasible owner-local acceptance action is to provide the authenticated AI4I H1 package and rerun the UI with the verified integrity digest per the launch guide. Independent SCANIA scientific review, protected final test authorization, Vision rights/labels, approved RAG corpus and operational policy/costs are separate gates.

```powershell
git switch codex/source-evidence-integration
git pull --ff-only
git log -1 --oneline
uv run --locked --python 3.11.9 --group dev python -m pytest -q tests/integration tests/rag/test_rag_core.py tests/prediction/test_scania_survival.py tests/prediction/test_scania_rul_data.py
uv run --locked --python 3.11.9 python -m dashboard.server
```

## Follow-up | Official SCANIA documentation

- Branch `codex/scania-document-workspace`, based on draft #94 at `8eedb80`. Run `git log -1 --oneline` for the checkpoint commit.
- Added the approved Version 2 manifest and index builder. Both official PDFs downloaded independently; their SHA-256 hashes matched the existing local copies. Native extraction produced 43 chunks across 13 PDF pages. The original PDFs and index are Git-ignored.
- Eight existing RAG software tests passed. Ollama is available on loopback with local `qwen2.5:3b`. No change to SCANIA model access or release status. No AI4I H1 package located.
- Next: connect verified retrieval and local generation to the dashboard and evaluate exact document/page citations against the real corpus.

```powershell
uv venv --python 3.11.9 rag_env/.venv
uv pip install --python rag_env/.venv/Scripts/python.exe -r rag_env/requirements.txt
.\rag_env\.venv\Scripts\python.exe -m scripts.build_scania_rag
```

## Follow-up | SCANIA retrieval service

- Draft PR [#96](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/96) on `codex/scania-document-workspace` is stacked on #94. Run `git log -1 --oneline` for the checkpoint.
- Added approved document-page integrity checks, the loopback question endpoint, evidence-only search and optional local model with citation verification. Fixed Windows request-body handling for rejected POSTs.
- Windows public RAG/integration selection: 30 passed. Authentic retrieval: 4/4 expected page hits in the top five and 2/2 unsupported questions refused. Optional model evaluation still running.
- Next: implement the seven-page workspace and verify the real RAG and Vision interactions in desktop and mobile browser sessions.

```powershell
uv run --locked --group dev python -m pytest -q tests/rag tests/integration
uv run --locked python -m scripts.evaluate_scania_rag
```

## Follow-up | Industrial research workspace

- Branch `codex/scania-document-workspace`, draft [#96](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/96). Run `git log -1 --oneline` for the checkpoint.
- Added seven linked views, source-specific AI4I probability and review, authentic SCANIA censoring counts, retained Kaggle reference search, SCANIA document chat and document fingerprints. Modified dashboard assets and server, source contracts and integration tests.
- Windows RAG/integration: 33 passed. Actual Edge at 1440 px and 390 px covered all navigation, genuine Vision search and lookup, SCANIA chart, real PDF passage and page links, unsupported questions, and mobile overflow checks. Found a mobile fragment-scroll issue and switched navigation to explicit focus and top positioning.
- AI4I H1 and original-image display/diagnosis remain blocked. Next: verify the scroll refinement, record the real local-model and scientific evidence, and publish delivery with cross-platform CI.

## Follow-up | Verified answers and delivery tests

- Branch `codex/scania-document-workspace`, draft [#96](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/96), workspace commit `40fdab7`. Run `git log -1 --oneline` for the current checkpoint.
- Added two independently checked challenge answers whose citations require an exact retrieved page and passage. Compact local model identifiers resolve to immutable chunk hashes before display. Added genuine retrieval and optional model evaluation commands.
- Real retrieval passed 7/7 (five rank-one document/page hits and two unsupported refusals). The reviewed challenge answers cited pages 2 and 3. Local qwen2.5:3b spot checks cited manuscript page 6 for landmark selection and challenge page 3 for label windows after the citation/context refinements. Earlier generation attempts fell back safely; broad answer quality remains unverified.
- 41 targeted Windows tests passed. Edge verified all pages, real Vision search, a reviewed document answer and linked passage, unsupported refusal, and responsive overflow at desktop, tablet and mobile widths.
- Next: finish the scientific proposal, demo and matrix updates, publish the final checkpoint and verify the latest PR checks.

## Follow-up | Academic demonstration delivery

- Branch `codex/scania-document-workspace`, code commit `cb88cae`, draft [#96](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/96) stacked on #94. Run `git log -1 --oneline` for the delivery checkpoint.
- Updated the project README, architecture, [Windows demo and API guide](../../dashboard/README.md), both RAG guides, [sprint matrix](SPRINT_COMPLETION_MATRIX.md), and [SCANIA comparison proposal](../modeling/scania_train_only_comparison_proposal.md).
- At the code checkpoint, both [integration CI](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/actions/runs/49803491628) and [RAG CI](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/actions/runs/49803491934) passed. The final locked Windows selection passed 41. Authentic retrieval passed seven checks, and two local-model spot answers cited verified pages. Browser smoke passed on desktop, tablet and mobile.
- Next authorized owner-local action: provide the verified AI4I H1 runtime if available and exercise a genuine benchmark row. A reviewer must approve the proposed SCANIA censoring design before fitting. Image rights, industrial action policy, independent model approval and protected test remain separate gates.

```powershell
git switch codex/scania-document-workspace
git pull --ff-only
git log -1 --oneline
uv venv --python 3.11.9 rag_env/.venv
uv pip install --python rag_env/.venv/Scripts/python.exe -r rag_env/requirements.txt
.\rag_env\.venv\Scripts\python.exe -m scripts.build_scania_rag
uv run --locked --python 3.11.9 --group dev python -m pytest -q tests/integration tests/rag tests/prediction/test_scania_survival.py tests/prediction/test_scania_rul_data.py
uv run --locked --python 3.11.9 python -m scripts.evaluate_scania_rag
uv run --locked --python 3.11.9 python -m dashboard.server
```

## Groq platform | provider and bilingual PDF retrieval

- Branch `codex/groq-maintenance-platform` stacked on PR #96 at `658cdf6`. Run `git log -1 --oneline` for this checkpoint.
- Added backend-only Groq account model discovery, explicit public-excerpt opt-in, bounded Retry-After handling, transient retries and verified claim quotations. The dashboard no longer uses Ollama. Both authentic SCANIA PDFs were reindexed under the updated cloud policy, with 43 chunks across 13 pages.
- `.venv\Scripts\python.exe -m pytest -q tests/rag tests/integration` passed 36 tests. `.venv\Scripts\python.exe -m scripts.evaluate_scania_rag` passed 11/11 actual PDF checks in English and French. No key or model identifiers are configured, so no Groq requests were made.
- Next: connect the SHA-verified original Kaggle ZIP to local previews and a separately consented upload-to-Groq workflow. Keep protected model test data closed.

## Groq platform | local Vision and uploads

- Draft PR [#97](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/97), branch `codex/groq-maintenance-platform`. Parent PR #96 is unchanged.
- Verified the original Kaggle archive SHA-256 and three real image IDs. The catalog now supports thumbnails and local previews. Uploads are decoded and re-encoded in memory, and the separately enabled Groq action requires image permission and a configured model. Known catalog bytes remain blocked from cloud uploads while individual rights are unverified. Kaggle reports collection-level CC0.
- Windows public RAG and integration tests: 38 passed. JavaScript syntax passed. Real archive checks decoded Wear/14_.jpg, Wear/7_.png and Wear/13_.png. No cloud credentials found.
- Next: authenticate existing SCANIA models and expose original internal-holdout research cases. Verify the AI4I approved H1 build prerequisites.

## Groq platform | authenticated research and startup

- Branch `codex/groq-maintenance-platform`, draft [#97](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/97). Run `git log -1 --oneline` for the current checkpoint.
- Ran pinned random-original SCANIA Cox PH and Weibull AFT on an authenticated original internal-holdout landmark in Edge. At 48 anonymized steps the first case returned 1.93% and 2.03% uncalibrated recorded-repair risk. Official Test stayed closed. Decision Support identifies the source separately and grants no action authority.
- The local AI4I CSV matches the Mendeley source pin and the 14-column contract. The approved H1 package rebuild stopped before inference because `reports/ai4i/step513_local/task_b_20261215T031028510736Z/candidate.joblib` is absent. The baseline archive is also absent. Existing frozen predictor and authorized SHAP explanations remain usable with the actual H1 package.
- Verified 46 locked Windows tests and JavaScript syntax. Edge verified all seven views, desktop/tablet/mobile, actual SCANIA inference, real archive preview, sanitized upload preview, French page retrieval and the source-specific decision state. Groq key and account identifiers remain unconfigured.
- Next: verify workflow checks and finalize the cross-source acceptance record and launch guide.

## Groq platform | delivery

- Branch `codex/groq-maintenance-platform`, code checkpoint `e1aaca5`, draft [#97](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/97) stacked on #96. Run `git log -1 --oneline` for the final documentation commit.
- Finalized [Windows startup and API](../../dashboard/README.md), [RAG protocol](../rag/multimodal-rag-protocol.md), and [actual acceptance matrix](SPRINT_COMPLETION_MATRIX.md). Fresh shallow checkout served the real app with locked dependencies and the approved PDFs.
- 46 Windows software tests passed. Browser exercised authenticated SCANIA Cox/Weibull, local authentic images and uploads, and French PDF retrieval. English/French PDF spot checks passed 11/11. Integration and RAG CI passed Windows/Linux at the code checkpoint.
- Next owner-local action: configure Groq environment variables, check the account model list and opt in to public excerpts and permitted images. Run a single live PDF acceptance request and one consented image test. Import the verified H1 package when its pinned artifact is available.

```powershell
git switch codex/groq-maintenance-platform
git pull --ff-only
uv run --locked --python 3.11.9 python -m src.rag.groq
.\scripts\start_dashboard.ps1 -EnvFile .env -VisionArchive "$HOME\Downloads\archive.zip" -ScaniaTrainDir "$HOME\Documents\2024-34-2\data"
uv run --locked --python 3.11.9 python -m scripts.evaluate_scania_rag --groq --case 8
```

## Final acceptance | implementation checkpoint

- Branch `codex/groq-maintenance-platform`, starting commit `be86da3`, draft [#97](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/97). Use `git log -1 --oneline` for this checkpoint.
- Preserved the working Groq User-Agent. Added redaction, timeout and model checks, bilingual report persistence, Vision acceptance tooling, exact H1 ZIP restoration, qualified AI4I Train/Validation mode counts, optional local lexical/LSA hybrid ranking, owner-approved local document search and a gated OpenCLIP reference workflow.
- Added a transparent decision assessment with optional bounds, owner-attested calibrated risk, repair/replacement and other action comparisons, source-specific business rules, and human review. Implemented the 48-step SCANIA IPCW comparison runner. The latter refused before opening training inputs because independent approval is unavailable. Existing Official Test locks are unchanged.
- Actual results: 11/11 PDF retrieval/refusal; separate lexical and hybrid 4/4 each, three relevant questions with Recall@5 1.0 and MRR@5 0.6111 for both. English OCR on a render of actual challenge PDF page 2: 13 blocks, 94.99 mean block confidence, two checked source terms. This is a derivative-render check and not authentic scanned-document acceptance. French Tesseract pack absent. AI4I mode counts (Train/Validation): TWF 32/6, HDF 75/23, PWF 75/11, OSF 68/15, RNF 1/0; no protected partition opened or training performed.
- Focused locked integration, RAG and SCANIA comparison checks: 47 passed plus JavaScript syntax. Comprehensive public profiles and real Edge run are in progress. This session's Groq environment is empty, no consented cloud image is available, and the original H1 archive remains absent. The owner previously reported the live French page-6 Groq result at this branch's starting checkpoint.
- Next: record comprehensive results, verify the latest PR CI and finish current reproduction and architecture documentation.

## Final acceptance | delivery record

- Starting `be86da3`; implementation checkpoint `8dbc44d`; delivery is the latest commit on `codex/groq-maintenance-platform`, draft [#97](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/pull/97). #75 is merged. Keep the scientific stack and historical #95 audit separate pending their reviews. See the [merge order](SPRINT_COMPLETION_MATRIX.md#integration-2026-12-22).
- Windows locked public profiles: SCANIA 168 passed, AI4I 79 passed. Final platform, SCANIA survival and approval-gate selection: 56 passed, plus JavaScript syntax. Exact commands are in the [launch guide](../../dashboard/README.md#acceptance-commands). At the implementation checkpoint Windows/Linux integration, RAG, AI4I and SCANIA checks passed.
- Edge checked all seven views across desktop, tablet and mobile, genuine SCANIA holdout results, local original Kaggle preview, sanitized upload, French PDF page links and a labeled software-only cost comparison.
- Actual ignored reports: `data/processed/rag/acceptance-final-lexical.json`, `acceptance-independent-lexical.json`, `acceptance-independent-hybrid.json`, `acceptance-ocr-render-eng.json`, and `data/processed/ai4i_mode_feasibility/qualified-train-validation.json`. No new Groq request or scientific fit executed. The owner-reported prior French Groq page-6 result remains distinct.
- Owners: recover the exact H1 ZIP, supply consented cloud images and account credentials, approve document/reference rights and obtain independent SCANIA review. G2, five-interval model freeze, and protected Official Test are still closed.

```powershell
git switch codex/groq-maintenance-platform
git pull --ff-only
git log -1 --oneline
.\scripts\start_dashboard.ps1 -VisionArchive "$HOME\Downloads\archive.zip" -ScaniaTrainDir "$HOME\Documents\2024-34-2\data"
# With Groq account credentials, account-visible model IDs and explicit public-excerpt consent in this process:
uv run --locked --python 3.11.9 python -m scripts.evaluate_scania_rag --groq --report data/processed/rag/live-groq-acceptance.json
```
