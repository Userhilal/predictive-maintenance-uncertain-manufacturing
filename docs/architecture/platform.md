# Platform architecture

One local application with two independent contexts, Manufacturing and SCANIA fleet. They share accounts, storage, audit, reports and the model registry. They share no training table, no model input and no score.

Every diagram below describes code that exists in this repository. Measured results are in [the evaluation report](../modeling/evaluation_report.md) and [the acceptance record](../acceptance/README.md), and data roles are in [the dataset usage matrix](../datasets/usage_matrix.md).

## 1. Overall architecture

```mermaid
flowchart LR
  UI["Browser<br/>dashboard/index.html, app.js, page modules"] --> API["dashboard/server.py<br/>dashboard/platform_api.py"]
  subgraph M["Manufacturing"]
    MP["ModePredictor<br/>AI4I"]; VI["DefectInspector<br/>Kaggle pictures"]; FU["fusion.aggregate"]; MD["ManufacturingDocuments<br/>4 PDFs"]
  end
  subgraph S["SCANIA fleet"]
    FL["Fleet<br/>C1, Cox PH, Weibull AFT"]; SD["ScaniaDocuments<br/>2 PDFs"]
  end
  API --> M
  API --> S
  API --> AG["Optional agent<br/>src/agent, LangGraph"]
  AG --> M
  AG --> S
  API --> DS["Impact, routing, planning<br/>src/decision_support"]
  API --> LB["Imported documents<br/>src/rag/library.py"]
  DS --> ST
  LB --> ST
  API --> ST[("SQLite<br/>src/store.py")]
  ML[("MLflow, local<br/>src/mlops")] -. "summary.json" .-> API
  API --> RP["src/reports.py"]
  REG["configs/model_registry.json<br/>path and SHA-256"] --> M
  REG --> S
```

Use-case, class, data, sequence and activity diagrams are in [the design diagrams](uml.md), in French.

A missing package disables its feature. A package whose bytes differ from the registry stops startup.

## 2. Manufacturing pipeline

```mermaid
flowchart TD
  Z["The five failure categories<br/>with the reliability of each model"] --> A["Six readings"] --> V{"Valid and complete?"}
  V -- "invalid" --> E["Error message"]
  V -- "blank field" --> I["Not enough information"]
  V -- "yes" --> R{"Inside the training range?"}
  R -- "no" --> O["Outside the model's range<br/>every mode abstains"]
  R -- "yes" --> P["Four mode models<br/>RNF reported as not supported"]
  P --> Q["« Disposez-vous d'une image du composant<br/>ou du problème détecté ? »"]
  I --> Q
  O --> Q
  Q -- "Non" --> F["Evidence state"]
  Q -- "Oui" --> VI["Separate picture model"] --> F
  F --> G["Documented guidance per predicted mode"]
  F --> IA["Optional: impact with the user's values,<br/>spread to declared machines"] --> RO{"Routing rules"}
  RO --> MT["Maintenance"]
  RO --> RB["Repair or purchase"]
  RO --> HR["Human review"]
  MT --> PP["Proposal with a schedule"]
  RB --> PP
  HR --> PP
  PP --> DC["Decision Center"]
  G --> RP["Manufacturing report<br/>print, PDF or JSON"]
  DC --> RP
```

The operator never selects a failure category. Several modes can be predicted together.

### Impact, routing and options

`src/decision_support/` holds pure functions. The software supplies no business value: each one comes from the user, with its source, and is marked as real or hypothetical. A missing value stays missing. Values can be ranges, and results keep the range.

| Function | Rule |
| --- | --- |
| `case.assess` | Losses and costs per reported failure mode. With several modes, the stop ranges from the longest one to their sum |
| `propagation.spread` | A stop reaches another machine only through a declared link, after its buffer is used up |
| `routing.route` | [`configs/decision_routing.json`](../../configs/decision_routing.json) decides. Weak, uncertain or contradicted evidence always goes to human review. The saved case keeps the version and SHA-256 of the rules |
| `options.compare_options` | Hard limits first (feasibility, budget, longest stop), then a weighted score. Overlapping ranges give no winner |
| `planning.conflicts` | Reports two interventions that need the same person or resource at the same time. It moves nothing |

The thresholds are an academic proposal and need the operator's validation. Fleet evaluations keep their own threshold rule.

## 3. AI4I data lineage

```mermaid
flowchart LR
  CSV["ai4i2020.csv<br/>SHA-256 dc6630cd…"] --> S5["Pinned Stage 5 membership files"]
  S5 --> TR["Train 6,981 rows"] --> CV["5-fold selection of model and thresholds"] --> PK["ai4i_modes package"]
  S5 --> VA["Validation 1,497 rows"] --> EV["One evaluation"] --> PK
  S5 -.-> TE["Protected Test<br/>never opened"]
```

27 rows whose general failure flag disagrees with their mode flags were excluded beforehand by the existing Stage 4 policy.

## 4. Computer vision pipeline

