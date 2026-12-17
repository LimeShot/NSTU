"""Change both validation texts and synthetic texts. Never opens the test set."""
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path
import sys

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits
from forecast_data import CACHE, Fast, data, design, metric


@lru_cache(maxsize=1)
def dataset():
    _, y, group, source = data()
    emb = np.load(CACHE / "emb.npy", mmap_mode="r")
    assert len(emb) == len(y) and np.isfinite(emb).all()
    unique = ~pd.Series(group).duplicated(keep=False).to_numpy()
    return y, group, source, emb, unique


def run(job):
    with threadpool_limits(limits=1):
        return experiment(*job)


def experiment(draw, size):
    y, group, source, emb, unique = dataset()
    real = np.flatnonzero(source == 0)
    rng = np.random.default_rng(814513 + draw)
    train = np.concatenate([rng.permutation(real[y[real] == c])[:size // 3] for c in range(3)])
    rest = real[~np.isin(group[real], group[train])]
    split = StratifiedGroupKFold(2, shuffle=True, random_state=91131 + draw)
    a, b = [rest[v] for _, v in split.split(rest, y[rest], group[rest])]
    assert len(train) == size and not set(group[a]) & set(group[b])
    assert not set(group[rest]) & set(group[train])
    x = normalize(emb - emb[train].mean(0))
    km = KMeans(n_clusters=6, n_init=5, random_state=213).fit(x[train])
    region = (x @ normalize(km.cluster_centers_).T).argmax(1)
    sim = x[train] @ x[train].T
    sim[group[train, None] == group[train]] = -np.inf
    density = np.partition(sim, -10, axis=1)[:, -10]
    d = design(x)
    root = Fast(d, y, train, rest)
    inner = StratifiedGroupKFold(3, shuffle=True, random_state=33117 + draw)
    cv = [(Fast(d, y, train[t], train[v]), train[v])
          for t, v in inner.split(train, y[train], group[train])]

    def score(w, val):
        return metric(y[val], (d[val] @ w).argmax(1))

    def both(w):
        return np.array([score(w, a), score(w, b)])

    def crossval(sub):
        return np.mean([score(model.extend(sub), valid) for model, valid in cv])

    base = both(root.w)
    rows, plans, shared = [], [], []
    for p in range(1, 5):
        pool = np.flatnonzero((source == p) & unique)
        regions, sequences = [], []
        for r in range(6):
            ids = pool[region[pool] == r]
            bins = [rng.permutation(ids[y[ids] == c]) for c in range(3)]
            if min(map(len, bins)) >= 40 and np.any(region[train] == r):
                regions.append(r)
                sequences.append(np.stack([z[:40] for z in bins], axis=1).ravel())
        k = len(regions)
        if k < 2:
            continue
        seq = np.stack(sequences)
        assert len(np.unique(group[seq])) == seq.size
        key = dict(draw=draw, size=size, pool=p, k=k, n_a=len(a), n_b=len(b))
        sparse = np.argmin([density[region[train] == r].mean() for r in regions])
        effects = {}
        for side, start in enumerate([0, 60]):
            for n in (30, 60):
                effects[side, n] = np.stack([both(root.extend(z[start:start+n])) - base for z in seq])
        for i, r in enumerate(regions):
            record = dict(key, region=r)
            for side in range(2):
                for n in (30, 60):
                    for val in range(2):
                        record[f"s{side}_v{val}_{n}"] = effects[side, n][i, val]
            rows.append(record)

        # Each policy receives exactly 30*k+60 synthetic pairs. Both halves
        # remain disjoint. Only the diagnostic 'extra_labels' can read a.
        pilot = seq[:, :30]
        extra = seq[:, 60:]
        first = pilot.ravel()
        current = Fast(d, y, np.r_[train, first], b)
        cv_scores = np.array([crossval(z) for z in pilot])
        priority = effects[0, 30][:, 0].argmax()
        scores = np.array([score(current.extend(z), b) for z in extra])
        # Spread the last 20 per class as evenly as divisibility permits.
        counts = np.full(k, 20 // k)
        counts[rng.permutation(k)[:20 % k]] += 1
        spread = np.concatenate([z[:3*c] for c, z in zip(counts, extra)])
        per_class = 10 * k + 20
        random = np.concatenate([rng.permutation(pool[y[pool] == c])[:per_class] for c in range(3)])
        for sub in (random, np.r_[first, spread], *(np.r_[first, z] for z in extra)):
            assert len(np.unique(sub)) == len(sub) == 3 * per_class
            assert np.all(np.bincount(y[sub]) == per_class)
        plans.append(dict(key, base=base[1], uniform=score(current.extend(spread), b),
                          random=score(root.extend(random), b), by_cv=scores[cv_scores.argmax()],
                          extra_labels=scores[priority], sparse=scores[sparse],
                          random_region=scores.mean(), pilot_only=score(current.w, b)))

        # Follow-up diagnostic. Keep one common history for ALL competing
        # directions. Reuse exactly the same two independent sets of 30
        # candidates in the comparisons before and after that history.
        proposals = (seq[:, 30:60], seq[:, 60:90])
        even = np.full(k, 10 // k)
        even[np.random.default_rng(954030 + 10 * draw + p).permutation(k)[:10 % k]] += 1
        distributed = np.concatenate([z[:3*c] for z, c in zip(proposals[1], even)])
        assert len(distributed) == 30 and np.all(np.bincount(y[distributed]) == 10)
        for history, model in ((0, root), (len(first), current)):
            before = both(model.w)
            more = [np.stack([both(model.extend(z)) - before for z in sub]) for sub in proposals]
            even_gain = score(model.extend(distributed), b) - before[1]
            for i, r in enumerate(regions):
                shared.append(dict(key, region=r, history=history, pilot=effects[0, 30][i, 0],
                                   probe_a=more[0][i, 0], probe_b=more[1][i, 1],
                                   spread=even_gain))
    return rows, plans, shared


def summary(rows, plans, shared):
    for size, data_for_size in rows.groupby("size"):
        print("Real pairs", size, "region entries", len(data_for_size))
        for name, end, start in (("first", 30, None), ("next", 60, 30), ("total", 60, None)):
            def effect(s, v):
                return (data_for_size[f"s{s}_v{v}_{end}"] -
                        (data_for_size[f"s{s}_v{v}_{start}"] if start else 0))
            gains = pd.DataFrame({f"s{s}v{v}": effect(s, v) for s in (0, 1) for v in (0, 1)})
            group = [data_for_size.draw, data_for_size.pool]
            z = gains - gains.groupby(group).transform("mean")
            same = np.corrcoef(np.r_[z.s0v0, z.s0v1], np.r_[z.s1v0, z.s1v1])[0, 1]
            cross = np.corrcoef(np.r_[z.s0v0, z.s0v1], np.r_[z.s1v1, z.s1v0])[0, 1]
            idx = gains.s0v0.groupby(group).idxmax()
            print(name, "same validation / changed / advantage of A's choice on B",
                  np.round([same, cross, z.loc[idx, "s1v1"].mean()], 4))
        part = plans.loc[plans["size"] == size]
        print(len(part), "plans, average extra labels", round(part.n_a.mean(), 1))
        for label in ("random", "by_cv", "extra_labels", "sparse", "random_region", "pilot_only"):
            diff = part[label] - part.uniform
            print(label, "vs uniform", round(diff.mean(), 4), "wins", int((diff > 0).sum()),
                  "by pool", diff.groupby(part.pool).mean().round(3).tolist())
        for prior, df in shared.loc[shared["size"] == size].groupby(shared.history > 0):
            grp = df.groupby(["draw", "pool"])
            cols = ["probe_a", "probe_b"]
            z = df[cols] - grp[cols].transform("mean")
            print("Common pilot already included", prior, "r", round(z.probe_a.corr(z.probe_b), 4),
                  "by pool", [round(float(p.probe_a.corr(p.probe_b)), 3) for _, p in z.groupby(df.pool)],
                  "median within-task SD", round(grp.probe_b.std().median(), 4))
            for source in ("probe_a", "pilot"):
                best = grp[source].idxmax()
                benefit = df.loc[best, "probe_b"] - df.loc[best, "spread"]
                print(source, "vs random region / vs spread", round(z.loc[best, "probe_b"].mean(), 4),
                      round(benefit.mean(), 4), "by pool", benefit.groupby(df.pool).mean().round(3).tolist())


if __name__ == "__main__":
    if "--summary" in sys.argv:
        rows = pd.read_csv(OUT / "regions.csv")
        plans = pd.read_csv(OUT / "allocation.csv")
        shared = pd.read_csv(OUT / "shared.csv")
    else:
        with Pool(3) as workers:
            results = workers.map(run, [(j, n) for j in range(32) for n in (150, 600)])
        rows = pd.DataFrame([row for rs, _, _ in results for row in rs])
        plans = pd.DataFrame([row for _, ps, _ in results for row in ps])
        shared = pd.DataFrame([row for _, _, ts in results for row in ts])
        rows.to_csv(OUT / "regions.csv", index=False)
        plans.to_csv(OUT / "allocation.csv", index=False)
        shared.to_csv(OUT / "shared.csv", index=False)
    summary(rows, plans, shared)
