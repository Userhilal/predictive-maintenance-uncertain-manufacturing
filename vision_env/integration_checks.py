"""Local-only integration. Requires the genuine weights and authenticated demo bank."""
import json
import os
from pathlib import Path
import numpy as np
from src.prediction.vision.fixtures import render, SCOPE
from src.prediction.vision.inference import Predictor
from src.prediction.vision.preprocessing import decode


def test_real_clip():
    folder = Path(os.environ["VISION_RUN"])
    model = Predictor(folder.parent/"model",folder,os.environ["VISION_PIN"],scope=SCOPE)
    images = [render(1000),render(1001)]
    pixels = model.encoder.processor(images=[decode(images[0])],return_tensors="pt").pixel_values
    assert tuple(pixels.shape)==(1,3,224,224) and pixels.isfinite().all()
    individual = model.encoder.encode(images[:1])
    assert individual.shape==(1,512) and abs(np.linalg.norm(individual)-1)<2e-6
    np.testing.assert_allclose(individual[0],model.encoder.encode(images)[0],atol=1e-5,rtol=0)
    query = model.predict(images[0])
    assert query["decision"]=="REVIEW_REQUIRED"
    expected = json.loads((folder/"retrieval_results.json").read_bytes())[0]
    assert query["evidence"]==expected["evidence"] and abs(query["score"]-expected["score"])<1e-5
    assert "R000" not in [x["id"] for x in model.predict(render(0),12)["references"]]