```mermaid
flowchart LR
  U["Picture"] --> D["Safe decode, size limits"] --> Q{"Quality"}
  Q -- "poor" --> P["Poor picture quality"]
  Q --> C["CLIP ViT-B/32 image tower in NumPy"] --> S{"Similar to training pictures?"}
  S -- "no" --> N["Unsupported picture"]
  S --> L["Logistic regression"] --> A{"Anomaly score"}
  A --> R["Anomaly, no anomaly or inconclusive"]
```

The defect type is shown only above a strict score. The sensitivity grid shows which areas changed the score. It does not locate a defect. See [the vision model record](../modeling/vision_defects.md).

## 5. Late evidence aggregation

`src/manufacturing/fusion.py` compares two finished results with fixed rules. It never averages scores and never changes the reading-based result. AI4I and the Kaggle pictures share no machine, so no joint accuracy can be measured or claimed.

| State | When |
| --- | --- |
| Readings only | No picture was supplied |
| Readings with a relevant picture | The visible class can relate to the predicted mode on the declared component, or both show no problem |
| Readings with an inconclusive picture | The picture is poor or inconclusive, or its defect type is unknown |
| Possible contradiction | One source suggests a problem and the other does not |
| Not enough evidence | The readings allow no prediction |
| The picture cannot support this finding | The mode has no visual sign (HDF, PWF), the component does not match, or the picture is out of scope |

## 6. Uncertainty

| Module | What is shown | What is not claimed |
| --- | --- | --- |
| AI4I modes | Uncertain when the five fold models disagree about the threshold. Abstains outside the training range | Calibrated probability. Validation has 6 to 23 failures per mode |
| Pictures | Quality gate, scope gate, an inconclusive band and a withheld type | Location, severity or cause |
| C1 | Ranking score, held-out precision and recall, warnings for short history, missing or unusual values | Probability (`RISK_SCORE_NOT_PROBABILITY`) |
| Survival | Cox PH and Weibull AFT side by side, 10% to 90% model quantiles | Calibration, time to physical failure |

## 7. Manufacturing document retrieval

Four public US government PDFs are indexed in their own collection, separate from the SCANIA papers. Search uses BM25 and TF-IDF and returns pages, not generated text. Guidance for each mode is a reviewed sentence stored with its quotation, document and page in `configs/manufacturing_guidance.json`. It can cover a possible cause, a check, a measurement, prevention, an action, repair or replacement, and safety. Startup fails if a quotation is not on its cited page. A question is refused when it contains a name or code no document mentions, or when no passage holds at least 60% of its words. The answer is then « Aucune recommandation vérifiée dans les documents approuvés. »

**Imported documents** are separate. A signed-in user declares the title, version, rights and confidentiality, then sends a PDF, a picture or a text. The text is read locally in an isolated process, with OCR for scanned pages (Tesseract if present, otherwise Windows). Another person must approve the document before it can be found or cited. Three collections stay apart: general maintenance, company documents and fleet. Passages that look like instructions are never returned.

The guidance covers drill bits and electric motors. AI4I describes a simulated milling process, so the manufacturer's manual takes precedence.

## 8. SCANIA pipeline

```mermaid
flowchart LR
  R["Original readouts"] --> W["Current and three previous readouts"] --> C1["C1 boosting model"] --> K["Risk score"] --> PO{"Score ≥ 0.1140?"}
  R --> SV["Cox PH and Weibull AFT"] --> H["Survival curves to 150 steps,<br/>6, 12, 24, 48-step estimates<br/>and remaining time"]
  PO -- "yes" --> PR["Proposal: inspect Component X"]
  PO -- "no" --> NO["No proposal"]
```

This replays recorded history. No live vehicle is connected. Time stays in anonymized steps.

## 9. SCANIA dataset usage

