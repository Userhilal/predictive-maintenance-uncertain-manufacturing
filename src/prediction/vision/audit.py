"""Read-only checks of the pinned S1.2 photo inventory. No training or pairing."""
import csv
import hashlib
import json
import io
import itertools
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter

import numpy as np
from PIL import Image
from scipy.fft import dctn

ROOT = Path(__file__).resolve().parent.parent.parent.parent
ARCHIVE = ROOT / "data/raw/industrial_fault_images.zip"
INV = ROOT / "data/external/S1_2_20261215T134330439041Z/inventory.json"
BLOCK = "BLOCKED_LABEL_TRUTH_AND_REUSE_RIGHTS"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def write(path, data):
    with path.open("x", encoding="utf8") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def phash(image):
    pixels = np.asarray(image.convert("L").resize((32,32), Image.Resampling.LANCZOS), float)
    low = dctn(pixels, norm="ortho")[:8,:8]
    return int.from_bytes(np.packbits(low > np.median(low)).tobytes(), "big")


def audit(out):
    start = perf_counter()
    raw = INV.read_bytes()
    archive = ARCHIVE.read_bytes()
    check(digest(raw)=="9bb0d028888b9f0426350bc72824d1c9937792c7dc2d2c158dd7614fbb9c200f","inventory")
    check(digest(archive)=="d30ffdcdcda1258ac95d89dd90539fe7ffd7b398e693ada652b4f63c073c9b28","zip")
    src = json.loads(raw.decode("utf-8-sig"))["kaggle"]
    tables = {}
    hashes = {}
    for entry in src["index_verifications"]:
        path = Path(entry["path"])
        rel = path.relative_to(ROOT)
        check(path.resolve()==path and ".." not in rel.parts and path.suffix==".csv" and
              "test" not in rel.as_posix().lower() and entry["matched"], "scope")
        data = path.read_bytes()
        records = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
        check(digest(data)==entry["sha256"] and len(records)==entry["rows"], str(rel))
        hashes[rel.as_posix()] = digest(data)
        tables[rel.as_posix()] = records
    check(len(hashes)==20,"indices")
    mapping,media,decisions = [tables["AI4I_Kaggle_corrected/"+s+".csv"] for s in
        ("image_mapping_234","media_review_225","AI4I_Kaggle_decisions_semantiques_55")]
    by_hash = defaultdict(list)
    categories = Counter()
    dct = {}
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        check(z.testzip() is None and len([i for i in z.infolist() if not i.is_dir()])==234,"CRC")
        for member in src["members"]:
            name = member["member"]
            data = z.read(name)
            sha = digest(data)
            check(len(data)==member["size"] and sha==member["sha256"],"member")
            with Image.open(io.BytesIO(data)) as image:
                image.load()
                dct[sha] = phash(image)
            cat = name.split("/")[1]
            by_hash[sha].append(cat)
            categories[cat] += 1
    check(categories==src["categories"] and len(dct)==225 and
          Counter(i["image_sha256"] for i in mapping)==Counter({k:len(v) for k,v in by_hash.items()}),
          "mapping")
    check(len(media)==225 and len(decisions)==55 and
          all(i["image_sha256"] in dct for i in decisions),"review")
    near = [[a,b,(dct[a]^dct[b]).bit_count()] for a,b in itertools.combinations(dct,2)
            if (dct[a]^dct[b]).bit_count()<=6]
    result = dict(categories=categories,decoded=len(mapping),corrupt=0,unique=len(dct),
        extra_copies=len(mapping)-len(dct),duplicate_groups=sum(len(v)>1 for v in by_hash.values()),
        cross_folder_conflicts=sum(len(set(v))>1 for v in by_hash.values()),
        media_review=Counter(i["media_review"] for i in media),
        quality_flags=Counter(i["quality_flags"] for i in mapping),
        provenance=Counter(i["source_match_status"] for i in mapping),
        semantic_decisions=Counter(i["final_semantic_disposition"] for i in decisions),
        near_candidates=len(near),seconds=perf_counter()-start)
    print(result)
    write(out/"visual_source_audit.json",dict(archive=digest(archive),inventory=digest(raw),
          indices=hashes,source=src["source"],version=src["version_reported"]))
    write(out/"visual_rights_registry.json",dict(kaggle=BLOCK,excluded=234,
          declared="CC0 reported; individual chain of title unresolved",
          mvtec="CC BY-NC-SA 4.0, form, not acquired",fixtures="original renders, technical checks only"))
    write(out/"visual_quality_report.json",dict(result,phash64_hamming_le_6=near))


if __name__ == "__main__":
    import sys
    output = ROOT / "data/processed/vision" / sys.argv[1]
    check(output.parent==ROOT/"data/processed/vision" and output.name.isalnum(),"destination")
    audit(output)
