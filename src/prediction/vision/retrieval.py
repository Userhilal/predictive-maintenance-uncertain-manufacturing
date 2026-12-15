"""Cosine retrieval, ties broken by index order."""
import numpy as np
from .audit import check
from .reference_index import dependent


def retrieve(bank,q,meta,k):
    check(type(k) is int and 1<=k<=50,"Invalid top_k")
    check(q.shape==(512,) and np.isfinite(q).all() and abs(np.linalg.norm(q)-1)<=2e-6,"Vector")
    sim = np.clip(bank.vectors@q,-1,1)
    keep = [i for i in np.argsort(-sim,kind="stable")
            if not dependent(meta,bank.rows[i])]
    return [dict(id=bank.rows[i]["id"],cosine=float(sim[i]),
                 brightness_delta=meta["brightness"]-bank.rows[i]["brightness"],
                 contrast_delta=meta["contrast"]-bank.rows[i]["contrast"]) for i in keep[:k]]
