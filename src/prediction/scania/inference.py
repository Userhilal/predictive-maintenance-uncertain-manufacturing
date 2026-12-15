"""Internal Component X score. Load only a trusted bundle with an external SHA-256."""
import hashlib
import io
import json
import math
from pathlib import Path
from importlib.metadata import version

import joblib
import numpy as np

from . import temporal, recurrent
from .uncertainty import indicators


def checked_bytes(path, pin):
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != pin:
        raise ValueError('Untrusted bytes')
    return data


def unpack(kind, data):
    if kind == 'LSTM':
        with np.load(io.BytesIO(data), allow_pickle=False) as f:
            params = [f['arr_'+str(i)] for i in range(4)]
            return params,f['mu'],f['std']
    if kind not in ('HGB','Boost'):
        raise ValueError('Model')
    model = joblib.load(io.BytesIO(data))
    if list(model.classes_) != [0,1] or model.n_features_in_ != (105 if kind=='HGB' else 320):
        raise ValueError('Unexpected model')
    return model


def validate(history, names):
    if not isinstance(history,list) or not 1 <= len(history) <= 4:
        raise ValueError('Expected one to four consecutive readouts')
    if len(set(names)) != 105 or len(names) != 105:
        raise ValueError('Schema')
    x = np.empty((len(history),105))
    times = []
    for j,row in enumerate(history):
        if not isinstance(row,dict) or set(row) != {'time_step','sensors'}:
            raise ValueError('Metadata')
        ts = row['time_step']
        if type(ts) not in (int,float) or not math.isfinite(ts) or ts < 0 or (times and ts <= times[-1]):
            raise ValueError('Time order')
        times.append(ts)
        values = row['sensors']
        if not isinstance(values,dict) or set(values) != set(names):
            raise ValueError('Unexpected features')
        for k,key in enumerate(names):
            value = values[key]
            if value is not None and (type(value) not in (int,float) or not math.isfinite(value)):
                raise ValueError('Use null for missing measurements')
            x[j,k] = np.nan if value is None else value
    ts = np.array(times,dtype=float)
    if np.any(np.diff(ts) <= 0):
        raise ValueError('Time precision')
    return x,ts


def score(kind,model,x,ts,prev,rows):
    if kind == 'LSTM':
        params,mu,sd = model
        return recurrent.predict(params,temporal.encode(x,mu,sd),prev,rows,4)
    features = x[rows] if kind == 'HGB' else temporal.summary(x,ts,prev,rows)
    return model.predict_proba(features)[:,1]


class Predictor:
    def __init__(self,folder,manifest_sha256):
        folder = Path(folder)
        self.spec = json.loads(checked_bytes(folder/'candidate.json',manifest_sha256))
        for package,v in self.spec['dependencies'].items():
            if version(package) != v:
                raise ValueError('Version mismatch '+package)
        self.kind = self.spec['model']
        self.model = unpack(self.kind,checked_bytes(folder/'weights.bin',self.spec['sha256']))

    def predict(self,history,explain=False):
        x,ts = validate(history,self.spec['names'])
        n = len(x)
        p = float(score(self.kind,self.model,x,ts,np.arange(n)-1,np.array([n-1]))[0])
        if not 0 <= p <= 1:
            raise ValueError('Invalid score')
        entropy,distance = indicators(p)
        warnings = ['Internal development only. Uncalibrated. Official target mismatch unresolved.']
        if n < 4 and self.kind != 'HGB':
            warnings.append('Short history')
        if np.isnan(x).any():
            warnings.append('Missing values')
        result = dict(version=self.spec['version'],model=self.kind,score=p,
                      horizon=48,calibrated=False,entropy=float(entropy),
                      distance_to_half=float(distance),warnings=warnings)
        if explain and n > 1 and self.kind != 'HGB':
            result['score_change_without_previous'] = self.predict(history[:-2]+history[-1:])['score']-p
        return result
