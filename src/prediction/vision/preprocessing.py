"""Byte-only boundary for untrusted image inputs."""
import io
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from .audit import phash, digest


def decode(data):
    if type(data) is not bytes or not 0 < len(data) <= 12_000_000:
        raise ValueError("Expected a bounded PNG or JPEG byte string")
    try:
        with Image.open(io.BytesIO(data), formats=["PNG","JPEG"]) as im:
            if (im.width*im.height > 12_000_000 or max(im.size)>6000 or min(im.size)<32
                    or getattr(im,"n_frames",1)!=1 or im.mode not in ("RGB","L")):
                raise ValueError("Invalid dimensions, animation or unsupported color mode")
            im.load()
            return ImageOps.exif_transpose(im).convert("RGB")
    except (UnidentifiedImageError,Image.DecompressionBombError,OSError,SyntaxError) as exc:
        raise ValueError("Invalid image") from exc


def describe(data, im):
    gray = np.asarray(im.convert("L"),float)
    return dict(sha256=digest(data),phash=phash(im),size=list(im.size),
                brightness=float(gray.mean()),contrast=float(gray.std()),
                mean_edge=float(np.abs(np.diff(gray,axis=0)).mean()))
