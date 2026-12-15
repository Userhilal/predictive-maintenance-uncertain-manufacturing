# Predictive Maintenance in an Uncertain Manufacturing Process

An academic project exploring **failure prediction, time-to-event estimation, uncertainty-aware maintenance planning, multimodal retrieval, and decision support** in industrial settings.

> **Project status (2026-12-15):** The qualified AI4I–Kaggle exploratory work, SCANIA source audits and Vision technical demo are retained with their original evidence boundaries. A SCANIA time-to-recorded-repair survival baseline (Kaplan–Meier, Cox PH and Weibull AFT) has now been trained and evaluated on the existing internal vehicle holdout; it is **not validated physical RUL**, and calibration / independent validation remain pending. A rights-gated PDF/image OCR and local lexical RAG software baseline is implemented, but **no authentic approved technical/company corpus has been supplied or indexed**, so no real RAG answer or relevance score is claimed. Dense semantic and CLIP visual retrieval remain disabled. Decision-support and dashboard capabilities are not yet implemented.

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
src/decision_support/   # Planned impact and maintenance decisions
dashboard/              # Planned UI
tests/                  # Test documentation
```

## Collaboration

Work on short-lived task branches, open pull requests into `main`, and request review from a teammate. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Data-source and evidence restrictions

For ML training and evaluation, only the three user-provided dataset sources are permitted: Kaggle industrial machinery fault images, SCANIA Component X Researchdata version 2, and Mendeley AI4I 2020. Keep these datasets independent; do not fabricate cross-dataset machine links or paired events.

The technical/company documents shown in the approved System Functional Workflow belong to a **separate RAG evidence corpus**, not to the ML datasets. They may be indexed only after the owner supplies authentic documents and records their actual source, owner, version, license, rights evidence and confidentiality in the local manifest. No such approved corpus has yet been supplied or indexed. Do not invent manuals, company policies, prices, suppliers, contracts, maintenance histories, sensor readings, faults or image examples. Temporary strings used inside isolated software unit tests are test fixtures only; they are never project corpus, training data or evidence. AI4I itself is synthetic **in the original Mendeley publication**; that is source data, not material we generate. Never replace missing SCANIA source files with mock observations or test fixtures. If original files are unavailable, leave validation pending.

## Data and reproducibility policy

Do **not** commit large raw CSVs, ZIPs, image collections, private documents, API keys, or model outputs. Keep links, download instructions, licenses, checksums, data dictionaries, audit results, and reproducible scripts in the repository. Respect each source's terms and image rights.

## Current priorities

- Review the owner-local SCANIA survival report; perform calibration and bootstrap uncertainty analysis, then seek independent validation before making any physical-RUL or deployment claim.
- Obtain authentic, rights-cleared technical/company documents; install and verify OCR dependencies, select a local LLM, and conduct human-reviewed retrieval evaluation before claiming RAG functionality on real evidence.
- Preserve the verified three-source catalog, source reports and independent-dataset boundary. Do not infer same-machine links across AI4I, SCANIA and Kaggle images.
- Continue requirements and architecture work for production impact, decision routing, repair-versus-purchase support and dashboard; use real evidence or explicitly stated assumptions only.
- Keep the obsolete Phase 2 10,000-row splits and folder-name proxies historical; use `corrected_review_v1` for the qualified exploratory view.
- Retain image label/rights and SCANIA target-semantics blockers. RNF cannot be evaluated on held-out AI4I splits. Protected validation/test partitions remain governed by their existing access rules.
- See [current integration instructions](AI4I_Kaggle_corrected/README.md) before using any generated data.

## License

No license has been selected for this project repository yet. Third-party datasets and documents keep their own licenses and attribution requirements.
