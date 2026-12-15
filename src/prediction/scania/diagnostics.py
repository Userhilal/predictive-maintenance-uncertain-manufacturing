"""Paired internal diagnostics on the same holdout predictions."""
from .checkpoint import open_run, verified, L, HASH, check
from .sprint import OLD, record, SAVE, resources
from . import recurrent as r, temporal as t
from .inference import checked_bytes, unpack, score
from .uncertainty import review, crossfit
from .metrics import metrics

from time import perf_counter as clock
import sys
import numpy as np
from sklearn.metrics import average_precision_score as ap


def cohort(x,m):
    n = 737995
    data = x[n:]
    ids,ts,prev,y,_ = m[n:].T
    prev = np.where(prev < 0,-1,prev-n).astype(int)
    return data,ids,ts,prev,y.astype(int)


def subset(ids,prev):
    chosen = np.random.default_rng(42).choice(np.unique(ids),256,replace=False)
    rows = np.flatnonzero(np.isin(ids,chosen))
    mapping = np.full(len(ids),-1)
    mapping[rows] = np.arange(len(rows))
    links = np.where(prev[rows]<0,-1,mapping[prev[rows]])
    check(np.array_equal(links<0,prev[rows]<0),'Incomplete subset')
    return rows,links


def evaluate(y,p,w):
    return dict(weighted=metrics(y,p,w),raw=metrics(y,p),review=review(y,p,w))


def calibration(y,p,w):
    bins = np.minimum((p*10).astype(int),9)
    result = []
    for k in range(10):
        mask = bins == k
        if mask.any():
            result.append([int(mask.sum()),float(np.average(p[mask],weights=w[mask])),
                           float(np.average(y[mask],weights=w[mask]))])
    return result


def sensitivity(x,ts,prev,y,w,models,scores,out):
    rng = np.random.default_rng(42)
    rows = np.arange(len(x))
    base = {k:ap(y,p,sample_weight=w) for k,p in scores.items()}
    permutations = {}
    # Repeat the same row permutation across all columns of each block.
    for k in ['HGB','Boost']:
        z = x.copy() if k=='HGB' else t.summary(x,ts,prev,rows)
        groups = {'levels':slice(0,105)}
        if k == 'Boost':
            groups.update(delta=slice(105,210),trend=slice(210,315),context=slice(315,320))
        for group,block in groups.items():
            drops = []
            for _ in range(3):
                perturbed = z.copy()
                perturbed[:,block] = z[rng.permutation(len(x)),block]
                p = models[k].predict_proba(perturbed)[:,1]
                drops.append(float(base[k]-ap(y,p,sample_weight=w)))
            permutations[k+'.'+group] = drops
    # Select one last eligible readout for up to 32 vehicles with four points.
    ix = r.windows(prev,rows,4)
    last = np.ones(len(rows),bool)
    last[prev[prev>=0]] = False
    cases = rows[last & (ix[0]>=0)][:32]
    check(len(cases)==32,'Occlusion size')
    params,mu,std = models['LSTM']
    encoded = t.encode(x,mu,std)
    impacts = []
    for lag in range(4):
        masked = ix[:,cases].copy()
        masked[3-lag] = -1
        impacts.append(r.forward(params,encoded,masked)-scores['LSTM'][cases])
    np.savez(out/'occlusion.npz',subset_positions=cases,changes=impacts)
    missing = x.copy()
    missing[rng.random(x.shape)<.05] = np.nan
    noisy = x*(1+rng.uniform(-.01,.01,x.shape))
    robustness = {}
    for case,data in [('missing',missing),('jitter',noisy),('remove_previous',x)]:
        results = {}
        for k,model in models.items():
            if case == 'remove_previous':
                if k == 'HGB':
                    continue
                # Rewire only the endpoint link, never recursively skip every second point.
                p = scores[k].copy()
                if k == 'LSTM':
                    masked = ix.copy()
                    masked[-2] = -1
                    p = r.forward(params,encoded,masked)
                else:
                    first = np.where(ix[0]>=0,ix[0],np.where(ix[1]>=0,ix[1],rows))
                    z = t.summary(x,ts,prev,rows)
                    older = ix[1]
                    delta = x-x[np.maximum(older,0)]
                    delta[older<0] = np.nan
                    dt = ts-ts[first]
                    z[:,105:210] = delta
                    z[:,210:315] = (x-x[first])/np.where(dt>0,dt,np.nan)[:,None]
                    z[:,315] = np.where(older<0,np.nan,ts-ts[np.maximum(older,0)])
                    z[:,316] = dt
                    z[:,318] = (delta<0).sum(1)
                    z[:,319] = np.isfinite(delta).sum(1)
                    p = model.predict_proba(z)[:,1]
            else:
                p = score(k,model,data,ts,prev,rows)
            results[k] = dict(AP=float(ap(y,p,sample_weight=w)),delta_AP=float(ap(y,p,sample_weight=w)-base[k]),
                              mean_abs=float(np.average(abs(p-scores[k]),weights=w)),
                              flips=int(((p>=.5)!=(scores[k]>=.5)).sum()))
        robustness[case] = results
    return dict(permutations=permutations,occlusion=np.mean(np.abs(impacts),axis=1).tolist(),
                robustness=robustness,base_AP=base,points=len(rows),positive=int(y.sum()),
                new_missing=int(np.isnan(missing).sum()-np.isnan(x).sum()))


