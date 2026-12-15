"""Internal HGB package. No fitting. Verify code, archive, candidate and inference."""
from .checkpoint import open_run, verified, HASH, L, check
from .sprint import record, SAVE, resources, datetime, timezone
from .inference import checked_bytes
from .diagnostics import cohort
from .recurrent import windows
from importlib.metadata import version
from time import perf_counter as clock
import sys
import subprocess
import zipfile
import json
import numpy as np


def payload(x,ts,ix,names):
    return [dict(time_step=float(ts[j]),sensors={k:None if np.isnan(v) else float(v)
            for k,v in zip(names,x[j])}) for j in ix if j>=0]


SMOKE = """
from pathlib import Path
import sys, json
sys.path.insert(0,str(Path.cwd()))
from scania_internal.inference import Predictor
model = Predictor('scania_internal',sys.argv[1])
print(json.dumps([model.predict(h,explain=True) for h in json.load(sys.stdin)],allow_nan=False))
"""


def build(stamp,ready,trained,analysis):
    start = clock()
    root,refs,info,x,m,saved = open_run(stamp,ready)
    a,b = root/'training',root/'analysis'
    training = verified(a,'trained.json',trained)
    audit = verified(b,'analysis.json',analysis)
    check(training['ready']==ready and audit['trained']==trained,'Chain')
    protocol = json.loads((a/'protocol.json').read_bytes())
    for mod,digest in (protocol['code']|audit['code']).items():
        check(HASH(L.Path(__file__).with_name(mod+'.py'))==digest,mod)
    comparison = json.loads((b/'comparison.json').read_bytes())
    check(comparison['internal_candidate']=='Boost','Package is only for the temporal HGB')
    out = root/datetime.now(timezone.utc).strftime('package_%Y%m%dT%H%M%S%fZ')
    package = out/'scania_internal'
    package.mkdir(parents=True)
    (package/'__init__.py').write_bytes(b'')
    for mod in ('temporal','recurrent','inference','uncertainty'):
        path = L.Path(__file__).with_name(mod+'.py')
        (package/path.name).write_bytes(checked_bytes(path,(protocol['code']|audit['code'])[mod]))
    pin = training['hashes']['Boost.joblib']
    (package/'weights.bin').write_bytes(checked_bytes(a/'Boost.joblib',pin))
    deps = {p:version(p) for p in ('numpy','scipy','scikit-learn','joblib','threadpoolctl')}
    (package/'requirements.txt').write_text(''.join(k+'=='+v+'\n' for k,v in deps.items()),encoding='utf8')
    (package/'README.md').write_text("""# Internal prototype, Python 3.11.9
Check the external archive SHA before extraction or import. Use the pinned dependencies.
From the extracted parent directory, import Predictor from scania_internal.inference.
Instantiate Predictor("scania_internal", external_candidate_sha256) once.
Call predict(history, explain=True). Provide the last 4 consecutive available readouts of
one vehicle through the query time (shorter only at startup), oldest first. Each dictionary
has time_step (nonnegative number in original units) and sensors (all 105 keys in
candidate.json, numeric values or None). Vehicle identity and continuity are the caller's
responsibility. Output is an uncalibrated ranking score for recorded repair within 48 units.
The optional sensitivity deletes the penultimate observation without backfill.
No industrial use, no official equivalence. No human policy or causal interpretation.
""",encoding='utf8')
    spec = SAVE(package/'candidate.json',dict(
        status='INTERNAL_SNAPSHOT_TEST_LOCKED',version='scania-x-h48-boost-v0.1.0',
        model='Boost',sha256=pin,dependencies=deps,names=info['names'],
        target='0 < time to first recorded repair <= 48; insufficient censored follow-up excluded',
        input='1..4 consecutive readings through query in chronological order. Null for missing.',
        transform='105 levels, 105 last differences, 105 slopes over available window, last gap, elapsed, missing, decreases, comparable. Native NaN.',
        calibration='none',parameters=protocol['HGB'],s3=info['s3'],s4=info['s4'],
        ready=ready,trained=trained,analysis=analysis,
        evaluation='Same internal known points, primary AP with 1/m. Descriptive threshold 0.5.',
        results=comparison['metrics']['Boost'],
        limits=['Censoring selection','Repeated points','Development selection','BLOCKED_TASK_TARGET_MISMATCH']))
    spec_pin = HASH(spec)
    archive = out/'scania_internal.zip'
    files = {p.name:HASH(p) for p in package.iterdir()}
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for name in files:
            z.write(package/name,'scania_internal/'+name)
    dest = out/'isolated'
    dest.mkdir()
    with zipfile.ZipFile(archive) as z:
        check(z.testzip() is None and z.namelist()==['scania_internal/'+f for f in files],'ZIP')
        z.extractall(dest)
    for name,digest in files.items():
        checked_bytes(dest/'scania_internal'/name,digest)
    x,ids,ts,prev,y = cohort(x,m)
    ix = windows(prev,np.arange(len(x)),4)
    counts = (ix>=0).sum(0)
    cases = np.unique(np.concatenate([np.flatnonzero(counts==k)[:12] for k in range(1,5)]+[
        np.flatnonzero(np.isnan(x).any(1))[:24],np.flatnonzero(y)[:24],
        np.random.default_rng(42).choice(len(y),64,replace=False)]))
    samples = [payload(x,ts,ix[:,j],info['names']) for j in cases]
    run = subprocess.run([sys.executable,'-I','-B','-c',SMOKE,spec_pin],cwd=dest,
                         input=json.dumps(samples,allow_nan=False),capture_output=True,text=True)
    check(run.returncode==0,run.stderr)
    results = json.loads(run.stdout)
    error = float(np.max(abs(np.array([v['score'] for v in results])-np.load(a/'Boost.npy')[cases])))
    check(error<=1e-12 and set(counts[cases])=={1,2,3,4},'Inference parity')
    stats = dict(files=files,cases=len(cases),max_error=error,seconds=clock()-start,
                 resources=resources(),archive_size=archive.stat().st_size,candidate=spec_pin,
                 code=HASH(L.Path(__file__)))
    print(out,stats,flush=True)
    record(out,'package.json',stats,[archive.name])


if __name__ == '__main__':
    build(*sys.argv[1:])
