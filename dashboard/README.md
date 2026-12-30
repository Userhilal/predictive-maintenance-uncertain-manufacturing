# Maintenance Lab on Windows

The application runs on this computer only, at `127.0.0.1`. Its interface is in French. The [user guide](../docs/guide_utilisateur.md) explains the pages.

## Quick start

Sur ce poste déjà installé, une commande démarre l'application avec LangGraph et MLflow, sans installation ni entraînement :

```powershell
.\agent_env\.venv\Scripts\python.exe -m scripts.start_platform
```

Elle exige les environnements existants, l'archive authentique `data/raw/industrial_fault_images.zip` et l'historique MLflow déjà importé. Les services sont accessibles sur `127.0.0.1:8765` et `127.0.0.1:5000`. `Ctrl+C` arrête uniquement les processus de ce lancement ; un port occupé provoque un refus sans arrêter le service existant. `--check` vérifie les deux services puis les arrête. Les logs et la preuve de disponibilité restent dans `data/processed/app/runtime/`, hors Git. Sans clé distante, l'agent fonctionne explicitement par règles.

You need Windows 10 or 11, [Git](https://git-scm.com/) and [uv](https://docs.astral.sh/uv/). uv installs Python 3.11.9 and the locked packages on first launch. From the repository root:

```powershell
.\scripts\start_dashboard.ps1 -VisionArchive "$HOME\Downloads\archive.zip"
```

Open [127.0.0.1:8765](http://127.0.0.1:8765/) when the terminal prints the address. Press Ctrl+C to stop. Without `-VisionArchive`, everything works except the picture catalog.

If PowerShell refuses to run the script, start the server directly:

```powershell
uv run --locked --python 3.11.9 --group plots python -m dashboard.server --vision-archive "$HOME\Downloads\archive.zip"
```

A fresh clone holds no model and no data, because they are Git-ignored. The application then starts and says which models are not installed. See [local models and accounts](#local-models-and-accounts).

| Problem | Solution |
| --- | --- |
| The port is already used | Add `-Port 8790` and open that address |
| « SHA-256 mismatch » at startup | A model file changed. Restore the original, do not edit the registry |
| « SCANIA index does not match the approved source manifest » | The index was built with other line endings. Rename `data/processed/rag/scania-v2/index-groq-v1`, then [build it again](#document-index-and-optional-assets) |
| A page says « Non installé » | That package is missing. Build it as described below |

**With Docker instead:** `docker compose up --build`. See [the Docker guide](../docs/architecture/docker.md), in French.

## Maintenance agent

### Recherche multilingue locale, option expérimentale

L'instance d'essai sur ce poste utilise `MANUFACTURING_RAG_CONFIG=configs/manufacturing_rag_multilingual_frozen.json`. Définissez cette variable avant un nouveau lancement `-Agent` (ou dans le fichier passé à `-EnvFile`). Une valeur vide préserve le moteur lexical. Le candidat utilise des encodeurs non génératifs locaux déjà installés, sans Ollama ni transfert de documents ; le dashboard indique son caractère expérimental et un éventuel retour lexical. [Résultats, coûts RAM/latence, index versionné et procédure](../docs/rag/multilingual/RESULTS.md). La bibliothèque de documents privés et la collection de flotte ne sont pas modifiées.

```powershell
.\scripts\start_dashboard.ps1 -Agent
```

L'agent ouvre **Assistant documentaire**, onglet **Agent de maintenance**. Sans fournisseur distant, les règles choisissent les outils et rédigent la réponse ; l'interface signale ce mode explicitement.

Pour cette finalisation, utiliser uniquement le connecteur Groq existant, après vérification du compte gratuit, du modèle et des quotas. Suivre [le guide de configuration sécurisée](../docs/agent/finalisation/SETUP_GROQ.md). Renseigner `GROQ_API_KEY`, `GROQ_TEXT_MODEL`, `GROQ_FREE_ACCOUNT_VERIFIED=1` et `GROQ_ALLOW_AGENT=1` dans un environnement privé, puis lancer `-Agent -EnvFile .env`. Laisser `AGENT_LLM_MODEL` vide. Aucun modèle génératif local n'est nécessaire.

Avec `GROQ_ALLOW_AGENT=1` et un compte gratuit vérifié, les questions et faits sélectionnés ne quittent cet ordinateur que si le consentement de la demande est coché. Les passages documentaires et photos ne sont pas envoyés par l'agent. Sans clé, l'application reste en mode règles ; ce fonctionnement ne valide pas la génération distante. L'API de liste des modèles ne prouve ni la gratuité du compte ni son quota restant. Vérifier ces conditions dans la console du fournisseur avant tout appel de génération. Outils, modes, limites et mesures : [documentation de l'agent](../docs/architecture/agent.md).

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

Supply the API key in the process environment or in a local, Git-ignored `.env` based on [.env.example](../.env.example). Enter credentials in your own PowerShell session or secret manager.

```powershell
$env:GROQ_API_KEY = Read-Host -MaskInput 'Groq API key'
uv run --locked --python 3.11.9 python -m src.rag.groq
```

Use the account's active identifiers and [Groq text and vision model documentation](https://console.groq.com/docs/models) to set `GROQ_TEXT_MODEL` and `GROQ_VISION_MODEL`. Model listing verifies availability; the actual model request verifies its modality and structured response. Set `GROQ_ALLOW_PUBLIC_PDF_EXCERPTS=1` to permit selected public SCANIA excerpts and `GROQ_ALLOW_IMAGE_UPLOADS=1` to enable consented uploads. Then launch the server from that process or pass `-EnvFile .env`. Provider/model status appears in `/api/health` and the workspace. Keys, provider response bodies and uploaded bytes are excluded from application logs and Git.

In **Assistant documentaire**, tab **Données de flotte**, query in English or French. The workspace shows exact linked PDF pages and verified supporting quotations for Groq claims. With cloud generation unavailable, matching passages and the two previously reviewed questions remain accessible. In **Administration**, tab **Outils de recherche**, search for `wear` to review local original previews, or upload a permitted JPEG, PNG or WebP. Cloud analysis requires an enabled model and confirmation for that specific upload. Original Kaggle image bytes remain local while individual rights are unresolved. Camera metadata is stripped from re-encoded previews and cloud requests.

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
| `index.html`, `app.css`, `logo.svg` | Structure, icons, styles and logo |
| `core.js`, `chart.js` | Requests, labels, navigation and charts |
| `app.js` | Start-up, account and overview |
| `assessment.js` | Impact, routing, comparison and proposal steps of a diagnosis |
| `simulate.js` | Exact contributions and what-if simulation |
| `planning.js`, `resources.js` | Schedule, conflicts and changes of dates; declared resources |
| `monitoring.js` | Data quality, drift and scores |
| `library.js` | Import, approval and search of documents |
| `diagnosis.js`, `fleet.js`, `decisions.js`, `costs.js`, `assistant.js`, `agent.js`, `reports.js`, `admin.js`, `research.js` | One page or tab each |
| `report.css`, `report.js` | Printable report |

A new script must be added to `SCRIPTS` in `server.py`, which lists the files the server may send. Dataset names appear only under **Administration** and in report provenance.

## Local API

| Request | Contract |
| --- | --- |
| `GET /api/health`, `GET /api/status` | Readiness, account model state and source contracts |
| `POST /api/ai4i` | JSON with `ai4i:` context and six physical fields |
| `POST /api/scania/predict` | JSON with one listed original holdout `context_id`; uncalibrated risks, model spread and hashes |
| `GET /api/vision/search?q=wear`, `GET /api/vision?image_id=<sha256>` | Retained Kaggle metadata search and exact lookup |
| `GET /api/vision/preview?image_id=<sha256>` | Sanitized local JPEG from the authenticated ZIP |
| `POST /api/vision/upload`, `POST /api/vision/analyze` | Raw still image with matching MIME type, up to 4 MiB. Cloud analysis also needs `X-Image-Cloud-Consent: yes` |
| `POST /api/rag` | JSON `question`, optional approved `document` filename and physical `page`; grounded answer or refusal and cited evidence |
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
| `POST /api/manufacturing/assessment` | JSON `diagnosis`, `values`. Impact, spread, routing and options. `values: null` removes the assessment |
| `POST /api/manufacturing/proposal` | JSON `diagnosis`, `action`, `reason`, `plan`. Needs sign-in |
| `GET /api/documents`, `GET /api/documents/page?id=<id>&page=<n>`, `GET /api/documents/file?id=<id>` | Imported documents the reader may see |
| `POST /api/documents/declare`, `POST /api/documents/upload?document=<id>`, `POST /api/documents/decide` | Declaration, file, then decision by another person. Needs sign-in |
| `POST /api/documents/search` | JSON `question`, `context`; matching passages with their page |
| `GET /api/fleet/vehicles?q=<digits>&sort=risk&offset=<n>`, `GET /api/fleet/vehicle?id=<number>&sensor=<name>` | Vehicle list and history |
| `POST /api/fleet/evaluate` | JSON `vehicle`, `step`. Repeating it returns the saved evaluation |
| `GET /api/decisions`, `POST /api/decisions/decide` | Proposals; approver decision with `proposal`, `version`, `decision`, `reason` |
| `POST /api/work-orders/advance` | JSON `work_order`, `status`. Needs sign-in |
| `POST /api/work-orders/plan` | JSON `work_order`, `version`, `plan`, optional `accept_conflicts`. Needs sign-in. Answers 409 for a conflict or a stock shortage |
| `GET /api/resources`, `POST /api/resources/save` | Declared people, tools and parts. Needs sign-in |
| `GET /api/monitoring` | Data quality, drift of the readings and score distribution, or the reason why there is none |
| `GET /api/agent/status`, `POST /api/agent/ask`, `GET /api/agent/run?id=<id>` | Agent state, a request, and a saved request. Reading one back needs sign-in |
| `GET /api/experiments` | Summary of the MLflow history |
| `POST /api/manufacturing/report`, `POST /api/fleet/report`, `GET /reports/<id>` | Create and open a report |
| `GET /api/records` | The latest 200 analyses with their newest report |
| `GET /api/platform` | Registry, activity counts and audit state |
| `GET /api/evaluations` | Measured results of the installed models |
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
