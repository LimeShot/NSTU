"""Sensitivity to using only 75 or 150 two-target validation texts. See Малая_валидация.md."""
from analysis import HERE, N, MIX, allowed, dataset, load_runs, macro, metrics, select
from summary import lock
from threadpoolctl import threadpool_limits
import numpy as np
import pandas as pd


def tune_subset(m, r, weights):
    p = m["pairs"]
    p = p[m["split"][p[:,0]]==0]
    assert p.shape == (150,2) and weights.shape[1] == len(p)
    truth = m["y"][p]
    # Restrict to the four candidates before constructing validation statistics.
    pred = r["logits"][:, :4, p].argmax(-1)
    diff = truth[:,0] != truth[:,1]
    exact = (pred == truth).all(-1)
    changed = pred[...,0] != pred[...,1]
    def rate(mask, metric):
        w = weights[:,mask]
        assert w.sum(1).min() > 0
        return (100*(w / w.sum(1,keepdims=True)) @
                metric[...,mask].reshape(N*4,-1).T).reshape(-1,N,4)
    joint = rate(diff,exact)
    false = rate(~diff,changed)
    cells = np.eye(9,dtype=float)[3*truth+pred].sum(-2)
    cm = (weights @ cells.transpose(2,0,1,3).reshape(len(p), -1)).reshape(-1,N,4,3,3)
    score = macro(cm)
    return allowed(joint,false,score)[1]


def alternatives(m, r, chosen):
    rng = np.random.default_rng(1082255)
    draws = np.stack([rng.choice(150,75,replace=False) for _ in range(5000)])
    w = np.zeros((len(draws),150),float)
    np.put_along_axis(w, draws, 1, axis=1)
    assert np.all(w.sum(1)==75)
    return {150:tune_subset(m,r,w), 300:tune_subset(m,r,np.ones((1,150))),
            1319:chosen[None]}


def main():
    m = dataset()
    r = load_runs(m)
    _, policy = lock(m,r)
    choices = alternatives(m,r,policy["chosen"])
    ctrl = metrics(m,r,1)
    rows = []
    for size, pick in choices.items():
        stats = dict(validation_labels=size, draws=len(pick),
                     **{a:100*(pick==i).mean() for i,a in enumerate(MIX)},
                     agree_full=100*(pick==choices[1319]).mean())
        for key in ("diff","macro","false_diff","both","same"):
            delta = ctrl[key][np.arange(N), pick] - ctrl[key][:,0]
            vals = delta.mean(-1)
            lo,hi = np.quantile(vals,[.025,.975])
            stats[key] = vals.mean()
            stats[key+"_q025"] = lo
            stats[key+"_q975"] = hi
        rows.append(stats)
    out = pd.DataFrame(rows)
    out.to_csv(HERE/"budget.csv",index=False)
    print(out.round(3).to_string(index=False))


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
