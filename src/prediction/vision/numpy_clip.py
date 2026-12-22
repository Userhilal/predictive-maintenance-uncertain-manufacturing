"""CLIP ViT-B/32 image tower in NumPy, so inference needs no deep-learning runtime.

Reads only the vision tensors from an authenticated safetensors file. Output parity
with the reference PyTorch implementation is recorded in docs/modeling/vision_defects.md.
"""
import json
import math
from pathlib import Path

import numpy as np

from src.rag.ingest import sha256_file

REPOSITORY = "sentence-transformers/clip-ViT-B-32"
REVISION = "327ab6726d33c0e22f920c83f2ff9e4bd38ca37f"
WEIGHTS_SHA256 = "99d28a652e6ec46629ab7047a0ac82c69b1fe11e0ce672c43af65d3a9a3fc05d"
DEFAULT_WEIGHTS = (Path.home() / ".cache/huggingface/hub/models--sentence-transformers--clip-ViT-B-32"
                   / "snapshots" / REVISION / "0_CLIPModel/model.safetensors")
SIZE, PATCH, WIDTH, HEADS, LAYERS = 224, 32, 768, 12, 12
MEAN = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
STD = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)
EPS = 1e-5


def pixels(image):
    """Resize the short side to 224 (bicubic), centre-crop and normalize an RGB PIL image."""
    from PIL import Image

    width, height = image.size
    scale = SIZE / min(width, height)
    size = (SIZE, int(height * scale)) if width <= height else (int(width * scale), SIZE)
    image = image.convert("RGB").resize(size, Image.Resampling.BICUBIC)
    left, top = (size[0] - SIZE) // 2, (size[1] - SIZE) // 2
    array = np.asarray(image.crop((left, top, left + SIZE, top + SIZE)), dtype=np.float32) / 255
    return (array - MEAN) / STD


def _softmax(x):
    x = np.exp(x - x.max(axis=-1, keepdims=True))
    return x / x.sum(axis=-1, keepdims=True)


def _norm(x, weight, bias):
    x = x - x.mean(axis=-1, keepdims=True)
    return x / np.sqrt((x * x).mean(axis=-1, keepdims=True) + EPS) * weight + bias


class ImageEncoder:
    def __init__(self, weights=DEFAULT_WEIGHTS):
        weights = Path(weights)
        if sha256_file(weights) != WEIGHTS_SHA256:
            raise ValueError("The CLIP weights differ from the pinned revision.")
        self.w = {}
        with weights.open("rb") as stream:
            length = int.from_bytes(stream.read(8), "little")
            header = json.loads(stream.read(length))
            for name, entry in header.items():
                if not name.startswith(("vision_model.", "visual_projection")) or name.endswith("position_ids"):
                    continue
                if entry["dtype"] != "F32":
                    raise ValueError("Expected single-precision CLIP weights.")
                start, stop = entry["data_offsets"]
                stream.seek(8 + length + start)
                self.w[name.removeprefix("vision_model.")] = np.frombuffer(
                    stream.read(stop - start), dtype="<f4").reshape(entry["shape"])

    def _dense(self, x, name):
        # One matrix product for the whole batch is about twice as fast as one per image.
        weight = self.w[name + ".weight"]
        return (x.reshape(-1, weight.shape[1]) @ weight.T).reshape(*x.shape[:-1], -1) + self.w[name + ".bias"]

    def _layer_norm(self, x, name):
        return _norm(x, self.w[name + ".weight"], self.w[name + ".bias"])

    def __call__(self, batch):
        """Return L2-normalized embeddings for an (n, 224, 224, 3) normalized pixel batch."""
        batch = np.asarray(batch, dtype=np.float32)
        n, grid = len(batch), SIZE // PATCH
        patches = batch.reshape(n, grid, PATCH, grid, PATCH, 3).transpose(0, 1, 3, 5, 2, 4)
        kernel = self.w["embeddings.patch_embedding.weight"].reshape(WIDTH, -1)
        x = patches.reshape(n, grid * grid, -1) @ kernel.T
        token = np.broadcast_to(self.w["embeddings.class_embedding"], (n, 1, WIDTH))
        x = np.concatenate([token, x], axis=1) + self.w["embeddings.position_embedding.weight"]
        x = self._layer_norm(x, "pre_layrnorm")
        for i in range(LAYERS):
            prefix = f"encoder.layers.{i}."
            h = self._layer_norm(x, prefix + "layer_norm1")
            q, k, v = (self._dense(h, f"{prefix}self_attn.{part}_proj")
                       .reshape(n, -1, HEADS, WIDTH // HEADS).transpose(0, 2, 1, 3) for part in "qkv")
            mixed = _softmax(q @ k.transpose(0, 1, 3, 2) / math.sqrt(WIDTH // HEADS)) @ v
            x = x + self._dense(mixed.transpose(0, 2, 1, 3).reshape(n, -1, WIDTH), prefix + "self_attn.out_proj")
            h = self._dense(self._layer_norm(x, prefix + "layer_norm2"), prefix + "mlp.fc1")
            x = x + self._dense(h / (1 + np.exp(-1.702 * h)), prefix + "mlp.fc2")
        x = self._layer_norm(x[:, 0], "post_layernorm") @ self.w["visual_projection.weight"].T
        return x / np.linalg.norm(x, axis=1, keepdims=True)
