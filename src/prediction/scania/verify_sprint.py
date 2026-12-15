"""Read-only verification of the original sprint. No model fit or calibration."""
from .checkpoint import open_run, verified, HASH, L, check
from .diagnostics import cohort, subset, evaluate
from .inference import Predictor
from .recurrent import windows
from .temporal import summary
import numpy as np
from sklearn.metrics import average_precision_score
import json
import zipfile


STAMP = '20261215T163803566426Z'
READY = '8fb0766dcef9600d3083977e3cd672693f51087c1da043db2cfba8d6688df62b'
TRAIN = 'be149ca9569e56a0433b13b6da6f4b19379e1a67efdd9fd5f50753af6dce52b4'
ANALYSIS = '65f321e03b59efcacf45cb8c1b1a8248b33358c24a852823a3b80d5f92b3dbef'
PACKAGE = 'package_20261215T164710756804Z'
FIGURES = 'figures_20261215T164916035049Z'


def verify():
    root,refs,info,x,m,saved = open_run(STAMP,READY)
    a,b,c,d = root/'training',root/'analysis',root/PACKAGE,root/FIGURES
    tr = verified(a,'trained.json',TRAIN)
    results = verified(b,'analysis.json',ANALYSIS)
    figures = verified(d,'figures.json','0285386a1e7770259da7193e91ea6b177060c0d0a460f9b1193f0e5d7829dca6')
    package = verified(c,'package.json','c62a047b0f42dfc489d4a20c6c58253c663d97ec91ea3c14ff69be9f21462323')
    check(tr['ready']==READY and results['trained']==TRAIN and figures['analysis']==ANALYSIS,'Chain')
    protocol = json.loads((a/'protocol.json').read_bytes())
    sources = protocol['code'] | results['code'] | dict(figures=figures['code'],bundle=package['code'])
    for name,h in sources.items():
        check(HASH(L.Path(__file__).with_name(name+'.py'))==h,name)
    with zipfile.ZipFile(c/'scania_internal.zip') as z:
        check(z.testzip() is None and len(z.namelist())==len(package['files']),'CRC')
        for name,h in package['files'].items():
            path = 'scania_internal/'+name
            check(HASH(c/path)==h==L.hashlib.sha256(z.read(path)).hexdigest(),name)
    model = Predictor(c/'scania_internal',package['candidate'])
    check(model.spec['analysis']==ANALYSIS and model.spec['names']==info['names'],'Spec')
    x,ids,ts,prev,y = cohort(x,m)
    w,dummy,hgb = saved.T
    comparison = json.loads((b/'comparison.json').read_bytes())
    boost = np.load(a/'Boost.npy')
    for name,p in dict(Dummy=dummy,HGB=hgb,Boost=boost,LSTM=np.load(a/'LSTM.npy'),
                       OOF=np.load(b/'sigmoid.npy')).items():
        check(evaluate(y,p,w)==comparison['metrics'][name],name+' metrics')
    rows,links = subset(ids,prev)
    check(np.array_equal(rows,np.load(b/'subset.npy')),'Subset')
    # Recompute S9 by physically dropping the previous position from each short
    # window and constructing independent, disjoint three-slot histories.
    ix = windows(links,np.arange(len(rows)),4)[[0,1,3]].T
    vals = x[rows[np.maximum(ix.ravel(),0)]]
    times = ts[rows[np.maximum(ix.ravel(),0)]]
    chain = np.arange(len(vals))-1
    chain[::3] = -1
    chain[1::3][ix[:,0]<0] = -1
    chain[2::3][ix[:,1]<0] = -1
    z = summary(vals,times,chain,np.arange(2,len(vals),3))
    p = model.model.predict_proba(z)[:,1]
    ref = json.loads((b/'sensitivity.json').read_bytes())['robustness']['remove_previous']['Boost']
    check(abs(average_precision_score(y[rows],p,sample_weight=w[rows])-ref['AP'])<1e-12 and
          abs(np.average(abs(p-boost[rows]),weights=w[rows])-ref['mean_abs'])<1e-12,'S9')
    check(np.sum((p>=.5)!=(boost[rows]>=.5))==ref['flips'],'Flips')
    print('Verified S5-S11, code, artifacts, 5 metric tables, ZIP and removal on',len(rows),'points')


if __name__ == '__main__':
    verify()
