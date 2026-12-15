"""Pinned OpenCLIP visual tower, offline CPU, no remote code."""
import json
import os
from pathlib import Path
import numpy as np
from .audit import digest, check
from .preprocessing import decode

MODEL = "laion/CLIP-ViT-B-32-laion2B-s34B-b79K"
REV = "1a25a446712ba5ee05982a381eed697ef9b435cf"
PINS = {
    "config.json":"1284cbff35169abb23a1c5525a8b0f543c7bd191d4b9aed63880c1571bc4191c",
    "preprocessor_config.json":"910e70b3956ac9879ebc90b22fb3bc8a75b6a0677814500101a4c072bd7857bd",
    "model.safetensors":"74813fbcdc750f235c9784c367ca1394d2a5c25eb0aac92761752ac239db7cff",
}


def checked(path, pin):
    data = Path(path).read_bytes()
    check(digest(data)==pin,"SHA mismatch "+Path(path).name)
    return data


def normalize(x):
    x = np.asarray(x,dtype=np.float32)
    check(x.ndim==2 and x.shape[1]==512 and np.isfinite(x).all(),"Invalid embeddings")
    n = np.linalg.norm(x,axis=1,keepdims=True)
    check((n>0).all() and np.isfinite(n).all(),"Invalid norms")
    return x/n


class Encoder:
    def __init__(self, folder):
        os.environ["HF_HUB_OFFLINE"] = "1"
        import torch
        from safetensors.torch import load
        from transformers import CLIPVisionConfig, CLIPVisionModelWithProjection, CLIPImageProcessor
        torch.set_num_threads(2)
        self.torch = torch
        folder = Path(folder)
        config,processor,weights = [checked(folder/f,h) for f,h in PINS.items()]
        cfg = json.loads(config)
        vision = CLIPVisionConfig(**dict(cfg["vision_config"],projection_dim=cfg["projection_dim"]))
        self.processor = CLIPImageProcessor.from_dict(json.loads(processor))
        self.model = CLIPVisionModelWithProjection(vision)
        state = {k:v for k,v in load(weights).items()
                 if k.startswith(("vision_model.","visual_projection.")) and not k.endswith(".position_ids")}
        self.model.load_state_dict(state,strict=True)
        self.model.eval()

    def images(self, images):
        check(0<len(images)<=8,"Batch limit")
        with self.torch.inference_mode():
            inputs = self.processor(images=images,return_tensors="pt")
            check(tuple(inputs.pixel_values.shape)==(len(images),3,224,224),"Processor")
            return normalize(self.model(**inputs).image_embeds.numpy())

    def encode(self, batch):
        check(isinstance(batch,list) and 0<len(batch)<=8,"Batch limit")
        return self.images([decode(b) for b in batch])
