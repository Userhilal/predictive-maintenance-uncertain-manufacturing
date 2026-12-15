"""S6. Measure cost on whole training vehicles before either production fit."""
from .checkpoint import open_run, HASH, check, L
from .sprint import SAVE, resources, record
from .metrics import metrics
from . import recurrent as r, temporal as t
from time import perf_counter as clock
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
import joblib
import sys


def train(stamp, ready):
    start = clock()
    out,refs,info,x,m,scores = open_run(stamp,ready)
    folder = out/'training'
    folder.mkdir()
    n = 737995
    rows = np.arange(n)
    test_rows = np.arange(n,len(x))
    y = m[:,3].astype(int)
    prev = m[:,2].astype(int)
    check(info['lengths'][0][3] >= 4, 'Length')
    check(np.all(prev < np.arange(len(x))) and np.all((prev[n:] < 0)|(prev[n:] >= n)),
          'Future or cross-group link')
    check(resources().get('available_RAM', 9e9) > 6e9, 'Insufficient RAM')
    rng = np.random.default_rng(42)
    vehicles = rng.permutation(np.unique(m[:n,0]))
    pilot = rows[np.isin(m[:n,0], vehicles[:512])]
    length = 4
    hgb = HistGradientBoostingClassifier(max_iter=50,max_leaf_nodes=15,min_samples_leaf=50,
                                        early_stopping=False,random_state=42)
    sources = {a: HASH(L.Path(__file__).with_name(a+'.py')) for a in
               ('train_temporal','temporal','checkpoint','recurrent')}
    SAVE(folder/'protocol.json',dict(ready=ready,code=sources,HGB=hgb.get_params(),
         lstm=dict(inputs=210,hidden=16,length=length,seed=42,optimizer='Adam',lr=.003,
                   epochs=1,batch=512,loss='binary cross entropy'),
         criteria='Max vehicle AP, internal only. Full if estimated under 540 s else first 4096 vehicles for both.',
         pilot='512 vehicles by RNG 42 permutation, 50 HGB rounds and 1 epoch. No evaluation.',
         fit='unweighted, no early stopping; no holdout preprocessing'))
    ts = m[:,1]
    start_pilot = clock()
    z = t.summary(x,ts,prev,pilot)
    trial = HistGradientBoostingClassifier(**hgb.get_params())
    trial.fit(z,y[pilot])
    first = clock()
    # A timing pilot uses a simple masked input without fitting a scaler.
    tiny = np.column_stack((np.nan_to_num(x[pilot]),np.isnan(x[pilot])))
    local = np.full(n,-1)
    local[pilot] = np.arange(len(pilot))
    links = np.where(prev[pilot] < 0,-1,local[prev[pilot]])
    r.epoch(r.init(210),np.tanh(tiny),links,y[pilot],rng.permutation(len(pilot)),length)
    second = clock()
    th,tl = first-start_pilot,second-first
    estimate = (th+tl)*n/len(pilot)
    fit = rows if estimate <= 540 else rows[np.isin(m[:n,0],vehicles[:4096])]
    costs = dict(pilot_rows=len(pilot),pilot_HGB=th,pilot_LSTM=tl,estimate=estimate,
                 fit_rows=len(fit),fit_vehicles=len(np.unique(m[fit,0])),positive=int(y[fit].sum()))
    print(costs,flush=True)
    SAVE(folder/'pilot.json',costs)
    check(estimate*len(fit)/n < 600, 'Pilot too slow')
    stats = {}
    for kind in ['Boost','LSTM']:
        before = clock()
        if kind == 'Boost':
            def make(ix):
                a = np.empty((len(ix),320))
                for j in range(0,len(ix),4096):
                    a[j:j+4096] = t.summary(x,ts,prev,ix[j:j+4096])
                return a
            matrix = make(fit)
            costs['decreases'] = int(matrix[:,-2].sum())
            costs['comparable'] = int(matrix[:,-1].sum())
            fit_start = clock()
            hgb.fit(matrix,y[fit])
            del matrix
            joblib.dump(hgb,folder/'Boost.joblib')
            infer = clock()
            p = np.concatenate([hgb.predict_proba(make(test_rows[j:j+8192]))[:,1]
                                for j in range(0,len(test_rows),8192)])
        else:
            mu,std = t.scaling(x[:n] if len(fit)==n else x[fit])
            data = np.empty((len(x),210))
            for j in range(0,len(x),8192):
                data[j:j+8192] = t.encode(x[j:j+8192],mu,std)
            params = r.init(data.shape[1])
            fit_start = clock()
            r.epoch(params,data,prev,y[:n],np.random.default_rng(42).permutation(fit),length)
            np.savez(folder/'LSTM.npz',*params,mu=mu,std=std)
            infer = clock()
            p = r.predict(params,data,prev,test_rows,length)
        end = clock()
        np.save(folder/(kind+'.npy'),p)
        stats[kind] = dict(prep=fit_start-before,fit_save=infer-fit_start,predict=end-infer,
                           weighted=metrics(y[n:],p,scores[:,0]),raw=metrics(y[n:],p))
        SAVE(folder/(kind+'.json'),stats[kind])
        print(kind,stats[kind],resources(),flush=True)
    record(folder,'trained.json',dict(ready=ready,costs=costs,resources=resources(),
           seconds=clock()-start),sorted(f.name for f in folder.iterdir()))


if __name__ == '__main__':
    train(*sys.argv[1:])