def analyze(stamp,ready,trained):
    start = clock()
    root,refs,info,x,m,saved = open_run(stamp,ready)
    folder = root/'training'
    training = verified(folder,'trained.json',trained)
    check(training['ready']==ready,'Checkpoint')
    out = root/'analysis'
    out.mkdir()
    hashes = training['hashes']
    paths = dict(HGB=(OLD/'HGB.joblib',refs['HGB.joblib']),
                 Boost=(folder/'Boost.joblib',hashes['Boost.joblib']),
                 LSTM=(folder/'LSTM.npz',hashes['LSTM.npz']))
    models = {k:unpack(k,checked_bytes(*v)) for k,v in paths.items()}
    x,ids,ts,prev,y = cohort(x,m)
    w,dummy,hgb = saved.T
    scores = dict(Dummy=dummy,HGB=hgb,Boost=np.load(folder/'Boost.npy'),LSTM=np.load(folder/'LSTM.npy'))
    parity = {}
    for k,model in models.items():
        generated = np.concatenate([score(k,model,x,ts,prev,np.arange(i,min(i+8192,len(y))))
                                    for i in range(0,len(y),8192)]) if k!='LSTM' else score(
                                        k,model,x,ts,prev,np.arange(len(y)))
        parity[k] = float(abs(generated-scores[k]).max())
        check(parity[k] <= 1e-12, 'Parity '+k)
        print(k,parity[k],flush=True)
    saturation = {str(i):[int(((hgb==i)&(y==j)).sum()) for j in (0,1)] for i in (0,1)}
    scores['OOF'],folds = crossfit(hgb,y,w,ids)
    np.save(out/'sigmoid.npy',scores['OOF'])
    comparison = {k:evaluate(y,p,w) for k,p in scores.items()}
    candidate = max(models,key=lambda k:comparison[k]['weighted']['AP'])
    check(comparison[candidate]['weighted']['AP']>comparison['Dummy']['weighted']['AP'],'No gain')
    SAVE(out/'comparison.json',dict(metrics=comparison,internal_candidate=candidate,folds=folds,
         curves={k:calibration(y,p,w) for k,p in scores.items()},parity=parity,saturation=saturation))
    print('selected',candidate,flush=True)
    rows,links = subset(ids,prev)
    details = sensitivity(x[rows],ts[rows],links,y[rows],w[rows],models,
                          {k:scores[k][rows] for k in models},out)
    np.save(out/'subset.npy',rows)
    SAVE(out/'sensitivity.json',details)
    record(out,'analysis.json',dict(trained=trained,seconds=clock()-start,resources=resources(),
           code={k:HASH(L.Path(__file__).with_name(k+'.py')) for k in
                 ['diagnostics','inference','uncertainty']}),sorted(f.name for f in out.iterdir()))


if __name__ == '__main__':
    analyze(*sys.argv[1:])
