# Predictive maintenance evidence dashboard

Run from the project root with Python 3.11.9 and uv.

```powershell
uv run --locked --python 3.11.9 python -m dashboard.server
```

Open [the local dashboard](http://127.0.0.1:8765/). Change the port with `--port`. The process listens only on IPv4 loopback and keeps submitted AI4I inputs in memory for the request.

## Official SCANIA document assistant

Build the local index once. The builder fetches only two pinned public PDFs, verifies their SHA-256 fingerprints and stores the PDFs and extracted pages in ignored storage.

```powershell
uv venv --python 3.11.9 rag_env/.venv
uv pip install --python rag_env/.venv/Scripts/python.exe -r rag_env/requirements.txt
.\rag_env\.venv\Scripts\python.exe -m scripts.build_scania_rag
uv run --locked --python 3.11.9 python -m dashboard.server
```

Use **Document Assistant** to open exact physical PDF pages. The two suggested methodology questions display reviewed answers and citations. Other questions return matching passages or a refusal. With an installed loopback Ollama model, opt into cited answer generation for additional questions.

```powershell
uv run --locked --python 3.11.9 python -m dashboard.server --rag-llm-model qwen2.5:3b
```

See the [document protocol](../docs/rag/multimodal-rag-protocol.md) for attribution, local generation limitations and evaluation.

## Academic AI4I inference

Use the owner-approved H1 package and its independently supplied integrity digest. Follow the [H1 transfer and verification guide](../docs/modeling/ai4i_h1_inference.md) before starting the dashboard.

```powershell
& $verifiedH1Python -m dashboard.server `
  --ai4i-package 'C:\path\to\verified\ai4i-h1' `
  --ai4i-integrity-sha256 $trustedH1IntegritySha256
```

Set `$verifiedH1Python` to the Python executable from the exact H1 environment in the transfer guide. The verifier runs at startup. The form accepts physical fields and a local AI4I context identifier. The result shows the binary probability, decision threshold, normalized entropy, tree dispersion, package provenance and human-review reason. The five native AI4I flags are listed in the service status, with mode-level inference unavailable.

## Evidence views

| View | Available evidence |
| --- | --- |
| SCANIA | Published anonymized horizons, recorded-repair endpoint, validation gate and Official Test status |
| Vision | Search retained metadata by original folder or filename, or look up an exact `image_id` from the [published Kaggle catalog](../AI4I_Kaggle_corrected/ai4i_kaggle_canonical_photo_index.csv). Image bytes and fault diagnosis remain gated |
| RAG | Official SCANIA PDFs, page evidence, citation links, insufficient-evidence refusal and optional loopback generation |
| Decision support | Technical confirmation and human review. Impact estimation and repair/purchase await operating evidence, approved policy and costs |

## Local API

| Request | Contract |
| --- | --- |
| `GET /api/status` | Independent module states, scope and available source provenance |
| `POST /api/ai4i` | JSON with `context_id` prefixed by `ai4i:` and a `record` containing the six physical fields in the H1 inference contract |
| `GET /api/vision/search?q=wear` | Retained catalog references, capped at 20, and total match count |
| `GET /api/vision?image_id=<sha256>` | Exact catalog metadata and reuse status |
| `POST /api/rag` | JSON with one `question`, at most 600 characters. Returns `status`, `answer`, `citations`, and retrieved `evidence` |

The [readiness matrix](../docs/progress/SPRINT_COMPLETION_MATRIX.md) records the test scope and release blockers.

## Academic demonstration

1. Open **Overview** and distinguish the authenticated SCANIA training cohort, the calibration release gate and the approved PDF index.
2. Open **SCANIA Survival** and compare unknown outcomes at the four anonymized horizons. The 48-step row contains 5,007 early-censored unknowns.
3. In **Vision Workspace**, search for `wear`, select one retained reference, and review the original filename and unverified reuse rights.
4. In **Document Assistant**, choose the last-readout question, submit it, and verify the linked challenge page. Ask for the real factory replacement price to demonstrate evidence-based refusal.
5. Open **Model & Data Provenance** for PDF hashes and **Decision Support** for the available human-review states. If an authenticated H1 package is configured, enter an authorized benchmark row in **AI4I Prediction** and trace its result to **Decision Support**.

```powershell
uv run --locked --python 3.11.9 --group dev python -m pytest -q tests/integration tests/rag tests/prediction/test_scania_survival.py tests/prediction/test_scania_rul_data.py
uv run --locked --python 3.11.9 python -m scripts.evaluate_scania_rag
uv run --locked --python 3.11.9 python -m scripts.evaluate_scania_rag --model qwen2.5:3b --case 3
```
