"""No project images, weights or owner artifacts. Feature vectors here are fixtures."""
import hashlib
import json
import zipfile
import numpy as np
import pytest
from PIL import Image

from src.prediction.vision.encoder import normalize, checked, REV, PINS
from src.prediction.vision.fixtures import render, png, SCOPE
from src.prediction.vision.preprocessing import decode, describe
from src.prediction.vision.inference import Predictor
from src.prediction.vision.reference_index import Bank, STATUS, dependent
from src.prediction.vision.retrieval import retrieve
from src.prediction.vision.packaging import extract


def fixture_bank():
    data = [render(i) for i in range(3)]
    rows = [dict(describe(b,decode(b)),origin="original-render",qualification=STATUS,
                 scope=SCOPE,role="reference",group=str(i),model=REV,
                 processor=PINS["preprocessor_config.json"],id=f"R{i:03}") for i,b in enumerate(data)]
    return Bank(rows,np.eye(3,512,dtype="float32"))


@pytest.mark.parametrize("bad",[None,"../test.csv","data/raw/scania/test_labels.csv",
    "data/raw/ai4i2020.csv",b"",b"PK\x03\x04",b"z"*12_000_001,
    png(Image.new("RGB",(6001,40))),png(Image.new("L",(31,32)))],ids=[f"case-{i}" for i in range(9)])
def test_invalid(bad):
    with pytest.raises(ValueError):
        decode(bad)


def test_gray_and_repeat():
    assert decode(png(Image.new("L",(40,40)))).mode=="RGB"
    assert render(4)==render(4)


def test_norm():
    x = normalize(np.ones((2,512)))
    assert np.allclose(np.linalg.norm(x,axis=1),1)
    for invalid in [np.zeros((1,512)),np.ones((1,1)),np.full((1,512),np.inf)]:
        with pytest.raises(ValueError):
            normalize(invalid)


def test_bank_rejects_blocked():
    bank = fixture_bank()
    for key,value in [("qualification","BLOCKED_LABEL_TRUTH_AND_REUSE_RIGHTS"),
                      ("origin","kaggle"),("role","query"),("model","foreign")]:
        rows = [dict(r) for r in bank.rows]
        rows[0][key] = value
        with pytest.raises(ValueError):
            Bank(rows,bank.vectors)


def test_rank_exclusion():
    bank = fixture_bank()
    row = bank.rows[0]
    assert dependent(row,dict(row,sha256="other",group="new",phash=row["phash"]^3))
    result = retrieve(bank,bank.vectors[0],row,3)
    assert [m["id"] for m in result]==["R001","R002"]
    assert result[0]["cosine"]==0
    assert retrieve(bank,bank.vectors[2],row,1)[0]["cosine"]==1
    with pytest.raises(ValueError):
        retrieve(bank,bank.vectors[0],row,True)


def test_integrity(tmp_path):
    bank = fixture_bank()
    pin = bank.save(tmp_path)
    assert Bank.load(tmp_path,pin).rows==bank.rows
    path = tmp_path/"embeddings.npy"
    path.write_bytes(b"invalid")
    with pytest.raises(ValueError):
        Bank.load(tmp_path,pin)
    with pytest.raises(ValueError):
        checked(path,PINS["model.safetensors"])


def test_mock_review():
    class Stub:
        def images(self,images):
            return np.eye(len(images),512,dtype="float32")
    p = Predictor.__new__(Predictor)
    p.encoder,p.bank,p.scope = Stub(),fixture_bank(),None
    response = p.predict(render(1000))
    assert response["decision"]=="OUT_OF_REFERENCE_SCOPE" and response["score"] is None
    p.scope = SCOPE
    result = p.predict(render(1000),1)
    json.dumps(result,allow_nan=False)
    assert result["decision"]=="REVIEW_REQUIRED" and result["human_review"]
    assert result["uncertainty"]["margin"]==1.0 and result["score"]==0
    assert not result["evidence"]["rag_index_allowed"] and result["evidence"]["ocr"]["text"] is None
    with pytest.raises(ValueError):
        p.batch([render(0)]*9)


def test_archive(tmp_path):
    path = tmp_path/"bad.zip"
    with zipfile.ZipFile(path,"x") as z:
        z.writestr("../escape",b"fixture")
    for pin in ["0"*64,hashlib.sha256(path.read_bytes()).hexdigest()]:
        with pytest.raises(ValueError):
            extract(path,tmp_path/"result",pin)
    assert not (tmp_path/"escape").exists()
