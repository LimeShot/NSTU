"""Paired exploratory comparisons on saved, frozen CABSAR representations."""
import os
for env in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[env] = "1"

from pathlib import Path
import sys
import warnings

import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.preprocessing import normalize
from sklearn.svm import LinearSVC

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parents[1] / "05_Происхождение" / "Модель"))
from design import HERE, FOLDS, read
from probes import check

SEED = 144201
REAL = (150, 600, 1500)
ADDED = (150, 300, 450)
KEY = ["fold", "rep", "real", "pool", "added", "k"]


def f1(y, p):
    cm = np.bincount(y * 3 + p, minlength=9).reshape(3, 3)
    return 200 * np.mean(cm.diagonal() / (cm.sum(0) + cm.sum(1)))


def nearest(z, ref, ix):
    sim = z[ix] @ z[ref].T
    j = np.argpartition(-sim, 19, axis=1)[:, :20]
    order = np.argsort(-np.take_along_axis(sim, j, 1), axis=1)
    j = np.take_along_axis(j, order, 1)
    return np.take_along_axis(sim, j, 1), ref[j]


def matched_draw(sel, order, strata):
    # Match the joint histogram. Every target is itself eligible.
    counts = np.bincount(strata[sel], minlength=strata.max() + 1)
    ids = order[np.argsort(strata[order], kind="stable")]
    group = strata[ids]
    starts = np.maximum.accumulate(np.where(
        np.r_[True, group[1:] != group[:-1]], np.arange(len(ids)), 0))
    out = ids[np.arange(len(ids)) - starts < counts[group]]
    assert np.array_equal(np.sort(strata[out]), np.sort(strata[sel]))
    return out


def choices(pool, y, d, gini, seed):
    rng = np.random.default_rng(seed)
    mix_rng = np.random.default_rng(seed + 5000)
    rnd, sparse, dense, high, low = [], [], [], [], []
    for c in range(3):
        order = rng.permutation(pool[y[pool] == c])
        assert len(order) == 1500
        ranks = order[np.argsort(d[order], kind="stable")]
        rnd.append(order)
        sparse.append(order[np.isin(order, ranks[:750])])
        dense.append(order[np.isin(order, ranks[750:])])
        if gini is not None:
            for block in np.split(ranks[:750], 5):
                by_mix = block[np.lexsort((mix_rng.random(len(block)), gini[block]))]
                low.append(mix_rng.permutation(by_mix[:75]))
                high.append(mix_rng.permutation(by_mix[75:]))
    arms = {"random": rnd, "sparse": sparse, "dense": dense}
    if gini is not None:
        arms.update(low=low, high=high)
    return arms, rng.permutation(pool)


def run():
    warnings.simplefilter("error", ConvergenceWarning)
    emb = np.load(HERE / "cache" / (check() + ".npy")).astype("float32")
    rows = read()
    assert emb.shape == (len(rows), 1024) and np.isfinite(emb).all()
    y, src, folds = [np.array([r[k] for r in rows]) for k in ("y", "origin", "fold")]
    strata = pd.factorize(pd.Series([r["match"] for r in rows]))[0]
    result = []
    for f in range(FOLDS):
        val = np.flatnonzero((src == 0) & (folds == f))
        for rep in range(5):
            seq = SEED + f * 100 + rep * 10
            rng = np.random.default_rng(seq)
            train = [rng.permutation(np.flatnonzero((src == 0) & (folds != f) & (y == c)))
                     for c in range(3)]
            for n in REAL:
                ref = np.concatenate([t[:n//3] for t in train])
                assert len(ref) == n and not np.intersect1d(val, ref).size
                z = normalize(emb - emb[ref].mean(axis=0))
                vdist, _ = nearest(z, ref, val)
                parts = (val, *np.array_split(val[np.argsort(vdist[:, 9])], 2))
                def score(indices):
                    ids = np.sort(indices)
                    model = LinearSVC(dual=True, C=1, random_state=SEED, max_iter=5000)
                    model.fit(z[ids], y[ids])
                    return [f1(y[v], model.predict(z[v])) for v in parts]
                base = score(ref)
                for src_id, tag in [(1, "v3"), (2, "v2")]:
                    pool = np.flatnonzero(src == src_id)
                    sim, nn = nearest(z, ref, pool)
                    cnt = np.stack([(y[nn[:, :10]] == c).sum(1) for c in range(3)])
                    mix = np.zeros(len(y))
                    mix[pool] = 1 - (cnt**2).sum(0) / 100
                    for k in (10, 20):
                        d = np.zeros(len(y))
                        d[pool] = sim[:, k-1]
                        arms, control = choices(pool, y, d, mix if k == 10 else None,
                                                seq + src_id)
                        for m in ADDED:
                            picked = {a: np.concatenate([s[:m//len(lists)] for s in lists])
                                      for a, lists in arms.items()}
                            if k == 10:
                                picked["matched"] = matched_draw(picked["sparse"], control, strata)
                            for name, ix in picked.items():
                                assert len(np.unique(ix)) == m and (src[ix] == src_id).all()
                                assert np.array_equal(np.bincount(y[ix]), np.full(3, m//3))
                                metrics = score(np.r_[ref, ix])
                                result.append([f, rep, n, tag, m, k, name, *base, *metrics,
                                               d[ix].mean(), mix[ix].mean(),
                                               np.intersect1d(ix, picked["sparse"]).size / m])
            print("finished", f, rep, flush=True)
    df = pd.DataFrame(result, columns=KEY + [
        "arm", "base", "base_sparse", "base_dense", "macro", "val_sparse", "val_dense",
        "mean_similarity", "gini10", "shared_with_sparse"])
    assert len(df) == FOLDS * 5 * len(REAL) * 2 * len(ADDED) * 9
    df.to_csv(OUT / "scores.csv", index=False, float_format="%.8f")


def summarize():
    df = pd.read_csv(OUT / "scores.csv")
    out = []
    for k, subset in df.groupby("k"):
        t = subset.pivot(index=KEY, columns="arm", values="macro")
        t["base"] = subset.groupby(KEY).base.first()
        assert not t.isna().any().any()
        for a,b in [("sparse","random"), ("sparse","dense"), ("sparse","base"),
                    ("sparse","matched"), ("high","low")]:
            if b in t:
                t[f"{a}_minus_{b}"] = t[a] - t[b]
        for name in ["val_sparse", "val_dense"]:
            v = subset.pivot(index=KEY, columns="arm", values=name)
            t[name + "_diff"] = v["sparse"] - v["random"]
        out.append(t.reset_index())
    paired = pd.concat(out)
    folds = paired.groupby(["k", "real", "added", "pool", "fold"]).mean().drop(columns="rep")
    folds.to_csv(OUT / "folds.csv", float_format="%.5f")
    means = folds.groupby(["k", "real", "added"]).mean()
    means.to_csv(OUT / "summary.csv", float_format="%.5f")
    print(means.round(3).to_string())
    print(folds.loc[(10, slice(None), 450), "sparse_minus_random"].unstack("fold").round(3))


if __name__ == "__main__":
    if "--summary" not in sys.argv:
        run()
    summarize()
