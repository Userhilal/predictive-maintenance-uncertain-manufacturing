"""CPU technical verification with original fixtures only. Run in the Vision environment."""
import io
import json
import sys
import platform
from importlib.metadata import version
from datetime import datetime,timezone
from time import perf_counter as clock

import numpy as np
import psutil
from PIL import ImageDraw,ImageEnhance,ImageFilter
from .audit import ROOT, BLOCK, check, digest, write
from .encoder import Encoder, MODEL, REV, PINS
from .fixtures import SCOPE, render, png
from .reference_index import Bank, STATUS, dependent
from .preprocessing import describe, decode
from .inference import Predictor, occlusion


def make_group(first,n,prior,role):
    records,images = [],[]
    for seed in range(first,first+100):
        data = render(seed)
        row = dict(describe(data,decode(data)),origin="original-render",scope=SCOPE,
                   group=f"fixture-{seed}",seed=seed,role=role,qualification=STATUS,
                   id=f"{role[0].upper()}{len(records):03}",model=REV,processor=PINS["preprocessor_config.json"])
        if any(dependent(row,r) for r in prior+records):
            continue
        records.append(row)
        images.append(data)
        if len(images)==n:
            return records,images
    raise ValueError("Insufficient distinct fixtures")


def perturb(data,kind):
    image = decode(data)
    if kind=="brightness":
        image = ImageEnhance.Brightness(image).enhance(1.2)
    elif kind=="blur":
        image = image.filter(ImageFilter.GaussianBlur(2))
    elif kind=="jpeg":
        buf = io.BytesIO()
        image.save(buf,format="JPEG",quality=45)
        return buf.getvalue()
    elif kind=="occlusion":
        ImageDraw.Draw(image).rectangle((80,80,159,159),fill=(128,128,128))
    else:
        raise ValueError(kind)
    return png(image)


