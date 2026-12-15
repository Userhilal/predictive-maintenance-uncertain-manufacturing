import numpy as np
from src.prediction.scania import recurrent as r
from src.prediction.scania import temporal as t
import pytest


def test_fail_closed_on_invalid_sprint(monkeypatch):
    from src.prediction.scania import checkpoint
    monkeypatch.setattr(checkpoint,'authenticate',lambda *_: pytest.fail('unexpected access'))
    for name in ['../test','test','validation','20261215T163803566426Z/../test']:
        with pytest.raises(ValueError):
            checkpoint.open_run(name,'invalid')


def test_reject_modified_outputs(tmp_path):
    from src.prediction.scania.checkpoint import HASH, verified
    import json
    data = tmp_path/'example'
    data.write_bytes(b'ok')
    manifest = tmp_path/'manifest'
    manifest.write_text(json.dumps(dict(hashes={'example':HASH(data)})))
    pin = HASH(manifest)
    verified(tmp_path,'manifest',pin)
    data.write_bytes(b'other')
    with pytest.raises(ValueError):
        verified(tmp_path,'manifest',pin)
    with pytest.raises(ValueError):
        verified(tmp_path,'manifest','0'*64)


def test_reject_before_joblib(tmp_path,monkeypatch):
    import json
    from src.prediction.scania import inference as api
    monkeypatch.setattr(api.joblib,'load',lambda *_: pytest.fail('unsafe load'))
    (tmp_path/'weights.bin').write_bytes(b'invalid')
    spec = tmp_path/'candidate.json'
    spec.write_text(json.dumps(dict(dependencies={},model='Boost',sha256='0'*64)))
    with pytest.raises(ValueError):
        api.Predictor(tmp_path,api.hashlib.sha256(spec.read_bytes()).hexdigest())


def test_subset_retains_whole_vehicles():
    from src.prediction.scania.diagnostics import subset
    ids = np.tile(np.arange(300),2)
    prev = np.r_[np.full(300,-1),np.arange(300)]
    rows,links = subset(ids,prev)
    assert len(rows)==512
    assert np.array_equal(ids[rows[256:]],ids[rows[:256]])
    assert np.array_equal(links[256:],np.arange(256))
    assert np.array_equal(subset(ids,prev)[0],rows)


def test_padding_gradient_invariant():
    p = r.init(2)
    data = np.arange(10).reshape(5,2)
    ind = np.array([[-1,-1],[1,3],[2,4]])
    y = np.array([0,1])
    for a,b in zip(r.forward(p,data,ind,y)[1],r.forward(p,data,ind[1:],y)[1]):
        np.testing.assert_allclose(a,b,atol=1e-14,rtol=0)


def test_summary_short_history():
    x = np.ones((1,105))
    z = t.summary(x,np.zeros(1),np.array([-1]),np.array([0]))
    assert np.isnan(z[:,105:316]).all()
    assert z[0,316:].tolist() == [0,0,0,0]
from src.prediction.scania.inference import validate, checked_bytes
from src.prediction.scania.uncertainty import crossfit, review, indicators


def test_authenticate_before_deserialization(tmp_path):
    import hashlib
    path = tmp_path/'weights.bin'
    path.write_bytes(b'abc')
    pin = hashlib.sha256(b'abc').hexdigest()
    data = checked_bytes(path,pin)
    path.write_bytes(b'other')
    assert data == b'abc'
    with pytest.raises(ValueError):
        checked_bytes(path,pin)


@pytest.mark.parametrize('bad',[True,float('nan'),float('inf'),'2'])
def test_validate_history(bad):
    names = [str(i) for i in range(105)]
    row = dict(time_step=1,sensors=dict.fromkeys(reversed(names),None))
    row['sensors']['0'] = 4
    x,ts = validate([row],names)
    assert x[0,0] == 4 and np.isnan(x[0,1])
    with pytest.raises(ValueError):
        validate([row,row],names)
    with pytest.raises(ValueError):
        validate([dict(row,target=1)],names)
    row['sensors']['0'] = bad
    with pytest.raises(ValueError):
        validate([row],names)


def test_calibration_and_review():
    y = np.tile([0,1],10)
    ids = np.repeat(np.arange(10),2)
    w = np.full(len(y),.5)
    p,records = crossfit(y.astype(float),y,w,ids)
    assert sum(row[1] for row in records) == 10
    assert np.all((p>0)&(p<1))
    np.testing.assert_allclose(indicators(np.array([0.,.5,1.]))[0],[0,1,0])
    result = review(np.ones(3),np.array([0.,.5,1.]),np.ones(3))
    assert result['automatic_hits']==result['automatic_misses']==result['review_events']==1


def test_causal_summary():
    x = np.arange(6*105,dtype=float).reshape(6,105)
    prev = np.array([-1,-1,0,2,3,4])
    ts = np.array([0,0,2,3,4,8])
    x[2,0] = np.nan
    z = t.summary(x,ts,prev,np.array([0,3,5]))
    assert z.shape == (3,320)
    assert np.isnan(z[0,105:315]).all()
    assert np.isnan(z[1,105]) and z[1,106] == 105
    assert z[2,211] == 315/6
    assert z[2,315:317].tolist() == [4,6]
    x[1] = -99
    x[5] = -20
    np.testing.assert_array_equal(t.summary(x,ts,prev,np.array([0,3])),z[:2])


def test_mask_and_scale():
    x = np.array([[1,2],[np.nan,1],[3,3]])
    mu,sd = t.scaling(x)
    assert mu.tolist() == [2,2]
    z = t.encode(x,mu,sd)
    assert z[1,0] == 0 and z[1,2] == 1
    with pytest.raises(ValueError):
        t.encode(np.array([[np.inf,1]]),mu,sd)


def test_bptt_all_parameters():
    p = r.init(3,2)
    x = np.arange(15).reshape(5,3)/10
    idx = r.windows(np.array([-1,-1,0,1,2]),np.array([4,3,0]),3)
    y = np.array([1,0,0])
    grad = r.forward(p,x,idx,y)[1]
    for param,g in zip(p,grad):
        for j in np.ndindex(param.shape):
            old = param[j]
            param[j] = old + 1e-5
            hi = r.forward(p,x,idx,y)[0]
            param[j] = old - 1e-5
            lo = r.forward(p,x,idx,y)[0]
            param[j] = old
            assert abs((hi-lo)/2e-5 - g[j]) < 1e-8


def test_padding_and_history():
    p = r.init(2)
    x = np.arange(10).reshape(5,2)
    prev = np.array([-1,-1,0,1,2])
    ix = r.windows(prev,np.array([2,3]),4)
    assert ix.tolist() == [[-1,-1],[-1,-1],[0,1],[2,3]]
    np.testing.assert_array_equal(r.forward(p,x,ix),r.forward(p,x,ix[2:]))
    score = r.forward(p,x,ix)[0]
    x[[1,3,4]] = 500
    assert score == r.forward(p,x,ix)[0]


def test_learning_reproducible():
    x = np.ones((16,2))
    y = np.zeros(16)
    prev = np.full(16,-1)
    rows = np.arange(16)
    p,q = r.init(2),r.init(2)
    before = r.predict(p,x,prev,rows,4)
    for weights in (p,q):
        r.epoch(weights,x,prev,y,rows,4,4)
    assert np.all(r.predict(p,x,prev,rows,4) < before)
    for a,b in zip(p,q):
        np.testing.assert_array_equal(a,b)
