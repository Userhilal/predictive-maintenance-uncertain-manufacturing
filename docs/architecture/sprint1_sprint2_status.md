# Sprint 1–2 implementation status against the approved workflows

The two supervisor-approved diagrams remain the governing architecture. This document records implementation status only; it does not replace either workflow.

## Project Development Workflow

| Official stage | Sprint 1–2 contribution | Status |
|---|---|---|
| 1. Benchmarking | Existing AI4I, SCANIA and Vision work retained. SCANIA time-to-recorded-repair baselines have now been trained and evaluated on the internal vehicle holdout; calibration and independent validation remain pending. | PARTIAL |
| 2. Planning | Sprint boundaries, target semantics, corpus gates and acceptance criteria documented. | PARTIAL |
| 3. Data Collection | Existing SCANIA source audits reused. No new technical/company corpus supplied yet. | PARTIAL / CORPUS BLOCKED |
| 4. Requirements & Architecture | Existing approved diagrams preserved. Source-specific and evidence contracts documented. | PARTIAL |
| 5. AI Development | SCANIA terminal-landmark survival code and owner-local training were merged in PR #78; calibration and independent validation remain pending. | PARTIAL |
| 6. Multimodal RAG | Rights-gated PDF/image OCR, lexical retrieval and local LLM adapter were merged in PR #79; the real corpus and visual embeddings remain blocked. | PARTIAL |
| 7. Decision Support | Not part of these two sprints. | NOT_STARTED |
| 8. Integration & Testing | Public unit tests and CI workflows added; full end-to-end integration awaits real local data and approved documents. | PARTIAL |

## System Functional Workflow

| Official block | Sprint 1–2 status |
|---|---|
| A. Machine Operational Data | Original SCANIA time-series and TTE source remain separate and authenticated; one retrospective landmark per vehicle is used for the new TTE experiment. |
| B. Technical & Company Documents | Source manifest and local ingestion gate exist. No authentic approved corpus is currently indexed. |
| C. Predictive AI | Kaplan–Meier, Cox PH and Weibull AFT implementation was merged in PR #78. It estimates time to recorded repair/censoring, not validated physical RUL. Calibration remains pending. |
| D. Multimodal RAG | OCR and evidence-grounded text retrieval code were merged in PR #79. Dense semantic and CLIP visual retrieval remain disabled pending model/corpus rights approval. |
| E–I. Impact, routing, decision support, repair/purchase and dashboard | Not implemented in these two sprints; remain in the approved downstream architecture. |

## Evidence and limitations

- The owner's local read-only TTE/readout audits reported 23,550 matched vehicles, 1,122,452 sensor readouts, 105 sensor features, 2,272 recorded repairs and 21,278 right-censored vehicles.
- Software tests use small in-memory fixtures only; these are not source data, training data, model-performance evidence or a RAG corpus.
- Owner-local SCANIA time-to-recorded-repair training completed on 2026-12-15. Internal-holdout metrics are recorded in `docs/modeling/scania_rul_tte_protocol.md`; they do not validate physical RUL.
- No real OCR run, local LLM run, RAG relevance benchmark or industrial validation is claimed.
- Official validation/test partitions remain unopened.
- AI4I G2, SCANIA Test and Vision rights/indexing restrictions remain unchanged.
