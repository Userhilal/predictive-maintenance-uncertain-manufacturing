"""Pinned, non-generative cross-encoder for the local manufacturing experiment."""

import os
from pathlib import Path

from .ingest import sha256_file

MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
REVISION = "1427fd652930e4ba29e8149678df786c240d8825"
FILES = {
    "model.safetensors": "5daeca2481a76b5976a2bdc32f0a78532b6716da4f8cd3ff59460ef8d2f359b4",
    "config.json": "cc2cfe51aa3fd759d21d21acf5dfd6994aa67a3c9210636d22e143699d336c77",
    "tokenizer.json": "62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626",
    "tokenizer_config.json": "e7fbfbfa6347b4e414c1cee50d142e2c2f9a895dad68b068ae83a8b564c3837e",
    "special_tokens_map.json": "378eb3bf733eb16e65792d7e3fda5b8a4631387ca04d2015199c4d4f22ae554d",
    "sentencepiece.bpe.model": "cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865",
}


def model_path():
    configured = os.environ.get("RAG_RERANKER_MODEL_DIR")
    if configured:
        return Path(configured)
    home = Path(os.environ.get("HF_HOME") or Path.home() / ".cache/huggingface")
    cache = Path(os.environ.get("HF_HUB_CACHE") or home / "hub")
    return cache / "models--cross-encoder--mmarco-mMiniLMv2-L12-H384-v1" / "snapshots" / REVISION


class CrossEncoder:
    def __init__(self, path=None):
        path = model_path() if path is None else Path(path)
        for name, digest in FILES.items():
            file = path / name
            if not file.is_file() or sha256_file(file) != digest:
                raise ValueError(f"Le fichier {name} diffère du modèle de classement attendu.")
        if (path / "adapter_config.json").exists():
            raise ValueError("Un adaptateur modifierait le modèle de classement attendu.")

        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        torch.set_num_threads(2)
        self.torch = torch
        self.model = AutoModelForSequenceClassification.from_pretrained(
            path, local_files_only=True, use_safetensors=True, dtype=torch.float32).eval()
        self.tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)

    def score(self, question, passages):
        scores = []
        with self.torch.inference_mode():
            for start in range(0, len(passages), 4):
                batch = passages[start:start + 4]
                inputs = self.tokenizer([question] * len(batch), batch, padding=True, truncation="only_second",
                                        max_length=512, return_tensors="pt")
                scores.extend(self.model(**inputs).logits[:, 0].tolist())
        return scores
