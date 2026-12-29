"""Offline encoder for the approved industrial manuals, with a pinned snapshot."""

import os
from pathlib import Path

from .ingest import sha256_file

MODEL = "ibm-granite/granite-embedding-107m-multilingual"
REVISION = "d6cffd338414d6a1c1f5decfad5fec62eebc90d5"
DIMENSIONS = 384
FILES = {
    "model.safetensors": "ae6f20cc5dc433041118c900b652d87532e1335dade78c37765f0b94d1161283",
    "config.json": "aa3b6a5d1d6efeacdb844fb8ba773556463af2195003ad5e70a6f014d11be9cf",
    "tokenizer_config.json": "740c9d63e16f34a7915b4c2be299db105d1fd2e6753f2a981769a353f8902280",
    "tokenizer.json": "7fc9e475f2ac473f070052d92b0c46ec2b91d9cd672935feb6fd837a65d33f78",
    "special_tokens_map.json": "58dc0a3d15e3bad4861bcf2dee770ea327344d185182d4c5d2bf253285e53a83",
    "sentencepiece.bpe.model": "cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865",
}


def model_path():
    configured = os.environ.get("RAG_MULTILINGUAL_MODEL_DIR")
    if configured:
        return Path(configured)
    home = Path(os.environ.get("HF_HOME") or Path.home() / ".cache/huggingface")
    cache = Path(os.environ.get("HF_HUB_CACHE") or home / "hub")
    return cache / "models--ibm-granite--granite-embedding-107m-multilingual" / "snapshots" / REVISION


class GraniteEncoder:
    def __init__(self, path=None):
        path = model_path() if path is None else Path(path)
        for name, digest in FILES.items():
            file = path / name
            if not file.is_file() or sha256_file(file) != digest:
                raise ValueError(f"Le fichier {name} de l’encodeur ne correspond pas à la révision validée.")
        # An adapter could silently change the evaluated model's weights.
        if (path / "adapter_config.json").exists():
            raise ValueError("La révision validée de l’encodeur ne contient pas d’adaptateur.")
        import torch
        from transformers import AutoModel, AutoTokenizer

        torch.set_num_threads(2)
        self.torch = torch
        # The saved BF16 weights are expanded to FP32 for CPUs without native BF16.
        self.model = AutoModel.from_pretrained(path, local_files_only=True, use_safetensors=True,
                                               dtype=torch.float32).eval()
        self.tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)

    def encode(self, texts):
        import numpy as np

        vectors = []
        with self.torch.inference_mode():
            for start in range(0, len(texts), 8):
                batch = self.tokenizer(texts[start:start + 8], padding=True, truncation=True, max_length=512,
                                       return_tensors="pt")
                pooled = self.model(**batch).last_hidden_state[:, 0].float()
                vectors.append(self.torch.nn.functional.normalize(pooled, dim=1).cpu().numpy())
        return np.concatenate(vectors)
