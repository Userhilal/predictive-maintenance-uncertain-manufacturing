# Maintenance Lab on Windows

The application runs on this computer only, at `127.0.0.1`. Its interface is in French. The [user guide](../docs/guide_utilisateur.md) explains the pages.

## Quick start

On an installed computer, one command starts the application, its agent and MLflow. It installs and trains nothing:

```powershell
.\agent_env\.venv\Scripts\python.exe -m scripts.start_platform
```

Open [127.0.0.1:8765](http://127.0.0.1:8765/). MLflow is at [127.0.0.1:5000](http://127.0.0.1:5000/). `Ctrl+C` stops only what this command started. `--port 8790 --mlflow-port 5001` chooses other ports, `--check` verifies both services then stops them, and `--help` lists the optional research files. The picture archive is used when `data/raw/industrial_fault_images.zip` exists. Logs stay in `data/processed/app/runtime/`, outside Git.

**First time on a computer.** You need Windows 10 or 11, [Git](https://git-scm.com/) and [uv](https://docs.astral.sh/uv/). uv installs Python 3.11.9 and the locked packages on first launch. From the repository root, this command prepares the environments, imports the MLflow history, then starts everything:

```powershell
.\scripts\start_platform.ps1
```

To start the application alone, without the agent or MLflow, use `.\scripts\start_dashboard.ps1`.

If PowerShell refuses to run the script, start the server directly:

```powershell
uv run --locked --python 3.11.9 --group plots python -m dashboard.server --vision-archive "$HOME\Downloads\archive.zip"
```

A fresh clone holds no model and no data, because they are Git-ignored. The application then starts and says which models are not installed. See [local models and accounts](#local-models-and-accounts).

| Problem | Solution |
| --- | --- |
| The port is already used | Add `--port 8790` (`-Port 8790` for a `.ps1` script) and open that address |
| « SHA-256 mismatch » at startup | A model file changed. Restore the original, do not edit the registry |
| « SCANIA index does not match the approved source manifest » | The index was built with other line endings. Rename `data/processed/rag/scania-v2/index-groq-v1`, then [build it again](#document-index-and-optional-assets) |
| A page says « Non installé » | That package is missing. Build it as described below |

**With Docker instead:** `docker compose up --build`. See [the Docker guide](../docs/architecture/docker.md), in French.

## Maintenance agent

```powershell
.\scripts\start_dashboard.ps1 -Agent
```

The agent is in **Assistant documentaire**, tab **Agent de maintenance**. Fixed rules choose the tools, and every answer is assembled on this computer from their results.

Groq is optional. To offer it, check the Free plan of the account, then follow the [secure setup guide](../docs/agent/finalisation/SETUP_GROQ.md), which saves the key encrypted, outside the repository. The page then shows a consent box. Without a tick, nothing leaves the computer. With a tick, that single request sends the question and the results of the models. Quotations, pictures, people, stocks and costs stay here. The page always shows which mode answered. Tools, modes, limits and measures: [agent documentation](../docs/architecture/agent.md), in French.

### Multilingual search of the manuals, experimental

The default search compares words, and is weak when a French question targets an English manual. An experimental search is available: set `MANUFACTURING_RAG_CONFIG=configs/manufacturing_rag_round2_frozen.json` before the start. It needs its own index and encoders on this computer. If one is missing, the application uses the word search and says so on the page. [Method, results and limits](../docs/rag/round2/RESULTS.md).

## MLflow

```powershell
.\scripts\start_mlflow.ps1 -Import
```

This imports the documented results, without any training, and opens MLflow at [127.0.0.1:5000](http://127.0.0.1:5000/). **Administration**, tab **Expériences**, shows the same summary. See [MLflow and monitoring](../docs/architecture/mlops.md).

## Document index and optional assets

Build the approved SCANIA PDF index once from the repository root.

```powershell
uv venv --python 3.11.9 rag_env/.venv
uv pip install --python rag_env/.venv/Scripts/python.exe -r rag_env/requirements.txt
.\rag_env\.venv\Scripts\python.exe -m scripts.build_scania_rag
```

The optional asset arguments enable the authenticated original Kaggle previews and SCANIA research cases. The SCANIA source verification can take a few minutes on first startup.

```powershell
.\scripts\start_dashboard.ps1 -VisionArchive "$HOME\Downloads\archive.zip" `
  -ScaniaTrainDir "$HOME\Documents\2024-34-2\data"
```

Run `.\scripts\start_dashboard.ps1` by itself for the local PDF and upload-preview workflows without those assets.

## Local models and accounts

The **Diagnostic industriel** and **Surveillance de flotte** pages need local packages. `configs/model_registry.json` lists each path and SHA-256, and the application loads only matching files. The packages are Git-ignored. **To get the evaluated models on another computer, transfer them** with [the export and restore commands](../docs/progress/artifacts.md): the hashes stay the same. Rebuilding trains new models with new hashes, and needs the agreement of both owners. To do so, run these commands, then put the printed paths and hashes in the registry:

```powershell
uv run --locked --python 3.11.9 python -m src.manufacturing.train_modes
uv run --locked --python 3.11.9 --group plots python -m src.prediction.vision.train_defects --archive "$HOME\Downloads\archive.zip"
uv run --locked --python 3.11.9 python -m src.prediction.scania.c1_rebuild
```

The C1 rebuild needs the original SCANIA training files, and the picture model needs the CLIP weights in the local Hugging Face cache. The manuals index is built with `scripts/build_manufacturing_rag.py` in the `rag_env` environment.

Approving a proposal needs an account. The password is typed at the prompt:

```powershell
uv run --locked --python 3.11.9 python -m src.store YOUR_NAME --role approver
```

Use `--role operator` for someone who may update work orders but not approve. Records are stored in `data/processed/app/maintenance.sqlite3`. Back up the accounts, records and imported documents with one command, even while the application runs. The backup is restored once in a temporary folder to check it:

```powershell
uv run --locked --python 3.11.9 python -m src.backup create
```

Restore into a new folder, never over existing data, then start the application with `--database`:

```powershell
uv run --locked --python 3.11.9 python -m src.backup restore data\backups\NAME.zip C:\NEW_FOLDER
```

The ZIP holds accounts and private documents. Keep it private.

Follow [the defense scenario](../docs/scenario_soutenance.md) for a guided tour, in French.

## Groq Cloud

Groq is optional, and only its Free plan is used. This command checks your key and saves it, encrypted by Windows for your account, outside the repository. Nobody else can read it back, and it is never printed:

```powershell
.\agent_env\.venv\Scripts\python.exe -m scripts.configure_groq
```

The main launch command then loads the key for the application only, not for MLflow. `--no-groq` ignores it for one launch. `--status` shows what is saved, `--remove` deletes it. The [configuration guide](../docs/agent/finalisation/SETUP_GROQ.md) is in French.

| Use | Model on the Free plan | Sent, after consent for each request |
| --- | --- | --- |
| Maintenance agent | `openai/gpt-oss-20b` | The question and the results of the models |
| Answers about the fleet data | `openai/gpt-oss-20b` | The question and public excerpts |
| Picture observation | `qwen/qwen3.8-27b`, a preview model | The picture, without its metadata |

**Administration**, tab **État du système**, shows a service as operational only after a real reply since the server started. **Vérifier maintenant** sends a small sum and a coloured square. The industrial manuals are never sent: their source record does not allow remote processing.

Without the launcher, the server reads the same settings from the variables of [.env.example](../.env.example).

In **Assistant documentaire**, tab **Données de flotte**, query in English or French. The workspace shows exact linked PDF pages and verified supporting quotations for Groq claims. With cloud generation unavailable, matching passages and the two previously reviewed questions remain accessible. In **Administration**, tab **Outils**, search for `wear` to review local original previews, or upload a permitted JPEG, PNG or WebP. Cloud analysis requires an enabled model and confirmation for that specific upload. Original Kaggle image bytes remain local while individual rights are unresolved. Camera metadata is stripped from re-encoded previews and cloud requests.

The earlier owner-reported spot check used `openai/gpt-oss-20b` and cited manuscript page 6 for the French landmark-selection question. Verify the account list again before broader live testing. To opt in to corpus-local LSA hybrid ranking, set `RAG_ENABLE_LOCAL_HYBRID=1` before launch. The separate page-judgment evaluation measured the same ranking for lexical and hybrid; lexical remains the default.

## Academic AI4I

The binary package is the pinned H1 release, distinct from mode-level inference. Provide the original verified H1 directory and independent trusted integrity digest per the [transfer guide](../docs/modeling/ai4i_h1_inference.md). Set `$verifiedH1Python` to that guide's verified interpreter. Enable `-Ai4iExplain` only with its pinned explanation dependencies. The full vision path also needs the pinned Pillow dependency from the project's plots group in that environment.

```powershell
uv run --locked --python 3.11.9 python -m scripts.restore_ai4i_h1 'C:\path\to\ai4i-rf-sigmoid-v1.0.0-h1.zip' 'C:\path\to\verified\ai4i-h1'
$trustedH1IntegritySha256 = '994e1cdd8dd0fa0bd88dc9bd7b827b0edeb0d0bc3bbea92a8f7d228b3ba5e585'
.\scripts\start_dashboard.ps1 -VerifiedPython $verifiedH1Python `
  -Ai4iPackage 'C:\path\to\verified\ai4i-h1' -Ai4iIntegritySha256 $trustedH1IntegritySha256
```

## Imported documents

The bibliothèque tab of **Assistant documentaire** accepts PDF, PNG, JPEG and text files up to 20 MiB. Reading a PDF or a picture needs the `rag_env` environment above. Scanned pages use Tesseract when it is installed, otherwise the recognition built into Windows. Files are kept in `data/processed/app/documents`, outside Git. Another person must approve each document before it can be cited.

## Equipment impact

Step 4 of **Diagnostic industriel** links a diagnosis to its impact, its routing and a comparison between repair and replacement. The thresholds are in `configs/decision_routing.json`. They are an academic proposal: after a change, restart the application. Saved cases keep the version and fingerprint they used.

For a calculation without a diagnosis, use **Centre de décisions**, tab **Comparer des coûts**, to declare an equipment identifier, provenance and currency. Select owner operating inputs or a labeled planning scenario. The form leaves missing values blank. Enter direct action costs, durations, downtime and an optional business rule to compare inspection, monitoring, repair, replacement and expert escalation. Expected cost and probability priority require separately attested calibrated evidence for the same equipment and horizon. The app never substitutes SCANIA research estimates for those inputs. The owner-input export removes identifiers, source references and the entered cost and probability values. Every output requires technical confirmation and human approval.

## Interface files

The interface uses plain JavaScript modules, with no build step and no external asset.

| File | Role |
| --- | --- |
| `index.html`, `app.css`, `logo.svg` | Structure, icons, layout and logo |
| `experience.css` | Look and movement: colours, buttons, drawings, transitions. Read after `app.css` |
| `scene.js`, `motion.js` | Animated motor and truck, pause button; counters and menu marker |
| `scenes/*.webp` | Layers of the two drawings, 340 KB in all |
| `core.js`, `chart.js` | Requests, labels, navigation and charts |
| `journey.js` | The open case on every page: its five steps and the next action, read from the server |
| `app.js` | Start-up, account and overview |
| `assessment.js` | Impact, routing, comparison and proposal steps of a diagnosis |
| `simulate.js` | Exact contributions and what-if simulation |
| `planning.js`, `resources.js` | Schedule, conflicts and changes of dates; declared resources |
| `monitoring.js` | Data quality, drift and scores |
| `library.js` | Import, approval and search of documents |
| `diagnosis.js`, `fleet.js`, `decisions.js`, `costs.js`, `assistant.js`, `agent.js`, `reports.js`, `admin.js`, `research.js` | One page or tab each |
| `report.css`, `report.js` | Printable report |

The motor and the truck are illustrations, labelled as such on screen. Their layers come from the reference picture that Hind supplied for the visual direction. They show no measurement, no position and no fault. The motor speed follows the typed rotation speed only as a reading aid. Movement stops with the pause button, when the drawing leaves the screen, and when the system asks for reduced motion.

A new script must be added to `SCRIPTS` in `server.py`, which lists the files the server may send. Dataset names appear only under **Administration** and in report provenance.

## Local API

| Request | Contract |
| --- | --- |
| `GET /api/health`, `GET /api/status` | Réponse du serveur, état des fournisseurs et provenance scientifique. |
| `POST /api/groq/check` | Vérification réelle des modèles Groq configurés, une fois par minute au plus. Compte requis. Aucune donnée de l'utilisateur n'est envoyée. |
| `GET /api/readiness` | État des six modules locaux. Code 503 et liste des modules indisponibles en mode dégradé. |
| `POST /api/ai4i` | JSON with `ai4i:` context and six physical fields |
| `POST /api/scania/predict` | JSON with one listed original holdout `context_id`; uncalibrated risks, model spread and hashes |
| `GET /api/vision/search?q=wear`, `GET /api/vision?image_id=<sha256>` | Retained Kaggle metadata search and exact lookup |
| `GET /api/vision/preview?image_id=<sha256>` | Sanitized local JPEG from the authenticated ZIP |
| `POST /api/vision/upload`, `POST /api/vision/analyze` | Raw still image with matching MIME type, up to 4 MiB. Cloud analysis also needs `X-Image-Cloud-Consent: yes` |
| `POST /api/rag` | `question`, filtres facultatifs `document` et `page`. La rédaction Groq, si elle est configurée, exige `cloud_consent: true` pour chaque question publique. La recherche locale renvoie les citations ou motive son refus. |
| `POST /api/decision/impact` | Equipment/context/provenance, currency, optional inputs, action costs/durations and business rule. Returns partial impact, constraints, calculation trace and review status |

### Platform routes

Errors are JSON `{"error": …}`: 400 invalid request, 403 sign-in or role missing, 404 unknown address, 409 conflict, 429 too many requests in one minute, 503 missing package. Without sign-in, names of people are hidden and reserved documents are not listed.

| Request | Contract |
| --- | --- |
| `POST /api/login`, `POST /api/logout`, `GET /api/session` | Local account session |
| `POST /api/manufacturing/predict` | JSON `record` with six readings. Blank readings are reported, never filled in |
| `POST /api/manufacturing/simulate` | JSON `before`, `after`, optional `vary`. Runs the model twice and records nothing |
| `GET /api/manufacturing/examples` | Real rows of the AI4I Validation part, offered in the form |
| `POST /api/manufacturing/image?diagnosis=<id>&component=<name>` | Raw picture, up to 4 MiB. Component is `cutting_tool`, `mechanical_part` or `unknown` |
| `POST /api/manufacturing/catalog-image` | JSON `diagnosis`, `image_id`, `component` |
| `POST /api/manufacturing/image/remove` | JSON `diagnosis`. Removes the picture evidence, keeps the prediction and adds an audit entry |
| `POST /api/manufacturing/documents` | JSON `question`; matching manual pages |
| `GET /api/manufacturing/diagnosis?id=<id>` | A saved diagnosis with its impact and proposal |
| `GET /api/decision/rules` | Routing rules in use, with version and SHA-256 |
| `POST /api/manufacturing/assessment` | JSON `diagnosis`, `values`. `values: null` retire l’évaluation. Les valeurs d’exploitation exigent un compte pour la lecture et la modification. Le scénario hypothétique reste disponible en démonstration. |
| `POST /api/manufacturing/proposal` | JSON `diagnosis`, `action`, `reason`, `plan`. Needs sign-in |
| `GET /api/documents`, `GET /api/documents/page?id=<id>&page=<n>`, `GET /api/documents/file?id=<id>` | Imported documents the reader may see |
| `POST /api/documents/declare`, `POST /api/documents/upload?document=<id>`, `POST /api/documents/decide` | Declaration, file, then decision by another person. Needs sign-in |
| `POST /api/documents/search` | JSON `question`, `context`; matching passages with their page |
| `GET /api/fleet/vehicles?q=<digits>&sort=risk&offset=<n>`, `GET /api/fleet/vehicle?id=<number>&sensor=<name>` | Vehicle list and history |
| `POST /api/fleet/evaluate` | JSON `vehicle`, `step`. Repeating it returns the saved evaluation |
| `GET /api/decisions`, `POST /api/decisions/decide` | Proposals; approver decision with `proposal`, `version`, `decision`, `reason` |
| `POST /api/work-orders/advance` | JSON `work_order`, `status`, optional `version`. Needs sign-in. `DONE` and `CANCELLED` need a `note`. `DONE` takes the planned parts from the declared stock, or only those listed in `used` |
| `POST /api/work-orders/plan` | JSON `work_order`, `version`, `plan`, optional `accept_conflicts`. Needs sign-in. Answers 409 for a conflict or a stock shortage |
| `GET /api/resources`, `POST /api/resources/save` | Declared people, tools and parts. Needs sign-in |
| `GET /api/monitoring` | Data quality, drift of the readings and score distribution, or the reason why there is none |
| `GET /api/agent/status`, `POST /api/agent/ask`, `GET /api/agent/runs`, `GET /api/agent/run?id=<id>` | Agent state and request, with optional `cloud_consent`, `parent_run`, or `memory` for a visitor. The answer returns the next `memory`, which is not stored. Saved requests are readable by their signed-in author only |
| `GET /api/experiments` | Summary of the MLflow history |
| `POST /api/manufacturing/report`, `POST /api/fleet/report`, `GET /reports/<id>` | Create and open a report |
| `GET /api/records` | The latest 200 analyses with their newest report |
| `GET /api/overview` | First page: what waits for somebody, planned interventions, exposed vehicles, latest analyses |
| `GET /api/dossier?context=MANUFACTURING&id=<number>` | One case: result, five steps, next action, proposal, work order, report, history |
| `GET /api/fleet/evaluation?id=<number>` | A vehicle analysis exactly as it was saved |
| `GET /api/platform` | Registry, activity counts and audit state |
| `GET /api/evaluations` | Measured results of the installed models, with the check on unseen photographs |
| `GET /api/reports?id=<id>` | A saved report as JSON |

## Acceptance commands

```powershell
uv run --locked --python 3.11.9 --group dev --group plots python -B -m scripts.run_scania_public
uv run --locked --python 3.11.9 --group dev --group plots python -m scripts.run_ai4i_profiles public
uv run --locked --python 3.11.9 --group dev --group plots python -m pytest -q tests/integration tests/rag tests/prediction/test_scania_train_only_comparison.py tests/prediction/test_scania_survival.py tests/prediction/test_scania_rul_data.py
uv run --locked --python 3.11.9 python -m scripts.evaluate_scania_rag --report data/processed/rag/local-acceptance.json
uv run --locked --python 3.11.9 python -m scripts.evaluate_scania_rag --groq --report data/processed/rag/live-groq-acceptance.json
```

Run the Groq command only with a configured account and permission to send public excerpts. When one authentic image has explicit owner cloud permission, set `GROQ_ALLOW_IMAGE_UPLOADS=1` and run:

```powershell
$authorizedImage = 'C:\path\to\owner-authorized.jpg'
$authorizedSha = (Get-FileHash -Algorithm SHA256 -LiteralPath $authorizedImage).Hash.ToLowerInvariant()
uv run --locked --python 3.11.9 --group plots python -m scripts.evaluate_groq_vision --image $authorizedImage --mime image/jpeg --authorized-sha256 $authorizedSha --confirm-owner-cloud-permission --report data/processed/rag/live-vision-acceptance.json
```

The [acceptance matrix](../docs/progress/SPRINT_COMPLETION_MATRIX.md) separates software checks, actual research inference and pending provider acceptance.
