"""Internal exploration only. No production calibration or decision rule."""
import numpy as np
from scipy.special import entr
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold


def indicators(p):
    return (entr(p)+entr(1-p))/np.log(2),np.abs(p-.5)


def review(y,p,w):
    entropy,distance = indicators(p)
    mask = distance <= .1
    return dict(mean_entropy=float(np.average(entropy,weights=w)),
                mean_distance=float(np.average(distance,weights=w)),
                review=int(mask.sum()),review_events=int(y[mask].sum()),
                automatic_misses=int(((~mask)&(p<.5)&(y==1)).sum()),
                automatic_hits=int(((~mask)&(p>=.5)&(y==1)).sum()),
                review_mass=float(np.average(mask,weights=w)))


def crossfit(p,y,w,ids):
    folds = GroupKFold(5,shuffle=True,random_state=42)
    out = np.full_like(p,np.nan,dtype=float)
    records = []
    for a,b in folds.split(p,y,ids):
        if set(ids[a]).intersection(ids[b]):
            raise ValueError('Overlapping vehicles')
        model = LogisticRegression(C=1,solver='lbfgs',tol=1e-9,max_iter=500)
        model.fit(p[a,None],y[a],sample_weight=w[a])
        if model.n_iter_[0] >= 500:
            raise ValueError('Convergence')
        out[b] = model.predict_proba(p[b,None])[:,1]
        records.append([len(b),len(set(ids[b])),float(model.coef_[0,0]),float(model.intercept_[0])])
    if not np.isfinite(out).all():
        raise ValueError('Incomplete calibration')
    return out, records
