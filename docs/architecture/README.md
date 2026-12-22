# Architecture and evidence boundaries

The [platform architecture](platform.md) describes the current application, and the [design diagrams](uml.md) show its use cases, classes and sequences. The boundaries below still apply.

The owner has accepted [three-source independent-evidence integration](../datasets/three-source-integration.md). The original sources are not synchronized or interchangeable.

| Module | Source and purpose | Evidence boundary |
|---|---|---|
| Tabular mechanism analysis | AI4I eligible internal benchmark | Publisher-synthetic; five native failure flags, with RNF held-out evaluation unsupported |
| Temporal analysis | Original SCANIA histories and native repair/censor outcomes | Separate source/entity and task, preserve as-of cutoff; do not infer five AI4I mechanisms |
| Picture inspection | Kaggle pictures, 153 for training and 66 held out | Local use only, confirmed by the owner. Folder-name labels, unverified rights, no confirmed AI4I visual label |
| Evidence integration | Source-specific outputs | Each output includes source, entity/context ID, task, target semantics, provenance, uncertainty and eligibility; display independently, no combined diagnosis/probability of unrelated entities |
| Document retrieval | Two official SCANIA v2 PDFs and four US government manuals, hash-pinned. French/English lexical retrieval, optional Groq text | Page-level evidence with verified quotations. Only opted-in public excerpts are eligible for cloud transfer |
| Impact and decisions | Impact, routing and options from the user's own values, attached to one diagnosis | Impact and repair/purchase require real costs and approved operating policy |
| Interface | Loopback dashboard for independent source views | Show uncertainty, provenance, limitations and blocked functions |

The loopback dashboard serves independent source contexts. Original training and model hashes gate SCANIA holdout predictions, using saved preprocessing and two existing survival estimators. The separate 48-step IPCW runner fails closed without independently approved and pinned configuration. AI4I uses the owner-configured H1 package and optional frozen SHAP dependencies. Vision previews are sanitized in memory and verified against the owner-local ZIP. Only separately consented eligible uploads can go to Groq Vision. A separate OpenCLIP workflow requires a locally approved normal reference bank and a consented query.

The PDF service verifies its public corpus and restricts Groq responses to retrieved claims with source quotations. BM25/TF-IDF is the default. Local LSA fusion is optional and experimental. Additional approved manuals and policies use a separate, digest-pinned local evidence-only query and cannot become Groq context through that route.

Failure impact calculations receive a declared equipment context, supplied currency, production rate, downtime and cost bounds. The engine ranks only comparable actions under a supplied business rule. Expected cost and probability priority require owner-attested calibration for the same equipment and horizon. Uncalibrated SCANIA risks and independent AI4I, Vision or RAG outputs cannot populate these inputs. Missing data and human approval remain visible.

See the [dashboard guide](../../dashboard/README.md) and [readiness matrix](../progress/SPRINT_COMPLETION_MATRIX.md).