def run(folder):
    start = clock()
    rights = json.loads((folder/"visual_rights_registry.json").read_bytes())
    check(rights["kaggle"]==BLOCK and rights["excluded"]==234,"Scope")
    out = folder/datetime.now(timezone.utc).strftime("run_%Y%m%dT%H%M%SZ")
    out.mkdir()
    print(out,flush=True)
    rows,bank = make_group(0,12,[],"reference")
    queries,images = make_group(1000,8,rows,"query")
    write(out/"visual_reference_manifest.json",dict(references=rows,queries=queries,kaggle_used=0))
    write(out/"visual_evaluation_protocol.json",dict(
        status=STATUS,procedural="First 12 from seed 0 and 8 from 1000, pHash distance >6",
        groups="Separate render seeds, shared generator. No independent industrial validation.",
        tuning="none",threshold=None,top_k=3,score="1 - cosine of best eligible reference",
        checks="L2 tolerance 2e-6, max embedding difference 1e-5, rank and decision changes",
        sensitivity=["brightness x1.2","Gaussian sigma 2 px","JPEG quality 45","gray mask 80x80 at 80,80"],
        occlusion="First query, fixed nearest reference, 4x4 gray blocks"))
    write(out/"vision_model_selection.json",dict(selected=MODEL,reason="MIT, pinned safetensors and CPU pilot",
        alternatives=["Cached ST CLIP-ViT-B-32: no explicit conversion license",
                      "MobileCLIP: additional runtime and licensing review not needed"]))
    write(out/"vision_model_manifest.json",dict(source=MODEL,revision=REV,license="MIT",sha256=PINS))
    write(out/"vision_environment_report.json",dict(python=platform.python_version(),os=platform.platform(),
          threads=2,versions={k:version(k) for k in ("torch","transformers","safetensors","numpy","scipy","pillow")}))
    before = clock()
    encoder = Encoder(folder/"model")
    loaded = clock()
    vectors = np.vstack([encoder.encode(bank[i:i+4]) for i in range(0,len(bank),4)])
    encoded = clock()
    one = encoder.encode(bank[:1])
    single = clock()
    repeat = encoder.encode(bank[:1])
    err = float(abs(one-vectors[:1]).max())
    diff = float(abs(one-repeat).max())
    check(max(err,diff)<=1e-5,"Parity")
    pin = Bank(rows,vectors).save(out)
    obj = Predictor.__new__(Predictor)
    obj.bank,obj.scope,obj.encoder = Bank.load(out,pin),SCOPE,encoder
    perf = dict(load=loaded-before,bank_seconds=encoded-loaded,single=single-encoded,
                batch_error=err,repeat_error=diff,max_norm_error=float(abs(np.linalg.norm(vectors,axis=1)-1).max()),
                dimensions=list(vectors.shape),manifest=pin)
    write(out/"embedding_performance.json",perf)
    print(perf,flush=True)
    raw = obj.batch(images)
    write(out/"retrieval_results.json",raw)
    sample = out/"retrieval_examples"
    sample.mkdir()
    (sample/"query.png").write_bytes(images[0])
    for item in raw[0]["references"]:
        (sample/(item["id"]+".png")).write_bytes(bank[int(item["id"][1:])])
    check(all(r["decision"]=="REVIEW_REQUIRED" for r in raw),"Unexpected decision")
    write(out/"visual_metrics.json",dict(status=STATUS,n=len(raw),review_rate=1,coverage=0,
          selective_risk=None,ground_truth=None,mean_score=float(np.mean([r["score"] for r in raw])),
          mean_margin=float(np.mean([r["uncertainty"]["margin"] for r in raw]))))
    changes = {}
    def ids(r):
        return [x["id"] for x in r["references"]]
    for kind in ("brightness","blur","jpeg","occlusion"):
        altered = obj.batch([perturb(b,kind) for b in images])
        pairs = list(zip(raw,altered))
        changes[kind] = dict(
            mean_abs_cosine=float(np.mean([abs(r["score"]-s["score"]) for r,s in pairs])),
            top1_changes=sum(ids(r)[0]!=ids(s)[0] for r,s in pairs),
            top3_order_changes=sum(ids(r)!=ids(s) for r,s in pairs),
            decision_changes=sum(r["decision"]!=s["decision"] for r,s in pairs))
        write(out/(kind+".json"),altered)
    write(out/"visual_robustness.json",changes)
    region = occlusion(obj,images[0])
    write(out/"occlusion_grid.json",region)
    plot(out,changes,region,images[0])
    elapsed = clock()-start
    peak = getattr(psutil.Process().memory_info(),"peak_wset",None)
    write(out/"timing.json",dict(seconds=elapsed,peak_working_set=peak))
    print(changes,elapsed,peak,flush=True)


def plot(out,changes,region,data):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig,axes = plt.subplots(1,3,figsize=(12,4),layout="constrained")
    axes[0].imshow(decode(data))
    axes[0].set_title("Requête synthétique")
    axes[0].axis("off")
    delta = np.array(region["delta"])
    bound = abs(delta).max()
    im = axes[1].imshow(delta,cmap="RdBu_r",vmin=-bound,vmax=bound)
    axes[1].set_title("Cosinus initial − masqué")
    axes[1].set_xticks([])
    axes[1].set_yticks([])
    fig.colorbar(im,ax=axes[1],shrink=.7)
    axes[2].barh(["Lumière","Flou","JPEG","Masque"],[v["mean_abs_cosine"] for v in changes.values()],
                 color="#106b73")
    axes[2].set_title("Variation absolue moyenne\ndu meilleur cosinus, n = 8")
    fig.savefig(out/"sensitivity.png",dpi=250)
    plt.close(fig)


if __name__=="__main__":
    check(len(sys.argv)==2 and sys.argv[1].isalnum(),"Local run ID required")
    run(ROOT/"data/processed/vision"/sys.argv[1])
