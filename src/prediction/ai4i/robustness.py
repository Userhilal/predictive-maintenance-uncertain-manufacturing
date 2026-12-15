"""Task E. Physical measurement scenarios and paired diagnostics."""
import json
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.metrics import average_precision_score

from . import explainability as x
from .calibrate_random_forest import PRECISION, positive_scores
from .uncertainty import diagnostics, ranks, ratio, THRESHOLD

CD = x.cm.OUTPUT_ROOT / "task_cd_20261215T032822751186Z"
DIGEST = "d82940eba031da2b92512cd941249a52cedbdf386c06bea2d2318cc1fea9373e"
BOUNDARY = 0.15076093003084715
CAPACITY = 149
FLOOR = 1e-4
FAMILIES = ["Speed", "Torque", "Wear", "Air", "Process", "Common", "Reciprocal"]
SCALES = np.array([[.1, .1, .01, .01, 1], [.5, .5, .02, .02, 5], [1, 1, .05, .05, 10]])
NUM = x.NAMES[3:]
INDICATORS = ["entropy", "dispersion", "distance"]


def verify_cd():
    if x.sha256_file(CD / "provenance.json") != DIGEST:
        raise ValueError("C/D provenance mismatch")
    m = json.loads((CD / "provenance.json").read_bytes())
    if m["candidate"] != x.MODEL or m["task_b_manifest"] != x.MANIFEST:
        raise ValueError("Candidate identity")
    for root, key in [(CD, "output_sha256"), (x.PROJECT_ROOT, "code_sha256")]:
        for name, digest in m[key].items():
            if x.sha256_file(root / name) != digest:
                raise ValueError("Changed C/D input " + name)
    return m


def aligned(frame, cases):
    if (not frame.index.is_unique or not cases.index.is_unique
            or set(frame.index) != set(cases.index)):
        raise ValueError("UDI mismatch")
    paired = frame.loc[cases.index]
    if not np.array_equal(paired.actual_failure, cases.actual_failure):
        raise ValueError("Label mismatch")
    return paired


def inputs():
    verify_cd()
    m = x.check_inputs()
    bundle, X, cases, errors = x.inputs()
    original = aligned(pd.read_csv(CD / "validation.csv", index_col="source_udi"), cases)
    selected = pd.read_csv(CD / "selected.csv", index_col="source_udi")
    if (not selected.index.is_unique or len(selected) != 28
            or set(selected.index) != set(x.select(cases))):
        raise ValueError("C/D selection")
    for col in ["raw", "sigmoid", *INDICATORS]:
        errors[col+"_cd"] = x.cm.compare(original[col], cases[col])
    cases["top_fp"] = cases.index.isin(selected.index[selected.selection.eq("fp")])
    cut = np.abs(cases.sigmoid.to_numpy() - THRESHOLD)
    if not np.array_equal(cut <= BOUNDARY, cases.pending_10) or cases.pending_10.sum() != CAPACITY:
        raise ValueError("Review boundary")
    contract = m["contract"]["numeric_fitted_original_train_only"]
    return bundle, X.set_axis(cases.index), cases, original, selected.index, contract, errors


def scenarios():
    for family in FAMILIES:
        for level in (1, 2, 3):
            for sign in (-1, 1):
                yield family, level, sign
    yield "Jitter", 2, 0


def perturb(cases, family, level, sign):
    physical = cases[x.PHYSICAL].to_numpy(dtype=float, copy=True)
    if not np.isfinite(physical).all() or not cases.index.is_unique:
        raise ValueError("Invalid measurement or identity")
    if family == "Zero":
        return physical
    if (family, level, sign) not in scenarios():
        raise ValueError("Unknown scenario")
    scale = SCALES[level-1]
    if family == "Jitter":
        delta = np.empty_like(physical)
        delta[np.argsort(cases.index.to_numpy())] = np.random.default_rng(42).uniform(
            -1, 1, physical.shape) * scale
        physical[:, [0, 1, 4]] += delta[:, [0, 1, 4]]
        physical[:, 2:4] *= 1 + delta[:, 2:4]
    elif family == "Common":
        physical[:, :2] += sign * scale[:2]
    elif family == "Reciprocal":
        factor = 1 + sign * scale[2]
        physical[:, 2] *= factor
        physical[:, 3] /= factor
    else:
        j = NUM.index(family)
        if j in (2, 3):
            physical[:, j] *= 1 + sign*scale[j]
        else:
            physical[:, j] += sign*scale[j]
    for j, name in enumerate(x.FEATURE_COLUMNS[3:]):
        physical[:, j] = np.round(physical[:, j], PRECISION[name])
    return physical


def transform(X, physical, contract):
    if (tuple(X.columns) != x.FEATURE_COLUMNS or physical.shape != (len(X), 5)
            or not np.isfinite(physical).all()):
        raise ValueError("Measurement contract")
    types = X.iloc[:, :3].to_numpy()
    if not np.isin(types, [0, 1]).all() or not (types.sum(axis=1) == 1).all():
        raise ValueError("Invalid one-hot type")
    reason = np.select([physical[:, 4] < 0, (physical[:, :2] <= 0).any(axis=1),
                        (physical[:, 2:4] <= 0).any(axis=1)],
                       ["negative_wear", "kelvin", "nonpositive_load"], default="")
    valid = reason == ""
    result = X.loc[valid].copy()
    outside = pd.DataFrame(index=result.index)
    for j, key in enumerate(x.PHYSICAL):
        s = contract[key]
        v = physical[valid, j]
        result[s["derived_feature_name"]] = (v - s["train_only_mean"]) / s["train_only_population_std"]
        outside[NUM[j]] = (v < s["train_only_min_observed"]) | (v > s["train_only_max_observed"])
    outside["any"] = outside.any(axis=1)
    gap = np.round(physical[valid, 1] - physical[valid, 0], 1)
    outside["gap"] = (gap < 7.6) | (gap > 12.1)
    return result, outside, pd.Series(reason[~valid], index=X.index[~valid], name="reason")


