"""Local ZIP limited to the synthetic demonstration; no weights or source images."""
from pathlib import Path
import io
import json
import sys
import zipfile
import subprocess
from time import perf_counter

from .audit import ROOT, check, digest, write
from .reference_index import Bank, VERSION
from .encoder import MODEL, REV, PINS

MODULES = ("audit","encoder","preprocessing","reference_index","fixtures","retrieval","inference","__main__")
BANK = ("embedding_index.json","embeddings.npy","embedding_manifest.json")
FILES = ({"vision/"+name+".py" for name in MODULES} |
         {"bank/"+f for f in BANK} | {"README.md","pyproject.toml","uv.lock","integrity.json","vision/__init__.py"})


def extract(path, folder, expected):
    check(path.stat().st_size<=4_000_000,"Archive too large")
    data = path.read_bytes()
    check(digest(data)==expected,"ZIP digest")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        check(set(z.namelist())==FILES and len(z.namelist())==len(FILES) and
              sum(f.file_size for f in z.infolist())<=6_000_000,"Invalid ZIP members")
        entries = {name:z.read(name) for name in FILES}
    manifest = json.loads(entries["integrity.json"])
    check(manifest=={n:digest(b) for n,b in entries.items() if n!="integrity.json"},"Member integrity")
    folder.mkdir()
    for name,data in entries.items():
        f = folder/name
        f.parent.mkdir(exist_ok=True)
        with f.open("xb") as file:
            file.write(data)
        check(digest(f.read_bytes())==manifest.get(name,digest(data)),"Extracted bytes")


def package(out,pin):
    start = perf_counter()
    Bank.load(out,pin)
    files = {"vision/"+s+".py":Path(__file__).with_name(s+".py").read_bytes() for s in MODULES}
    files["vision/__init__.py"] = b""
    for name in BANK:
        files["bank/"+name] = (out/name).read_bytes()
    for name in ("pyproject.toml","uv.lock"):
        files[name] = (ROOT/"vision_env"/name).read_bytes()
    files["README.md"] = f"""# {VERSION} — TECHNICAL_DEMO_ONLY
Check the external archive SHA before extraction. Use Python 3.11.9, Windows AMD64 or Linux x86_64.
From the extracted directory run uv sync --locked --group clip.
Get these files via HTTPS from https://huggingface.co/{MODEL}/resolve/{REV}/
and save them under model/ with unchanged names. Model card declares MIT.
{json.dumps(PINS,indent=2)}
Run uv run --locked --group clip python -m vision --demo --bank bank --pin {pin} --model model
No physical diagnosis, certified label, OCR or rights clearance. Only generated fixtures
are comparable. Omit --demo for binary PNG/JPEG stdin (out of scope by default).
""".encode()
    files["integrity.json"] = json.dumps({n:digest(b) for n,b in files.items()},indent=2).encode()
    archive = out/(VERSION+".zip")
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED) as z:
        for name,data in files.items():
            z.writestr(name,data)
    trusted = digest(archive.read_bytes())
    dest = out/"isolated"
    extract(archive,dest,trusted)
    cmd = [sys.executable,"-I","-B","-c",
           "import sys,runpy;sys.path.insert(0,'.');runpy.run_module('vision',run_name='__main__')",
           "--model",str(out.parent/"model"),"--bank","bank","--pin",pin,"--demo"]
    proc = subprocess.run(cmd,cwd=dest,capture_output=True,text=True,timeout=240)
    check(proc.returncode==0,proc.stderr)
    got = json.loads(proc.stdout)
    ref = json.loads((out/"retrieval_results.json").read_bytes())[0]
    check(got["decision"]==ref["decision"] and got["evidence"]==ref["evidence"] and
          abs(got["score"]-ref["score"])<=1e-5,"ZIP parity")
    result = dict(sha256=trusted,size=archive.stat().st_size,seconds=perf_counter()-start,
                  bank=pin,error=abs(got["score"]-ref["score"]),decision=got["decision"])
    write(out/"package_manifest.json",result)
    print(result)


if __name__=="__main__":
    stamp,run,pin = sys.argv[1:]
    check(stamp.isalnum() and run.startswith("run_") and run[4:].isalnum(),"Run path")
    package(ROOT/"data/processed/vision"/stamp/run,pin)
