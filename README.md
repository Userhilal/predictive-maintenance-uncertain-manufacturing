# Predictive Maintenance in an Uncertain Manufacturing Process

**Maintenance Lab** is an academic application for studying predictive maintenance when the evidence is incomplete. It runs on one computer, in French, and never acts on its own.

**Soutenance PFA.** La version intégrée du 23 décembre est sur `main`. La [recette de finalisation](docs/finalisation/RECETTE_2026-12-29.md) distingue les résultats historiques des contrôles rejoués et des conditions encore ouvertes. La publication de `v1.0.0` reste liée au choix de la licence.

**Differential validation, 2026-12-29:** [reprise audit and evidence](docs/finalisation/reprise_codex/BILAN_REPRISE.md), [handover](CODEX_HANDOVER.md) and [defense material](docs/finalisation/reprise_codex/SOUTENANCE.md). The dedicated branch corrects retrieval evaluation and browser diagnostics, and provides a tested one-command launcher for the installed application and MLflow. It does not retrain any frozen model or claim improved French retrieval. On an installed Windows checkout: `.\agent_env\.venv\Scripts\python.exe -m scripts.start_platform`.

It has two independent contexts:

- **Industrial equipment.** Predicts AI4I failure modes from six readings, accepts an optional picture, and gives recommendations with a quotation and a page. With the user's own values, it estimates the impact, routes the case to maintenance, repair or purchase, or human review, and prepares a planned proposal. The schedule reports conflicts and missing parts. A what-if simulation and exact contributions explain each score.
- **SCANIA fleet.** Replays real truck histories, scores the risk of a recorded repair, shows survival curves, and sends inspection proposals to a human approver.

Only an approver account can accept or refuse a proposal, and never the author's own proposal for industrial equipment. A chained journal keeps every decision. Visitors without an account do not see who proposed, planned or decided, nor their comments.

Après [l’installation des artefacts locaux](dashboard/README.md), lancez l’application, l’agent et MLflow depuis PowerShell.

```powershell
.\scripts\start_platform.ps1
```

