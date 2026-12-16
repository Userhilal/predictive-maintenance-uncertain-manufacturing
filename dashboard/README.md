# Predictive maintenance evidence dashboard

Run from the project root with Python 3.11.9 and uv.

```powershell
uv run --locked --python 3.11.9 python -m dashboard.server
```

Open [the local dashboard](http://127.0.0.1:8765/). Change the port with `--port`. The process listens only on IPv4 loopback and keeps submitted AI4I inputs in memory for the request.

## Academic AI4I inference

Use the owner-approved H1 package and its independently supplied integrity digest. Follow the [H1 transfer and verification guide](../docs/modeling/ai4i_h1_inference.md) before starting the dashboard.

```powershell
uv run --locked --python 3.11.9 python -m dashboard.server `
  --ai4i-package 'C:\path\to\verified\ai4i-h1' `
  --ai4i-integrity-sha256 $trustedH1IntegritySha256
```

The package verifier runs at startup. The form accepts physical fields and a local AI4I context identifier. The result shows the binary model's probability, normalized entropy, tree dispersion, package provenance and human-review reason. The five native AI4I flags are listed in the service status, with mode-level inference unavailable.

## Evidence views

| View | Available evidence |
| --- | --- |
| SCANIA | Published anonymized horizons, recorded-repair endpoint, validation gate and Official Test status |
| Vision | Metadata lookup by the `image_id` from the [published Kaggle catalog](../AI4I_Kaggle_corrected/ai4i_kaggle_canonical_photo_index.csv). Raw images and fault diagnosis are rights- and evidence-gated |
| RAG | Corpus availability. The [standalone rights-gated OCR and local retrieval pipeline](../docs/rag/README.md) requires authentic approved documents |
| Decision support | Technical confirmation and human review. Impact estimation and repair/purchase await operating evidence, approved policy and costs |

The [readiness matrix](../docs/progress/SPRINT_COMPLETION_MATRIX.md) records the test scope and release blockers.