The nine files and their roles are in [the dataset usage matrix](../datasets/usage_matrix.md#scania-nine-files).

## 10. Training and evaluation protocols

| Model | Selection | Evaluation | Command |
| --- | --- | --- | --- |
| AI4I modes | Six candidates, then [sixteen in a later check](../modeling/evaluation_report.md#model-comparison), 5-fold PR-AUC on Train. Thresholds from the same folds | Validation, once per run | `python -m src.manufacturing.train_modes` |
| Pictures | Regularization by 5-fold macro F1 on 153 development pictures | 66 held-out pictures | `python -m src.prediction.vision.train_defects --archive archive.zip` |
| C1 | None. Existing documented recipe | Must reproduce every recorded holdout metric or it stops | `python -m src.prediction.scania.c1_rebuild` |
| Survival | None. Existing pinned run | Existing holdout report | Not retrained |

The AI4I package was built twice: the second run fixed the published-rule audit only. The model, thresholds and candidate scores are the same.

## 11. Maintenance assistance

The pages work without any agent: fixed code links prediction, evidence rules, guidance and proposals.

An optional [maintenance agent](agent.md) (LangGraph, in French) can chain the same services for a written request. It asks for missing data, abstains, cites its sources and keeps a trace. It can submit a proposal only when the user asks, and it has no tool to approve, to close a work order or to change a result. Three modes are always shown: language model, rules only, and degraded.

A language model is used in two places: the agent, local by default, and optional Groq answers over the SCANIA papers, which need an account and explicit permission.

### One case, five steps

`src/dossier.py` reads the saved records and returns the state of a case: watch, diagnose, understand, decide, act. It also returns the next useful
action and what waits for somebody. The pages, the agent (`read_case_file`, `read_priorities`) and the first page all use it, so they give the same
answer. It computes no score and writes nothing.

```mermaid
flowchart LR
  P[("predictions, proposals,<br/>work orders, reports")] --> D["src/dossier.py"]
  D --> B["Case bar on every page"]
  D --> O["First page: what waits"]
  D --> A["Agent, read only"]
```

## 12. Decision Center

```mermaid
sequenceDiagram
  actor O as Anyone on this computer
  actor A as Approver
  participant API
  participant DB as SQLite
  O->>API: Evaluate vehicle and step
  API->>DB: Save evaluation, replace older pending proposal
  API->>DB: Create one proposal if the score reaches the threshold
  A->>API: Approve or reject, with a reason and the version seen
  API->>DB: One transaction: check role, status, version and model
  DB-->>A: Work order, or a conflict message
```

A manufacturing proposal is submitted by a signed-in person, never by the software, and someone else must approve it.

A repeated evaluation returns the saved one. An older step never creates a proposal. A proposal made by another model package cannot be approved.

## 13. Work order lifecycle

```mermaid
stateDiagram-v2
  [*] --> OPEN: approval
  OPEN --> IN_PROGRESS
  OPEN --> ON_HOLD
  OPEN --> CANCELLED
  IN_PROGRESS --> DONE
  IN_PROGRESS --> ON_HOLD
  IN_PROGRESS --> CANCELLED
  ON_HOLD --> IN_PROGRESS
  ON_HOLD --> CANCELLED
```

Only an approval creates a work order, and each proposal has at most one. Any signed-in user can move it forward, or change its dates and resources while it is active. The declared quantities are compared with the active needs, and a conflict or a shortage must be accepted explicitly. Its action never changes.

## 14. Deployment

One Python 3.11.9 process on `127.0.0.1`, with the locked `uv` environment. Models, data and the database stay under the Git-ignored `data/` folder. Nothing is exposed to the network. The agent and [MLflow](mlops.md) have their own locked environments, because the root lock is frozen. The first start after an update copies the database to `<name>.before-v1.sqlite3`, then adds the new columns. Launch steps are in [the dashboard guide](../../dashboard/README.md).

## 15. Security and auditability

- Requests with a foreign Host or Origin are refused. The page can load only its own files.
- Passwords are typed at a prompt and stored as salted scrypt hashes. Five failures lock a name for 15 minutes. Sessions last 8 hours in an HttpOnly, SameSite=Strict cookie.
- Audit rows are append-only and hash-chained. The monitoring page recomputes the chain. Someone who can write to the database file could rebuild the whole chain, so this detects accidental or partial changes, not a determined owner of the computer.
- Evaluations, diagnoses, impact and reports do not need sign-in. Proposals, imports, decisions, resources and work orders do. Without sign-in, names of people and reserved documents are hidden by the server, in every page, report and agent answer.
- One address may send 600 requests that write or compute per minute, and 30 sign-in attempts. Beyond that the server answers 429. An unexpected error is logged and answered without any detail.
- Pictures must decode as JPEG, PNG or WebP, under 4 MiB and 20 megapixels. On 2026-12-22 the 32 locked packages were checked against the OSV database. One advisory applies to Pillow 13.0.0 (GHSA-rr9w-vmjp-9cg9, no fix published). It concerns `ImageMath` with TIFF files, and the application uses neither.
- Technical monitoring counts requests, errors and response times per route. It never stores a question, a reading or a vehicle.
- Traffic is plain HTTP, which is acceptable only because it never leaves the computer.

## 16. Scientific limitations

- AI4I is simulated. HDF, PWF and OSF labels are formulas of the same readings, so their high scores show formula recovery. TWF is weak (F1 0.15) and RNF cannot be modelled.
- The picture model learned from 153 web pictures labelled by folder name. Type accuracy is 44% on held-out pictures. Its two-step anomaly rule was adopted after a first look at those pictures.
- C1 finds 18 of 61 recorded repairs at the review threshold, and one flag in three is right. The threshold is an academic proposal.
- Survival estimates are not calibrated, and they become meaningless for extreme sensor values. The application warns when it extrapolates. The earlier calibration study passed 0 of 4 candidates, so the official SCANIA Test release stays blocked.
- A recorded repair is not a physical failure.

## 17. Defense demonstration

The steps are in [the defense scenario](../scenario_soutenance.md), in French.
