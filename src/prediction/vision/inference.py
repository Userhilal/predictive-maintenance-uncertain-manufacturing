"""No default claim of equipment compatibility. Only fixture scope is enabled."""
import time
import numpy as np
from .audit import check
from .reference_index import Bank, VERSION, STATUS
from .encoder import Encoder, MODEL, REV
from .fixtures import SCOPE
from .preprocessing import decode,describe
from .retrieval import retrieve


def decision(matches,meta):
    s = [v["cosine"] for v in matches]
    reasons = ["NO_VALIDATED_THRESHOLD","SYNTHETIC_BANK_ONLY"]
    if not s:
        reasons.append("NO_COMPATIBLE_INDEPENDENT_REFERENCE")
    if meta["contrast"]<10 or min(meta["size"])<96 or not 20<=meta["brightness"]<=235:
        reasons.append("QUALITY_WARNING")
    return dict(source="VISION",model_version=VERSION,encoder=MODEL,revision=REV,
                contract="vision-image-v1",status=STATUS,
                decision="REVIEW_REQUIRED" if s else "OUT_OF_REFERENCE_SCOPE",
                score=1-s[0] if s else None,references=matches,
                uncertainty=dict(max_cosine=s[0] if s else None,
                                 margin=s[0]-s[1] if len(s)>1 else None,
                                 top3_spread=float(np.std(s[:3])) if len(s)>1 else None),
                quality={k:meta[k] for k in ("size","contrast","brightness","mean_edge")},
                review_reasons=reasons,human_review=True,
                limitations=["Not a failure probability","No validated defect labels",
                             "View, scale, background and illumination can change rankings"])


class Predictor:
    def __init__(self,model_folder,bank_folder,bank_sha256,*,scope=None):
        self.bank = Bank.load(bank_folder,bank_sha256)
        self.encoder = Encoder(model_folder)
        self.scope = scope

    def predict(self,image,top_k=3,explain=True):
        return self.batch([image],top_k,explain)[0]

    def batch(self,images,top_k=3,explain=True):
        start = time.perf_counter()
        check(type(top_k) is int and 1<=top_k<=50 and type(explain) is bool,"Options")
        check(isinstance(images,list) and 1<=len(images)<=8,"Batch")
        inputs = [decode(b) for b in images]
        meta = [describe(b,im) for b,im in zip(images,inputs)]
        results = []
        vectors = self.encoder.images(inputs) if self.scope==SCOPE else [None]*len(meta)
        for q,row in zip(vectors,meta):
            matches = retrieve(self.bank,q,row,max(3,top_k)) if q is not None else []
            result = decision(matches,row)
            result["references"] = matches[:top_k]
            result["evidence"] = dict(
                schema="visual-evidence-v1", content_sha256=row["sha256"],
                modality="image", equipment_binding=None, page=None, region=None,
                provenance="caller supplied, unverified", rights="UNVERIFIED",
                ocr={"status":"NOT_RUN","text":None,"confidence":None},
                retrieval_ids=[r["id"] for r in matches[:top_k]],
                rag_index_allowed=False, transmission_allowed=False)
            if explain:
                result["explanation"] = ("Nearest independent synthetic reference; signed brightness "
                    "and contrast differences are query minus reference. No causal interpretation."
                    if matches else "Scope not declared or no eligible match")
            results.append(result)
        seconds = time.perf_counter()-start
        for result in results:
            result["batch_seconds"] = seconds
        return results


def occlusion(predictor, data):
    """Fixed closest reference. Positive delta means similarity fell after masking."""
    from PIL import ImageDraw
    original = predictor.predict(data)
    check(original["references"],"Out of scope")
    best = original["references"][0]
    ref = predictor.bank.vectors[int(best["id"][1:])]
    im = decode(data)
    masks = []
    for y in range(4):
        for x in range(4):
            masked = im.copy()
            ImageDraw.Draw(masked).rectangle((x*im.width//4,y*im.height//4,
                (x+1)*im.width//4-1,(y+1)*im.height//4-1),fill=(128,128,128))
            masks.append(masked)
    vec = np.vstack([predictor.encoder.images(masks[i:i+4]) for i in range(0,16,4)])
    return dict(reference=best["id"],delta=(best["cosine"]-vec@ref).reshape(4,4).tolist())
