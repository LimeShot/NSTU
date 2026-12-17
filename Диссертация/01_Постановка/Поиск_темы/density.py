"""Compare matched draws, real and within-pool density, on CABSAR train."""
from functools import lru_cache
import json
from multiprocessing import Pool
from pathlib import Path
import sys

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))
import pandas as pd
import numpy as np
from sklearn.preprocessing import normalize
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.svm import LinearSVC
from threadpoolctl import threadpool_limits
from scipy.stats import spearmanr
from forecast_data import Fast, design, metric, CACHE, data
from neural_pilot import DATA


def tenth(points, ref, same=False):
    rows = []
    for start in range(0, len(points), 500):
        sims = points[start:start+500] @ ref.T
        if same:
            i = np.arange(len(sims))
            sims[i, start+i] = -np.inf
        rows.append(np.partition(sims, -10, axis=1)[:, -10])
    return np.concatenate(rows)


@lru_cache(maxsize=1)
def dataset():
    _, y, group, source = data()
    emb = np.load(CACHE / "emb.npy", mmap_mode="r")
    real = np.flatnonzero(source == 0)
    unique = ~pd.Series(group).duplicated(keep=False).to_numpy()
    pools = {}
    for p, path in enumerate(sorted(DATA.glob("synthetic*aspect*.json")), 1):
        entries = [json.loads(t) for t in path.read_text().splitlines()]
        idx = np.flatnonzero(source == p)
        assert [(" ".join(i["text"].lower().split())) for i in entries] == group[idx].tolist()
        meta = pd.DataFrame([dict(length=len(o["text"].split()), ner=o["aspect"]["ner"],
                                  source=o.get("source") or "unknown") for o in entries])
        meta["label"] = y[idx]
        meta = meta.loc[unique[idx]].reset_index(drop=True)
        idx = idx[unique[idx]]
        x = normalize(emb[idx] - emb[idx].mean(0))
        within = tenth(x, x, True)
        keys = {}
        for name, cols in (("len", ["length"]), ("meta", ["ner", "source"]),
                           ("both", ["length", "ner", "source"])):
            keys[name] = meta.groupby(["label"] + cols).ngroup().to_numpy()
        pools[p] = idx, meta, keys, within
    return y, group, real, emb, pools


def matched(order, target, key):
    # For every stratum draw as many candidates as were in the target arm.
    counts = np.bincount(key[target], minlength=int(key.max())+1)
    grouped = order[np.argsort(key[order], kind="stable")]
    k = key[grouped]
    starts = np.maximum.accumulate(np.where(np.r_[True, k[1:] != k[:-1]], np.arange(len(k)), 0))
    result = grouped[np.arange(len(k))-starts < counts[k]]
    assert np.array_equal(np.bincount(key[result], minlength=len(counts)), counts)
    return result


def run(j):
    with threadpool_limits(limits=1):
        return compare(j)


def compare(j):
    y, group, real, emb, pools = dataset()
    split = StratifiedGroupKFold(5, shuffle=True, random_state=518841 + j//5)
    tr, va = list(split.split(real, y[real], group[real]))[j % 5]
    train, val = real[tr], real[va]
    assert not set(group[train]) & set(group[val])
    rng = np.random.default_rng(550178 + j)
    order = [rng.permutation(train[y[train] == c]) for c in range(3)]
    rows = []
    for n in (150, 600):
        ids = np.concatenate([q[:n//3] for q in order])
        x = normalize(emb - emb[ids].mean(0))
        d = design(x)
        root = Fast(d, y, ids, val)
        def score(new):
            w = root.extend(new) if len(new) else root.w
            idx = np.concatenate([ids, new])
            model = LinearSVC(dual=True, C=1, random_state=42, max_iter=3000).fit(x[idx], y[idx])
            return np.array([metric(y[val], (d[val] @ w).argmax(1)), metric(y[val], model.predict(x[val]))])
        base = score(np.empty(0, int))
        for p, (pool, meta, keys, within) in pools.items():
            density = tenth(x[pool], x[ids])
            seq = np.random.default_rng(936611 + 10*j + p).permutation(len(pool))
            other = np.random.default_rng(392481 + 10*j + p).permutation(len(pool))
            def choose(mask):
                q = seq[mask[seq]]
                return np.concatenate([q[y[pool[q]] == c][:150] for c in range(3)])
            sparse = choose(density < np.median(density))
            options = {"random": choose(np.ones(len(pool), bool)), "real": sparse,
                       "within": choose(within < np.median(within))}
            options.update({name: matched(other, sparse, key) for name, key in keys.items()})
            r_len = spearmanr(density, meta.length).statistic
            r_self = spearmanr(density, within).statistic
            for name, raw in options.items():
                sub = np.sort(raw)
                assert len(np.unique(sub)) == 450 and np.all(np.bincount(y[pool[sub]]) == 150)
                a, b = score(pool[sub]) - base
                rows.append(dict(draw=j, size=n, pool=p, arm=name, ridge=a, svm=b,
                                 words=meta.length.iloc[sub].mean(), density=density[sub].mean(),
                                 shared=len(np.intersect1d(sub, sparse)), rho_len=r_len, rho_pool=r_self))
    return rows


if __name__ == "__main__":
    if "--summary" in sys.argv:
        df = pd.read_csv(OUT / "density.csv")
    else:
        with Pool(4) as workers:
            df = pd.DataFrame(sum(workers.map(run, range(20)), []))
        df.to_csv(OUT / "density.csv", index=False)
    for size, q in df.groupby("size"):
        print(size, q.groupby("arm")[["ridge", "svm", "words", "density", "shared"]].mean().round(4))
        print(q.groupby("pool")[["rho_len", "rho_pool"]].mean().round(3))
        for clf in ("ridge", "svm"):
            z = q.pivot(index=["draw", "pool"], columns="arm", values=clf)
            for other in ("random", "both", "within"):
                diff = z.real - z[other]
                print(clf, "real -", other, round(diff.mean(), 4), "wins", int((diff>0).sum()),
                      "by pool", diff.groupby(level=1).mean().round(3).tolist())