def predict(bundle, X):
    model = bundle["model"]
    raw = positive_scores(model, X)
    a = X.to_numpy()
    trees = np.stack([positive_scores(tree, a) for tree in model.estimators_])
    x.cm.compare(raw, trees.mean(axis=0))
    s = bundle["sources"]["sigmoid"]
    p = expit(raw*s["coef"] + s["intercept"])
    return pd.DataFrame(dict(raw=raw, sigmoid=p, **diagnostics(p, trees)), index=X.index)


def metrics(y, p):
    p = x.cm.probability(p)
    if np.shape(y) != p.shape or not np.isin(y, [0, 1]).all():
        raise ValueError("Targets")
    a = p >= THRESHOLD
    tn, fp, fn, tp = np.bincount(2*np.asarray(y, int)+a, minlength=4).tolist()
    return dict(tn=tn, fp=fp, fn=fn, tp=tp, precision=ratio(tp, tp+fp),
                recall=ratio(tp, tp+fn), f2=ratio(5*tp, 5*tp+4*fn+fp),
                ap=float(average_precision_score(y, p)) if tp+fn else None,
                brier=float(np.mean((p-y)**2)))


def changes(old, new):
    a, b = old >= THRESHOLD, new >= THRESHOLD
    return dict(up=int((~a & b).sum()), down=int((a & ~b).sum()),
                flips=int((a != b).sum()), rate=float((a != b).mean()))


def overlap(before, after):
    return dict(intersection=len(before & after), union=len(before | after),
                entered=len(after-before), exited=len(before-after),
                jaccard=ratio(len(before & after), len(before | after)))


def summary(diff):
    a = np.abs(diff)
    return dict(mean=float(a.mean()), median=float(np.median(a)),
                p95=float(np.quantile(a, .95)), maximum=float(a.max()))


def compare(cases, pred, full):
    if not cases.index.equals(pred.index):
        raise ValueError("Unpaired scores")
    y = cases.actual_failure.to_numpy()
    a, b = cases.sigmoid.to_numpy(), pred.sigmoid.to_numpy()
    before, after = metrics(y, a), metrics(y, b)
    out = dict(n=len(y), failures=int(y.sum()), **changes(a, b))
    for k in before:
        out["base_"+k], out[k] = before[k], after[k]
        out["delta_"+k] = None if None in (before[k], after[k]) else after[k]-before[k]
    for k in ["raw", "sigmoid", *INDICATORS]:
        out.update({k+"_"+q: v for q, v in summary(pred[k]-cases[k]).items()})
    reviews = []
    for k in INDICATORS:
        # Compress archived Task B ranks to the same eligible identities.
        prev = cases["rank_"+k].rank(method="first").to_numpy(dtype=int)
        nxt = ranks(cases.index, pred[k], ascending=k == "distance")
        pred["rank_"+k] = nxt
        out[k+"_rank_mae"] = float(np.abs(prev-nxt).mean())
        out[k+"_rank_jaccard"] = overlap(set(prev[prev <= CAPACITY]),
                                          set(prev[nxt <= CAPACITY]))["jaccard"]
    fn, fp = cases.cell.eq("fn").to_numpy(), cases.top_fp.to_numpy()
    out.update(initial_fn=int(fn.sum()), initial_fp5=int(fp.sum()),
               fn_to_alert=int((fn & (b >= THRESHOLD)).sum()),
               fp5_to_normal=int((fp & (b < THRESHOLD)).sum()))
    for policy, old, new in [
        ("batch", prev <= CAPACITY, nxt <= CAPACITY),
        ("fixed", abs(a-THRESHOLD) <= BOUNDARY, abs(b-THRESHOLD) <= BOUNDARY),
    ]:
        pred[policy] = new
        original, current = set(cases.index[old]), set(cases.index[new])
        r = dict(policy=policy, n=len(y), original=len(original), pending=len(current),
                 **overlap(original, current),
                 **{"full_"+k: v for k, v in overlap(full, current).items()},
                 fn_in_review=int((fn & new).sum()), fp5_in_review=int((fp & new).sum()),
                 pending_failures=int(y[new].sum()), pending_normals=int((1-y[new]).sum()))
        for prefix, mask, scores in [("base_", old, a), ("", new, b)]:
            auto = metrics(y[~mask], scores[~mask])
            for key in ("tn", "fp", "fn", "tp"):
                r[prefix+"auto_"+key] = auto[key]
        reviews.append(r)
    return out, reviews


def shap_diff(old, new):
    if (old.shape != new.shape or old.ndim != 2 or old.shape[1] != 8
            or not np.isfinite([old, new]).all()):
        raise ValueError("Invalid attributions")
    a, b = [np.argsort(-np.abs(m), axis=1, kind="stable")[:, :3] for m in (old, new)]
    flip = old*new < 0
    near = np.minimum(abs(old), abs(new)) <= FLOOR
    delta = new-old
    return dict(l1=abs(delta).sum(axis=1), signed=delta.sum(axis=1),
                reversals=(flip & ~near).sum(axis=1), near_reversals=(flip & near).sum(axis=1),
                dominant=a[:, 0] == b[:, 0], exact=(a == b).all(axis=1),
                same_set=(np.sort(a) == np.sort(b)).all(axis=1),
                overlap=[len(set(i) & set(j))/3 for i, j in zip(a, b)],
                **{"delta_"+k: delta[:, j] for j, k in enumerate(x.NAMES)},
                **{"absolute_"+k: abs(delta[:, j]) for j, k in enumerate(x.NAMES)})
