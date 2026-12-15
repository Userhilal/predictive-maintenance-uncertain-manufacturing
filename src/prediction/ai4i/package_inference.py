"""Build a deterministic H1 transfer archive. Full provenance stays at the source."""
from hashlib import sha256
from inspect import getsource
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from . import academic_freeze as f, evaluate_frozen_model as g, inference as h

GUIDE = f.ROOT/"docs/modeling/ai4i_h1_inference.md"


def kernels():
    # Copy the audited numerical functions verbatim, without experiment I/O.
    header = f"""from types import SimpleNamespace
import numpy as np
from scipy.special import xlogy
THRESHOLD = {f.u.THRESHOLD!r}
TOL = {f.x.TOL!r}
r = SimpleNamespace(BOUNDARY={f.r.BOUNDARY!r})

"""
    return (header + getsource(f.u.probability) +
            "\nu = cm = SimpleNamespace(probability=probability, THRESHOLD=THRESHOLD)\n\n" +
            "\n\n".join(map(getsource, (f.u.diagnostics, f.decisions, f.x.positive_shap)))).encode()


def assemble():
    info = g.preflight()
    versions = info["versions"]["installed"]

    def requirements(names):
        return "".join(f"{name}=={versions[name]}\n" for name in names).encode()

    files = {
        "candidate.joblib": h.checked(f.x.B/"candidate.joblib", h.MODEL),
        h.VERSION+".json": h.checked(f.OFFICIAL, h.FREEZE),
        "ai4i_inference/__init__.py": b"from .inference import Predictor, STATUS, VERSION\n",
        "ai4i_inference/__main__.py": b"from .inference import main\nmain()\n",
        "ai4i_inference/inference.py": Path(h.__file__).read_bytes().replace(b"\r\n", b"\n"),
        "ai4i_inference/inference_kernels.py": kernels(),
        "requirements.txt": requirements(h.CORE),
        "requirements-explain.txt": b"-r requirements.txt\n"+requirements(h.EXTRA),
        "README.md": GUIDE.read_bytes().replace(b"\r\n", b"\n"),
    }
    manifest = dict(candidate=h.VERSION, status=h.STATUS, python="3.11.9",
                    files={k: sha256(v).hexdigest() for k, v in files.items()})
    files["integrity.json"] = f.encoded(manifest)
    return files, info


def build():
    files, info = assemble()
    out = g.ROOT/("h1_"+info["utc"])
    out.mkdir(exist_ok=False)
    archive = out/(h.VERSION+"-h1.zip")
    with ZipFile(archive, "x") as z:
        for key, data in sorted(files.items()):
            z.writestr(ZipInfo(key), data, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(archive) as z:
        if z.testzip() or {k: z.read(k) for k in z.namelist()} != files:
            raise ValueError("Transfer corruption")
    info.update(archive=f.sha256_file(archive), integrity=sha256(files["integrity.json"]).hexdigest(),
                archive_bytes=archive.stat().st_size, model_bytes=len(files["candidate.joblib"]),
                builder=f.sha256_file(Path(__file__)))
    (out/"build.json").write_bytes(f.encoded(info))
    return archive, info


if __name__ == "__main__":
    sys.addaudithook(g.protect_files)
    archive, evidence = build()
    print(archive, evidence["archive"], evidence["integrity"])
