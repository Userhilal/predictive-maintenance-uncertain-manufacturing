# Maintenance Lab

The academic dashboard listens on IPv4 loopback. The three source contexts remain independent and operational action requires separate approval.

## Windows setup

Build the approved SCANIA PDF index once from the repository root.

```powershell
uv venv --python 3.11.9 rag_env/.venv
uv pip install --python rag_env/.venv/Scripts/python.exe -r rag_env/requirements.txt
.\rag_env\.venv\Scripts\python.exe -m scripts.build_scania_rag
```

Launch the dashboard on [127.0.0.1:8765](http://127.0.0.1:8765/). The optional asset arguments enable the authenticated original Kaggle previews and SCANIA research cases. The SCANIA source verification can take a few minutes on first startup.

```powershell
.\scripts\start_dashboard.ps1 -VisionArchive "$HOME\Downloads\archive.zip" `
  -ScaniaTrainDir "$HOME\Documents\2024-34-2\data"
```

Run `.\scripts\start_dashboard.ps1` by itself for the local PDF and upload-preview workflows without those assets.

## Groq Cloud

Supply the API key in the process environment or in a local, Git-ignored `.env` based on [.env.example](../.env.example). Enter credentials in your own PowerShell session or secret manager.

```powershell
$env:GROQ_API_KEY = Read-Host -MaskInput 'Groq API key'
uv run --locked --python 3.11.9 python -m src.rag.groq
```

Use the account's active identifiers and [Groq text and vision model documentation](https://console.groq.com/docs/models) to set `GROQ_TEXT_MODEL` and `GROQ_VISION_MODEL`. Model listing verifies availability; the actual model request verifies its modality and structured response. Set `GROQ_ALLOW_PUBLIC_PDF_EXCERPTS=1` to permit selected public SCANIA excerpts and `GROQ_ALLOW_IMAGE_UPLOADS=1` to enable consented uploads. Then launch the server from that process or pass `-EnvFile .env`. Provider/model status appears in `/api/health` and the workspace. Keys, provider response bodies and uploaded bytes are excluded from application logs and Git.

In **Document Assistant**, query in English or French. The workspace shows exact linked PDF pages and verified supporting quotations for Groq claims. With cloud generation unavailable, matching passages and the two previously reviewed questions remain accessible. In **Vision Workspace**, search for `wear` to review local original previews, or upload a permitted JPEG, PNG or WebP. Cloud analysis requires an enabled model and confirmation for that specific upload. Original Kaggle image bytes remain local while individual rights are unresolved. Camera metadata is stripped from re-encoded previews and cloud requests.

## Academic AI4I

The binary package is the pinned H1 release, distinct from mode-level inference. Provide the original verified H1 directory and independent trusted integrity digest per the [transfer guide](../docs/modeling/ai4i_h1_inference.md). Set `$verifiedH1Python` to that guide's verified interpreter. Enable `-Ai4iExplain` only with its pinned explanation dependencies. The full vision path also needs the pinned Pillow dependency from the project's plots group in that environment.

```powershell
.\scripts\start_dashboard.ps1 -VerifiedPython $verifiedH1Python `
  -Ai4iPackage 'C:\path\to\verified\ai4i-h1' -Ai4iIntegritySha256 $trustedH1IntegritySha256
```

## Local API

| Request | Contract |
| --- | --- |
| `GET /api/health`, `GET /api/status` | Readiness, account model state and source contracts |
| `POST /api/ai4i` | JSON with `ai4i:` context and six physical fields |
| `POST /api/scania/predict` | JSON with one listed original holdout `context_id`; uncalibrated risks, model spread and hashes |
| `GET /api/vision/search?q=wear`, `GET /api/vision?image_id=<sha256>` | Retained Kaggle metadata search and exact lookup |
| `GET /api/vision/preview?image_id=<sha256>` | Sanitized local JPEG from the authenticated ZIP |
| `POST /api/vision/upload`, `POST /api/vision/analyze` | Raw still image with matching MIME type, up to 4 MiB. Cloud analysis also needs `X-Image-Cloud-Consent: yes` |
| `POST /api/rag` | JSON with one `question`; grounded answer or refusal, citations and retrieved evidence |

## Acceptance commands

```powershell
uv run --locked --python 3.11.9 --group dev --group plots python -m pytest -q tests/integration tests/rag tests/prediction/test_scania_survival.py tests/prediction/test_scania_rul_data.py
uv run --locked --python 3.11.9 python -m scripts.evaluate_scania_rag
uv run --locked --python 3.11.9 python -m scripts.evaluate_scania_rag --groq --case 8
```

Run the last command only with a configured account and permission to send public excerpts. The [acceptance matrix](../docs/progress/SPRINT_COMPLETION_MATRIX.md) separates software tests, actual research inference and pending live provider acceptance.
