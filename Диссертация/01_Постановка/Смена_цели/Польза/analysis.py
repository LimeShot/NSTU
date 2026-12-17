"""Metrics and deterministic selection from validation. No training or network."""
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
MIX = ("uniform", "0+", "0-", "+-")
ARMS = MIX + ("different", "same", "single", "repeat")
MAIN = ("diff", "false_diff", "macro", "both", "same", "swap", "pos", "neg", "opp")
TOL_F1, TOL_FALSE = .5, 1.
N = 6


def read(path):
    with np.load(path, allow_pickle=False) as file:
        return {key: file[key] for key in file.files}


def dataset():
    m = read(RUNS/"design.npz")
    assert tuple(m["arms"]) == ARMS and len(m["seeds"]) == N
    assert np.array_equal(np.bincount(m["split"]), [1319,2628])
    y, p = m["y"], m["pairs"]
    assert np.all(m["split"][p[:, 0]] == m["split"][p[:, 1]])
    assert np.all(m["group"][p[:, 0]] == m["group"][p[:, 1]])
    assert len(np.unique(m["group"][p[:, 0]])) == len(p) == 444
    assert not set(m["group"][m["split"] == 0]) & set(m["group"][m["split"] == 1])
    a, b = np.sort(y[p], axis=1).T
    m["masks"] = dict(pos=(a==0)&(b==1), neg=(a==0)&(b==2), opp=(a==1)&(b==2),
                      diff=a!=b, same=a==b, both=np.ones(len(p),bool))
    for k, expected in enumerate(((33,23,4,60,90,150),(65,45,7,117,177,294))):
        assert tuple(sum(mask & (m["split"][p[:, 0]]==k)) for mask in m["masks"].values()) == expected
    return m


def load_runs(m, n=N):
    entries = []
    for rep in range(n):
        group = []
        for arm in ARMS:
            r = read(RUNS/f"{rep}_{arm}.npz")
            assert r["rep"] == rep and r["arm"] == arm and r["seed"] == m["seeds"][rep]
            assert r["steps"] == len(r["loss"]) == 60 and np.isfinite(r["loss"]).all()
            assert r["experiment"] == m["experiment"]
            assert r["logits"].shape == (len(m["ids"]), 3)
            assert all(r[key].shape == (len(m["pairs"]),) for key in
                       ("dist12","dist24","proj","proj_fixed_z","proj_fixed_w"))
            assert all(np.isfinite(v).all() for v in r.values() if v.dtype.kind=="f")
            if not group:
                assert np.allclose(r["proj"],r["proj_fixed_w"]) and np.allclose(r["proj"],r["proj_fixed_z"])
            group.append(r)
        assert len({str(t["head"]) for t in group}) == 1
        entries.append(group)
    assert len({str(t[0]["head"]) for t in entries}) == n
    return {name:np.array([[v[name] for v in group] for group in entries]) for name in
            ("logits","dist12","dist24","proj","proj_fixed_z","proj_fixed_w","seconds","loss")}


def macro(cm):
    """Macro-F1 in percent from (..., 3, 3) confusion matrices."""
    tp = np.diagonal(cm, axis1=-2, axis2=-1)
    return 200 * (tp / np.maximum(cm.sum(-1)+cm.sum(-2), 1)).mean(-1)


def metrics(m, r, k):
    mask = m["split"] == k
    paired = mask[m["pairs"][:, 0]]
    p, y = m["pairs"][paired], m["y"]
    masks = {key:a[paired] for key,a in m["masks"].items()}
    pred = r["logits"].argmax(-1)
    exact = (pred[..., p] == y[p]).all(-1)
    changed = pred[..., p[:,0]] != pred[..., p[:,1]]
    swapped = (pred[..., p] == y[p[:,::-1]]).all(-1)
    assert not (exact[..., masks["diff"]] & swapped[..., masks["diff"]]).any()
    assert not (exact[..., masks["same"]] & changed[..., masks["same"]]).any()
    values = {key:100*exact[...,ids].mean(-1) for key,ids in masks.items()}
    for key, flags, group in (("false_diff",changed,"same"),("swap",swapped,"diff"),
                              ("change",changed,"diff")):
        values[key] = 100*flags[...,masks[group]].mean(-1)
    cm = np.eye(9,dtype=int)[3*y[mask]+pred[...,mask]].sum(-2)
    values["macro"] = macro(cm.reshape(*cm.shape[:-1],3,3))
    for metric in ("dist12","dist24","proj","proj_fixed_w","proj_fixed_z"):
        a = r[metric][..., paired].astype(float)
        for group in ("diff","same","pos","neg","opp"):
            if group != "same" or metric.startswith("dist"):
                values[f"{metric}_{group}"] = a[...,masks[group]].mean(-1)
        if metric.startswith("dist"):
            values[f"auc_{metric}"] = np.array([[roc_auc_score(masks["diff"], vec)
                                                 for vec in block] for block in a])
    return values


def allowed(diff, false_diff, f1):
    """Last axis indexes four arms. The reference is always feasible."""
    ok = (false_diff <= false_diff[..., :1] + TOL_FALSE + 1e-10)
    ok &= (f1 >= f1[..., :1] - TOL_F1 - 1e-10)
    assert ok[..., 0].all()
    return ok, np.argmax(np.where(ok, np.round(diff, 10), -np.inf), axis=-1)


def pick(values):
    return allowed(*(values[key][..., :4] for key in ("diff","false_diff","macro")))


def select(val):
    good, chosen = pick(val)
    weak = np.where(val["pos"][:, 0] <= val["neg"][:, 0], 1, 2)
    policy = dict(chosen=chosen, weak=weak)
    if len(chosen) == N:
        series = {k:v.reshape(2, 3, -1).mean(1) for k,v in val.items()}
        _, decision = pick(series)
        policy["transfer"] = np.repeat(decision[::-1], 3)
    return good, policy


def choose_rows(val, n=N):
    good, policy = select(val)
    rows = []
    for rep in range(n):
        for j, arm in enumerate(MIX):
            rows.append(dict(rep=rep, series=rep//3, arm=arm,
                             **{k:val[k][rep,j] for k in ("diff","false_diff","macro","pos","neg")},
                             eligible=int(good[rep,j]),
                             **{k:int(v[rep]==j) for k,v in policy.items()}))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    # This first stage deliberately never calls the control metrics.
    m = dataset()
    r = load_runs(m)
    val = metrics(m, r, 0)
    df = choose_rows(val)
    df.to_csv(HERE/"selection.csv", index=False)
    print(df.round(3).to_string(index=False))
