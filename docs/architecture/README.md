# Architecture and evidence boundaries

The owner has accepted [three-source independent-evidence integration](../datasets/three-source-integration.md). The original sources are not synchronized or interchangeable.

| Module | Source and purpose | Evidence boundary |
|---|---|---|
| Tabular mechanism analysis | AI4I eligible internal benchmark | Publisher-synthetic; five native failure flags, with RNF held-out evaluation unsupported |
| Temporal analysis | Original SCANIA histories and native repair/censor outcomes | Separate source/entity and task, preserve as-of cutoff; do not infer five AI4I mechanisms |
| Visual references | Original Kaggle strict photo view | Exploratory associations; no confirmed AI4I visual labels, no permission-dependent use without verified rights |
| Evidence integration | Source-specific outputs | Each output includes source, entity/context ID, task, target semantics, provenance, uncertainty and eligibility; display independently, no combined diagnosis/probability of unrelated entities |
| Document retrieval | Two hash-pinned official SCANIA v2 PDFs, BM25 and sparse TF-IDF, optional loopback LLM | Page-level academic evidence; private, dense semantic and visual corpora remain outside the verified scope |
| Impact and decisions | Human-review routing for AI4I benchmark outputs | Impact and repair/purchase require real costs and approved operating policy |
| Interface | Loopback dashboard for independent source views | Show uncertainty, provenance, limitations and blocked functions |

The three-source catalog provides independent references. Modeling uses as-of cutoffs and vehicle-grouped partitions. The dashboard's loopback HTTP API serves separate context IDs, aggregate SCANIA evidence and metadata-only Vision search. An authenticated H1 package provides optional binary AI4I probabilities. The document service verifies the approved corpus and index, retrieves page-preserving evidence, and optionally requests a cited answer from a configured loopback model. The frontend exposes each stage's availability and review status.

See the [dashboard guide](../../dashboard/README.md) and [readiness matrix](../progress/SPRINT_COMPLETION_MATRIX.md).