L’interface et l’API partagent l’adresse [127.0.0.1:8765](http://127.0.0.1:8765/). MLflow s’ouvre sur [127.0.0.1:5000](http://127.0.0.1:5000/). Pour lancer uniquement l’application et son agent, utilisez `.\scripts\start_dashboard.ps1 -Agent -VisionArchive data/raw/industrial_fault_images.zip`.

## Results in short

| Part | What works | What does not |
| --- | --- | --- |
| Failure modes | F1 0.94 to 1.00 on three modes | These modes are formulas in a simulated dataset. Tool wear F1 is 0.15, and random failures have no model |
| Pictures | Flags 49 of 53 damaged parts held out, and 87% in repeated validation | Defect type accuracy is 44%. Some unrelated pictures get an answer. Labels and image rights are unverified |
| SCANIA risk | Reviewing 5% of vehicles finds 31 of 120 repairs, against 4 by age alone | Two flags in three are false at the review threshold |
| SCANIA survival | C-index 0.75 | Not calibrated: 0 of 4 candidates passed, so the official Test stays closed |
| Documents | All 25 quotations are on their cited page. 10 of 10 unrelated questions refused on a fresh set | Only 2 of 10 new questions in French get the right page. Small question sets, written by the developer |

[Thirty of 31 acceptance scenarios passed](docs/acceptance/README.md), and one was not observed. All 26 interface checks and 17 decision steps passed in the [final validation](docs/finalisation/FINAL_E2E_VALIDATION.md), in French. **This is a research prototype. It is not validated for industrial use.**

## Documentation

Pour la soutenance, consultez le [dossier PFA](docs/finalisation/soutenance/), le [guide de démonstration](docs/finalisation/FINAL_DEMO_GUIDE.md) et les [limites scientifiques](docs/finalisation/FINAL_LIMITATIONS.md).

| To | Read |
| --- | --- |
| Install and start on Windows | [Launch guide](dashboard/README.md) |
| Use the application | [Guide utilisateur](docs/guide_utilisateur.md), in French |
| Present the project | [Scénario de soutenance](docs/scenario_soutenance.md), in French |
| Check the measurements | [Scientific evaluation report](docs/modeling/evaluation_report.md) |
| Know the limits of each model | [Model cards](docs/modeling/model_cards.md) |
| See the acceptance tests | [Acceptance record](docs/acceptance/README.md) |
| Understand the design and both workflows | [Platform architecture](docs/architecture/platform.md) |
| Use and check the maintenance agent | [Agent](docs/architecture/agent.md), in French |
| See the use cases, classes and sequences | [Diagrammes de conception](docs/architecture/uml.md), in French |
| Compare with existing solutions | [Comparatif](docs/benchmark.md), in French |
| Follow the schedule | [Planning](docs/progress/planning.md), in French |
| Follow experiments and statuses | [MLflow and monitoring](docs/architecture/mlops.md), in French |
| Read the scientific audit | [Audit scientifique](docs/modeling/scientific_audit.md), in French |
| See the complete run on a second Windows computer | [Complete acceptance](docs/acceptance/README.md#complete-acceptance) and [Validation Windows](docs/acceptance/windows_validation.md), in French |
| Install, back up, restore and fix common problems | [Guide de déploiement](docs/finalisation/FINAL_DEPLOYMENT_GUIDE.md), in French |
| Run the tests | [Test commands](tests/README.md) |
| Start with Docker | [Docker](docs/architecture/docker.md), in French |
| Restore the private model packages | [Artefacts locaux](docs/progress/artifacts.md), in French |
| Resume the work | [Suivi des tâches](docs/finalisation/FINAL_TASK_TRACKER.md) and [compliance matrix](docs/progress/COMPLIANCE_MATRIX.md), in French |
| Trace each dataset | [Dataset usage matrix](docs/datasets/usage_matrix.md) |
| Follow the earlier sprints | [Sprint completion matrix](docs/progress/SPRINT_COMPLETION_MATRIX.md) and [checkpoint before the final merge](docs/progress/ASMAA_CHECKPOINT.md) |

## Datasets

| Dataset | Intended contribution | Limitation |
|---|---|---|
| [AI4I 2020 (user-supplied Mendeley data)](https://data.mendeley.com/datasets/5ww3zv87y7/1) | Synthetic manufacturing-style failure classification | Not a longitudinal per-machine RUL dataset |
| [SCANIA Component X](https://researchdata.se/en/catalogue/dataset/2024-34/2) | Real operational histories and repair/time-to-event data | Collected from trucks; files match the publisher's checksums; the target is a recorded repair, not a verified failure |
| [Industrial Machinery Fault Images](https://www.kaggle.com/datasets/zara2099/industrial-machinery-fault-image-dataset/data) | Optional picture inspection | Small and mixed-quality set; labels and individual rights unverified |

**These datasets are independent.** No shared machine identifiers link the images, AI4I observations, and SCANIA time series. Do not represent outputs from separate models as synchronized observations of one machine.

**AI4I 2020 is a benchmark simulated by its authors.** Its failure labels do not establish performance on an operating factory.

See [dataset notes](docs/datasets/README.md) for audit status and data handling guidance.

## Project layout

```text
data/                   # Data download instructions (raw data not committed)
docs/datasets/          # Data provenance and quality notes
docs/architecture/      # System design and evidence boundaries
docs/finalisation/      # Final audit, validation, guides and evidence
configs/                # Model registry, rules and pinned sources
AI4I_Kaggle_corrected/  # Authoritative AI4I–Kaggle exploratory view
Three_Source_Integration/ # Independent-evidence catalog and verification
src/preprocessing/      # Original-source preparation and historical utilities
src/prediction/         # Failure, picture and time-to-recorded-repair models
src/rag/                # Rights-gated OCR, lexical retrieval and answer contracts
src/integration/        # Independent source contracts
src/decision_support/   # Impact, routing, repair or replacement, planning
src/manufacturing/      # AI4I failure modes and evidence rules
src/fleet.py            # SCANIA fleet replay
src/store.py            # Accounts, proposals, work orders and audit log
src/monitoring.py       # Drift of the entered readings against the training data
src/backup.py           # Verified backup and restore
src/agent/              # Optional LangGraph maintenance agent
src/mlops/              # Local MLflow history and statuses
agent_env/, mlops_env/  # Their locked environments
dashboard/              # Loopback academic UI and HTTP API
scripts/                # Setup, evaluation and acceptance commands
tests/                  # Automated tests
```

## Collaboration

Work on short-lived task branches, open pull requests into `main`, and request review from a teammate. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Data-source and evidence restrictions

For ML training and evaluation, only the three user-provided dataset sources are permitted: Kaggle industrial machinery fault images, SCANIA Component X Researchdata version 2, and Mendeley AI4I 2020. Keep these datasets independent; do not fabricate cross-dataset machine links or paired events.

Two separate document collections are approved: two public SCANIA Version 2 methodology PDFs, and four public US government manuals on drill bits, motors and maintenance practice. Their manifests ([SCANIA](configs/scania_rag_sources.json), [industrial](configs/manufacturing_rag_sources.json)) pin official URLs, attribution, rights and SHA-256 fingerprints. Any additional documents require their own provenance and permission record. AI4I observations come from the original publisher-synthetic benchmark. Temporary software fixtures establish test behavior only.

## Data and reproducibility policy

Do **not** commit large raw CSVs, ZIPs, image collections, private documents, API keys, or model outputs. Keep links, download instructions, licenses, checksums, data dictionaries, audit results, and reproducible scripts in the repository. Respect each source's terms and image rights.

## Open points

- The Kaggle pictures stay local. The owner confirmed their use for this project, but their labels and individual rights are unverified ([#43](https://github.com/Userhilal/predictive-maintenance-uncertain-manufacturing/issues/43)).
- `vision_env` is an older, separate experiment. Its pinned Pillow, torch and transformers versions have known vulnerabilities, so use it only with trusted files. The application does not use it.
- A calibrated SCANIA model needs a new design, written and approved before any fitting. Until then the official Test stays closed.
- Real costs and operating rules must come from an equipment owner. The application invents none.
- The first Phase 2 splits of 10,000 AI4I rows are historical. Use the [corrected view](AI4I_Kaggle_corrected/README.md).

## License

No license has been selected for this project repository yet. Third-party datasets and documents keep their own licenses and attribution requirements.
