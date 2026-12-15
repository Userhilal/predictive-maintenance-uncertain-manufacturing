"""Closed technical bank. Verify both index and vectors before use."""
import io
import json
from pathlib import Path
import numpy as np
from .audit import check, write, digest
from .encoder import checked, MODEL, REV, PINS
from .fixtures import SCOPE

STATUS = "TECHNICAL_DEMO_ONLY"
VERSION = "vision-clip-reference-v0.1.0"


def dependent(a,b):
    return (a["sha256"]==b["sha256"] or
            (a["phash"]^b["phash"]).bit_count()<=6 or
            bool(a.get("group") and a["group"]==b.get("group")))


class Bank:
    def __init__(self, rows, vectors):
        check(len(rows)>0 and vectors.shape==(len(rows),512) and vectors.dtype==np.float32
              and np.isfinite(vectors).all() and
              np.allclose(np.linalg.norm(vectors,axis=1),1,atol=2e-6,rtol=0),"Bank vectors")
        for i,row in enumerate(rows):
            check(row["scope"]==SCOPE and row["qualification"]==STATUS and
                  row["origin"]=="original-render" and row["role"]=="reference"
                  and row["id"]==f"R{i:03}" and row["model"]==REV and
                  row["processor"]==PINS["preprocessor_config.json"] and
                  len(row["sha256"])==64 and 0<=row["phash"]<2**64 and
                  all(not dependent(row,r) for r in rows[:i]),"Disallowed reference")
        self.rows = rows
        self.vectors = vectors

    def save(self,folder):
        write(folder/"embedding_index.json",self.rows)
        with (folder/"embeddings.npy").open("xb") as f:
            np.save(f,self.vectors,allow_pickle=False)
        path = folder/"embedding_manifest.json"
        write(path,dict(model=MODEL,revision=REV,version=VERSION,status=STATUS,
                        hashes={n:digest((folder/n).read_bytes())
                                for n in ("embeddings.npy","embedding_index.json")}))
        return digest(path.read_bytes())

    @classmethod
    def load(cls,folder,pin):
        folder = Path(folder)
        info = json.loads(checked(folder/"embedding_manifest.json",pin))
        check((info["revision"],info["model"],info["status"],info["version"])==
              (REV,MODEL,STATUS,VERSION),"Wrong bank")
        hashes = info["hashes"]
        rows = json.loads(checked(folder/"embedding_index.json",hashes["embedding_index.json"]))
        vec = checked(folder/"embeddings.npy",hashes["embeddings.npy"])
        return cls(rows,np.load(io.BytesIO(vec),allow_pickle=False))
