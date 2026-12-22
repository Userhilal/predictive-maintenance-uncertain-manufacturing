# Predictive Maintenance in an Uncertain Manufacturing Process

An academic project exploring **failure prediction, time-to-event estimation, uncertainty-aware maintenance planning, multimodal retrieval, and decision support** in industrial settings.

> **Project status (2026-12-22).** Maintenance Lab has two independent contexts. *Manufacturing* predicts four AI4I failure modes, accepts an optional picture and cites public manuals. *SCANIA fleet* replays real vehicle histories, scores risk and sends proposals to a human approver. [21 of 22 acceptance scenarios passed on real data, and one was not observed](docs/acceptance/README.md). All of it is research use only.
>
> **Earlier scope (2026-12-16).** Maintenance Lab runs authenticated SCANIA research inference, local original Kaggle previews, safe image uploads and bilingual search over the two official SCANIA Version 2 PDFs. Groq text and Vision require account configuration and explicit transfer permission. AI4I binary inference requires the verified H1 package. The 0-of-4 SCANIA joint validation result still blocks calibration freeze and Official Test.

Start with the [platform architecture](docs/architecture/platform.md) and the [dataset usage matrix](docs/datasets/usage_matrix.md). See the [dashboard launch guide](dashboard/README.md) and [sprint completion matrix](docs/progress/SPRINT_COMPLETION_MATRIX.md).

## Objectives

- Predict failures and estimate time to relevant maintenance events where the data supports it.
- Quantify uncertainty and avoid overconfident maintenance recommendations.
- Investigate visually observable faults using images and technical evidence.
- Assess production impact and compare inspection, repair, and replacement options using explicitly documented assumptions or real cost data.
- Produce an explainable interface for maintainers and decision-makers.

## Datasets

| Dataset | Intended contribution | Limitation |
|---|---|---|
| [AI4I 2020 (user-supplied Mendeley data)](https://data.mendeley.com/datasets/5ww3zv87y7/1) | Synthetic manufacturing-style failure classification | Not a longitudinal per-machine RUL dataset |
| [SCANIA Component X](https://researchdata.se/en/catalogue/dataset/2024-34/2) | Real operational histories and repair/time-to-event data | Collected from trucks; owner-local original file and Stage 7 integrity checks passed; supervised target compatibility unresolved |
| [Industrial Machinery Fault Images](https://www.kaggle.com/datasets/zara2099/industrial-machinery-fault-image-dataset/data) | Experimental visual fault classification | Small and mixed-quality image set; labeling and reuse require review |

**These datasets are independent.** No shared machine identifiers link the images, AI4I observations, and SCANIA time series. Do not represent outputs from separate models as synchronized observations of one machine.

See [dataset notes](docs/datasets/README.md) for audit status and data handling guidance.

## Planned system

1. Data understanding, quality audit, and preparation
2. Predictive AI (failure and time-to-event modeling with uncertainty estimates)
3. Multimodal document/image retrieval grounded in evidence
4. Failure impact and maintenance decision support
5. Dashboard, integration, and evaluation

Not all capabilities are directly supported by existing datasets: production links, downtime/costs, and equipment-specific repair-versus-replace decisions need separate evidence or clearly labeled demonstrations.

## Project layout

```text
data/                   # Data download instructions (raw data not committed)
docs/datasets/          # Data provenance and quality notes
docs/architecture/      # System design and evidence boundaries
notebooks/             # Exploratory work once the data phase is approved
AI4I_Kaggle_corrected/  # Authoritative AI4I–Kaggle exploratory view
Three_Source_Integration/ # Independent-evidence catalog and verification
src/preprocessing/      # Original-source preparation and historical utilities
src/prediction/         # Failure and time-to-recorded-repair modeling baselines
src/rag/                # Rights-gated OCR, lexical retrieval and answer contracts
src/integration/        # Independent source contracts
src/decision_support/   # Academic review and abstention policy
src/manufacturing/      # AI4I failure modes and evidence rules
src/fleet.py            # SCANIA fleet replay
src/store.py            # Accounts, proposals, work orders and audit log
dashboard/              # Loopback academic UI and HTTP API
tests/                  # Test documentation
```

## Collaboration

Work on short-lived task branches, open pull requests into `main`, and request review from a teammate. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Data-source and evidence restrictions

For ML training and evaluation, only the three user-provided dataset sources are permitted: Kaggle industrial machinery fault images, SCANIA Component X Researchdata version 2, and Mendeley AI4I 2020. Keep these datasets independent; do not fabricate cross-dataset machine links or paired events.

The approved RAG corpus consists of two public SCANIA Version 2 methodology PDFs. The [source manifest](configs/scania_rag_sources.json) pins official URLs, attribution, rights and SHA-256 fingerprints. Any additional documents require their own provenance and permission record. AI4I observations come from the original publisher-synthetic benchmark. Temporary software fixtures establish test behavior only.

## Data and reproducibility policy

Do **not** commit large raw CSVs, ZIPs, image collections, private documents, API keys, or model outputs. Keep links, download instructions, licenses, checksums, data dictionaries, audit results, and reproducible scripts in the repository. Respect each source's terms and image rights.

## Current priorities

- Review the authenticated SCANIA train-only feasibility findings and submit a predeclared censor-aware design for independent review before further fitting.
- Expand document evaluation before adopting open-ended answers. Confirm permission and provenance before adding approved company or operational documents.
- Preserve the verified three-source catalog, source reports and independent-dataset boundary. Do not infer same-machine links across AI4I, SCANIA and Kaggle images.
- Obtain approved operating policies and genuine costs for production impact, action routing and repair-versus-purchase comparisons.
- Keep the obsolete Phase 2 10,000-row splits and folder-name proxies historical; use `corrected_review_v1` for the qualified exploratory view.
- Retain image label/rights and SCANIA target-semantics blockers. RNF cannot be evaluated on held-out AI4I splits. Protected validation/test partitions remain governed by their existing access rules.
- See [current integration instructions](AI4I_Kaggle_corrected/README.md) before using any generated data.

## License

No license has been selected for this project repository yet. Third-party datasets and documents keep their own licenses and attribution requirements.
