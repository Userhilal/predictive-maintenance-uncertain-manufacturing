"""Small CPU LSTM. Explicit backpropagation through valid steps only."""
import numpy as np
from scipy.special import expit


def windows(prev, rows, length):
    ix = np.empty((length, len(rows)), dtype=np.int64)
    for j in reversed(range(length)):
        ix[j] = rows
        rows = np.where(rows < 0, -1, prev[rows])
    return ix


def init(d, h=16):
    rng = np.random.default_rng(42)
    b = np.zeros(4*h)
    b[h:2*h] = 1
    return [rng.normal(0, (d+h)**-.5, (d+h,4*h)), b,
            rng.normal(0, h**-.5, h), np.zeros(1)]


def forward(params, data, ix, y=None):
    W,b,v,a = params
    h = np.zeros((ix.shape[1], v.size))
    c = np.zeros_like(h)
    history = []
    for rows in ix:
        mask = (rows >= 0)[:,None]
        z = np.column_stack((data[np.maximum(rows,0)],h))
        u = z @ W + b
        i,f,o = np.split(expit(u[:,:3*v.size]),3,axis=1)
        g = np.tanh(u[:,3*v.size:])
        new = f*c + i*g
        t = np.tanh(new)
        if y is not None:
            history.append((mask,z,c,i,f,o,g,t))
        c = np.where(mask,new,c)
        h = np.where(mask,o*t,h)
    logits = h @ v + a
    p = expit(logits)
    if y is None:
        return p
    e = (p-y)/len(y)
    grads = [np.zeros_like(W),np.zeros_like(b),h.T @ e,np.array([e.sum()])]
    dh = e[:,None]*v
    dc = np.zeros_like(c)
    for mask,z,old,i,f,o,g,t in reversed(history):
        ds = (dc + dh*o*(1-t*t))*mask
        du = np.column_stack((ds*g*i*(1-i), ds*old*f*(1-f),
                              dh*t*o*(1-o)*mask, ds*i*(1-g*g)))
        grads[0] += z.T @ du
        grads[1] += du.sum(axis=0)
        dh = np.where(mask, du @ W[-v.size:].T, dh)
        dc = np.where(mask, ds*f, dc)
    return np.mean(np.logaddexp(0,logits)-y*logits), grads


def epoch(params, data, prev, y, rows, length, batch=512):
    m,s = [[np.zeros_like(p) for p in params] for _ in range(2)]
    for step,start in enumerate(range(0,len(rows),batch),1):
        ids = rows[start:start+batch]
        loss,grads = forward(params,data,windows(prev,ids,length),y[ids])
        if not np.isfinite(loss):
            raise ValueError('Unstable training')
        for p,g,mu,var in zip(params,grads,m,s):
            mu *= .9
            mu += .1*g
            var *= .999
            var += .001*g*g
            p -= .003*(mu/(1-.9**step))/(np.sqrt(var/(1-.999**step))+1e-8)


def predict(params, data, prev, rows, length):
    return np.concatenate([forward(params,data,windows(prev,rows[i:i+1024],length))
                           for i in range(0,len(rows),1024)])
