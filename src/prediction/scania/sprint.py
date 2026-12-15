"""S5 private checkpoint. Only authenticated S4 and S3 paths."""
from .run import L, HASH, SAVE, resources, datetime, timezone
import csv
import io
import sys
import time
import json
import subprocess
import numpy as np

BASE = L.DATA / 'processed/scania_s5_v1'
OLD = L.DATA / 'processed/scania_s4_v1/20261215T162140988405Z'
PIN = '94f5dbfe9b31625868c541ff50cc8f2c3dc74db71dd880ffec4632d43ff8235e'
check = L.require


def authenticate(out):
    L.s3.regular(out)
    subprocess.run(['git', 'check-ignore', '-q', '--', out.relative_to(L.ROOT).as_posix()],
                   cwd=L.ROOT, check=True)
    allowed = {'training_manifest.json', 'HGB.joblib', 'holdout.csv', 'configuration.json'}
    guard = L.guard(out)

    def audit(event, args):
        if event == 'open' and not isinstance(args[0], int):
            path = L.Path(L.os.fsdecode(args[0])).absolute()
            if path.parent == OLD and path.name in allowed and not args[2] & (
                    L.os.O_WRONLY | L.os.O_RDWR | L.os.O_CREAT | L.os.O_TRUNC | L.os.O_APPEND):
                L.s3.regular(path)
                return
        guard(event, args)
    sys.addaudithook(audit)
    src = OLD / 'training_manifest.json'
    check(HASH(src) == PIN, 'S4')
    refs = json.loads(src.read_bytes())['outputs']
    for name in allowed - {src.name}:
        check(HASH(OLD / name) == refs[name], name)
    config = json.loads((OLD / 'configuration.json').read_bytes())
    for name, digest in config['code'].items():
        check(HASH(L.ROOT / name) == digest, name)
    check(config['base_s3'] == L.PIN == HASH(L.REC), 'S3')
    return refs


def record(out, name, details, files):
    path = SAVE(out / name, dict(details, hashes={f: HASH(out / f) for f in files}))
    print(name, HASH(path), flush=True)


def prepare():
    start = time.perf_counter()
    out = BASE / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    refs = authenticate(out)
    before = resources()
    print(out, before, flush=True)
    check(before['disk_free'] > 5e9 and before.get('available_RAM', 9e9) > 4e9, 'Resources')
    out.mkdir(parents=True)
    n = 737995 + 182063
    x = np.empty((n, 105))
    # vehicle, timestamp, previous supervised row (-1 at start), label, CSV row
    meta = np.empty((n, 5))
    last, unknown = {}, set()
    counts = {L.FIT: 0, L.HOLD: 737995}
    skipped = {L.FIT: 0, L.HOLD: 0}
    with L.ExitStack() as stack:
        digests = L.references(stack)
        streams = {p: L.checked(stack, p, h) for p, h in digests.items()}
        names = json.load(streams[L.CONTRACT])['source_sensor_column_names_in_original_order']
        readers = [csv.reader(stack.enter_context(io.TextIOWrapper(
            streams[p], encoding='utf-8-sig', newline=''))) for p in (L.RAW, L.INDEX, L.MANIFEST)]
        scores = csv.reader(stack.enter_context((OLD / 'holdout.csv').open(encoding='utf-8-sig')))
        print(next(scores), flush=True)
        pred = []
        for g, key, label, values, blank in L.aligned(*readers, names):
            v, t, row, ordinal = key
            if not label:
                unknown.add(v)
                skipped[g] += 1
                continue
            i = counts[g]
            check(v not in unknown and str(int(v)) == v and int(v) < 2**53, 'Nonterminal UNKNOWN or id')
            meta[i] = int(v), float(t), last.get(v, -1), int(label), int(row)
            last[v] = i
            x[i] = values
            L.check_values(x[i], blank)
            counts[g] += 1
            if g == L.HOLD:
                r = next(scores)
                check(r[:5] == key + [label], 'S4 mismatch')
                pred.append(list(map(float, r[5:])))
            if (int(row)-1) in (10000, 500000):
                print('rows', row, time.perf_counter()-start, flush=True)
        check(next(scores, None) is None and HASH(OLD/'holdout.csv') == refs['holdout.csv'], 'scores')
        for p, stream in streams.items():
            stream.seek(0)
            check(L.hashlib.file_digest(stream, 'sha256').hexdigest() == digests[p], 'source drift')
    check(list(counts.values()) == [737995, n] and list(skipped.values()) == [162292,40102], 'sizes')
    a,b = meta[:737995], meta[737995:]
    L.s3.disjoint(set(a[:,0]), set(b[:,0]))
    stats = []
    for data, vehicles, pos in [(a,18869,20721),(b,4680,5037)]:
        sizes = np.unique(data[:,0], return_counts=True)[1]
        check(len(sizes) == vehicles and data[:,3].sum() == pos, 'cohort')
        stats.append(np.percentile(sizes,[0,10,25,50,75,90,100]).tolist())
    prev = meta[:,2].astype(int)
    mask = prev >= 0
    gaps = meta[mask,1] - meta[prev[mask],1]
    check(np.all(gaps > 0) and np.all(meta[mask,0] == meta[prev[mask],0]), 'temporal')
    check(np.allclose(L.weights(b[:,0])[0], np.array(pred)[:,0], atol=1e-12, rtol=0), 'weights')
    for name, data in [('x',x), ('meta',meta), ('pred',pred)]:
        np.save(out/name, data)
    info = dict(s3=L.PIN,s4=PIN,code=HASH(L.Path(__file__)),names=names,seconds=time.perf_counter()-start,
                resources=resources(), lengths=stats, gaps=np.percentile(gaps,[0,50,100]).tolist(), skipped=skipped)
    print(stats, info['gaps'], info['seconds'])
    record(out,'ready.json',info,['x.npy','meta.npy','pred.npy'])


if __name__ == '__main__':
    prepare()
