"""Measure equal-budget, one-step alternatives on train CABSAR only."""
from functools import lru_cache
from itertools import product
from multiprocessing import Pool
from pathlib import Path
import sys

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import normalize
from sklearn.svm import LinearSVC
from threadpoolctl import threadpool_limits
from forecast_data import CACHE, Fast, data, design, metric, desc, names, batch_features


@lru_cache(maxsize=1)
def dataset():
    _, y, group, source = data()
    real = np.flatnonzero(source == 0)
    split = StratifiedGroupKFold(2, shuffle=True, random_state=815093)
    halves = [real[v] for _, v in split.split(real, y[real], group[real])]
    unique = ~pd.Series(group).duplicated(keep=False).to_numpy()
    pools = [np.flatnonzero(unique & (source == p)) for p in range(1, 5)]
    assert not set(group[halves[0]]) & set(group[halves[1]])
    assert len(np.unique(group[np.concatenate(pools)])) == sum(map(len, pools))
    emb = np.load(CACHE / "emb.npy", mmap_mode="r")
    assert len(emb) == len(y) and np.isfinite(emb).all()
    return y, group, halves, pools, emb


def geometry(x, y, group, base, points):
    sim = x[points] @ x[base].T
    if base is points:
        sim[group[points, None] == group[base]] = -np.inf
    nearest = np.argpartition(-sim, 9, axis=1)[:, :10]
    density = np.take_along_axis(sim, nearest, axis=1).min(1)
    freq = np.stack([(y[base][nearest] == c).mean(1) for c in range(3)], axis=1)
    return density, 1 - (freq ** 2).sum(1), freq[np.arange(len(points)), y[points]]


def masks(geom, thresholds):
    d, m, _ = geom
    sparse = d < thresholds[0]
    low = m <= thresholds[1]
    return dict(zip(names + ["random", "sparse"],
                    [sparse & low, sparse & ~low, ~sparse & low, ~sparse & ~low,
                     np.ones(len(d), bool), sparse]))


def run(job):
    with threadpool_limits(limits=1):
        return measure(*job)


def measure(half, draw, size):
    y, group, halves, pools, emb = dataset()
    train = halves[half]
    rng = np.random.default_rng(921400 + 100 * half + draw)
    base = np.concatenate([rng.permutation(train[y[train] == c])[:size // 3] for c in range(3)])
    val = train[~np.isin(group[train], group[base])]
    assert len(base) == size and len(val) > 1000 and not set(group[val]) & set(group[base])
    x = normalize(emb - emb[base].mean(0))
    d = design(x)
    root = Fast(d, y, base, val)
    ref = geometry(x, y, group, base, base)
    thresholds = tuple(np.median(t) for t in ref[:2])
    refcols = "r_density r_d_sd r_mix r_m_sd r_support r_div r_mass".split()
    syncols = "density d_sd mix m_sd support div near other margin_sd cover win shift logit2".split()
    info = {}
    for arm, mask in masks(ref, thresholds).items():
        assert mask.any()
        values = desc(x, y, base[mask], *(t[mask] for t in ref)) + [mask.mean()]
        info[arm] = dict(zip(refcols, values, strict=True))

    def score(w, idx):
        pred = (d[val] @ w).argmax(1)
        svm = LinearSVC(dual=True, C=1, max_iter=3000, random_state=42).fit(x[idx], y[idx])
        return np.array([metric(y[val], pred), metric(y[val], svm.predict(x[val]))])

    initial = score(root.w, base)
    rows = []
    for p, pool in enumerate(pools, start=1):
        geom = geometry(x, y, group, base, pool)
        z = y[pool]
        # Reserve 300 history examples before drawing any next batch. Keep
        # the same six candidate batches at all three history lengths.
        order = [rng.permutation(np.flatnonzero(z == c)) for c in range(3)]
        prior = np.stack([q[:100] for q in order], axis=1).ravel()
        options = {}
        for arm, mask in masks(geom, thresholds).items():
            groups = []
            for q in order:
                available = q[100:]
                pick = available[mask[available]]
                groups.append(np.r_[pick, available[~mask[available]]][:50])
            sub = np.concatenate(groups)
            assert len(np.unique(np.r_[prior, sub])) == 450
            assert np.all(np.bincount(z[sub]) == 50)
            features = batch_features(x, y, base, pool, geom, sub, root.w[:-1])
            options[arm] = pool[sub], int((~mask[sub]).sum()), dict(zip(syncols, features, strict=True))

        for n in (0, 150, 300):
            ids = np.r_[base, pool[prior[:n]]]
            model = Fast(d, y, ids, val) if n else root
            start = score(model.w, ids) if n else initial
            for arm, (new, fallback, props) in options.items():
                w = model.extend(new)
                if draw == 0 and p == 1 and arm == "sparse_high":
                    assert np.allclose(Fast(d, y, np.r_[ids, new], val).w, w, atol=1e-8)
                gain = score(w, np.r_[ids, new]) - start
                logits = d[new] @ model.w
                own = logits[np.arange(len(new)), y[new]]
                other = np.where(np.arange(3) == y[new, None], -np.inf, logits).max(1)
                rows.append(dict(half=half, draw=draw, size=size, pool=p, n=n, arm=arm,
                                 n_val=len(val), fallback=fallback, start=start[0], start_svm=start[1],
                                 gain=gain[0], gain_svm=gain[1], **info[arm], **props,
                                 agreement=np.mean(own > other), margin=np.mean(own - other),
                                 error=np.mean(np.sum((logits - np.eye(3)[y[new]]) ** 2, axis=1))))
    return rows


if __name__ == "__main__":
    jobs = list(product(range(2), range(24), (150, 600)))
    rows = []
    with Pool(4) as workers:
        for i, result in enumerate(workers.imap(run, jobs), start=1):
            rows.extend(result)
            if i % 8 == 0:
                print(i, "of", len(jobs), flush=True)
    df = pd.DataFrame(rows)
    assert len(df) == 6912 and df.notna().all().all()
    print(df.groupby(["size", "arm"]).fallback.agg(["sum", "max"]))
    df.to_csv(OUT / "portions.csv", index=False)
