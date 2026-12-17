"""Secondary comparisons with same-budget sampling from each full candidate pool."""
import sys
from pathlib import Path
from functools import lru_cache
from multiprocessing import Pool

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from region_dose import KEY, setup, data, CACHE, StratifiedGroupKFold, normalize, features, allocate


@lru_cache(maxsize=1)
def dataset():
    _, y, group, source = data()
    real = np.flatnonzero(source == 0)
    split = StratifiedGroupKFold(2, shuffle=True, random_state=73819)
    halves = [real[v] for _, v in split.split(real, y[real], group[real])]
    allowed = ~pd.Series(group).duplicated(keep=False).to_numpy()
    return y, source, halves, allowed, np.load(CACHE / "emb.npy", mmap_mode="r")


def run(item):
    task, plans = item
    half, draw, size = task
    with threadpool_limits(limits=1):
        geom, pools, score, svm = setup(task)
        y, source, halves, allowed, emb = dataset()
        train = halves[half]
        rng = np.random.default_rng(74471 + half * 100 + draw)
        ids = np.concatenate([rng.permutation(train[y[train] == c])[:size // 3] for c in range(3)])
        x = normalize(emb - emb[ids].mean(0))
        d0, m0, _ = features(x, y, ids, ids, 10, True)
        rows = []
        for p, frame in plans.groupby("pool"):
            sets = pools[p]
            ix = sorted(sets)
            assert ",".join(map(str, ix)) == frame.regions.iloc[0]
            k = len(ix)
            # Reproduce the actual neural plan and scores before comparing.
            net = frame[frame.model == "net"].iloc[0]
            choice = np.fromstring(net.plan, dtype=int, sep=",")
            def portion(plan):
                return np.concatenate([sets[i][:n] for i, n in zip(ix, plan)])
            np.testing.assert_allclose(score(portion(choice)), net.ridge, atol=1e-6)
            # Nearest allocation to the relative mass of each eligible region,
            # on the very same discrete grid as the learned policies.
            mass = np.array([geom[i][0] for i in ix])
            target = k * mass / mass.sum()
            best = allocate(2 * target[:, None] * np.array([1, 2]) - np.array([1, 4]))
            selected = {"proportional": (portion(best), 0)}
            pool = np.flatnonzero(allowed & (source == p))
            d, m, _ = features(x, y, ids, pool, 10)
            sparse = d < np.median(d0)
            order = np.random.default_rng(809800 + half * 1000 + draw * 10 + p).permutation(len(pool))
            for name, mask in (("random", np.ones(len(d), bool)), ("sparse", sparse),
                               ("sparse_high", sparse & (m > np.median(m0)))):
                q = np.r_[order[mask[order]], order[~mask[order]]]
                sub = np.concatenate([q[y[pool[q]] == c][:10*k] for c in range(3)])
                selected[name] = (pool[sub], int((~mask[sub]).sum()))
            for name, (new, fallback) in selected.items():
                assert len(new) == len(np.unique(new)) == 30 * k
                assert np.all(np.bincount(y[new]) == 10 * k)
                rows.append([*task, p, name, len(new), fallback, score(new), svm(new)])
    return rows


if __name__ == "__main__":
    plans = pd.read_csv(OUT / "repeat_cluster_choices.csv")
    if "--summary" in sys.argv:
        controls = pd.read_csv(OUT / "controls.csv")
    else:
        with Pool(4) as workers:
            parts = workers.map(run, list(plans.groupby(KEY[:3])))
        controls = pd.DataFrame(sum(parts, []), columns=KEY + ["model", "budget", "fallback", "ridge", "svm"])
        controls.to_csv(OUT / "controls.csv", index=False)
    print("Fallback", controls.fallback.sum())
    combined = pd.concat([plans, controls], ignore_index=True)
    for (size, frame) in combined.groupby("size"):
        for clf in ("ridge", "svm"):
            x = frame.pivot(index=KEY, columns="model", values=clf)
            assert x.notna().all().all()
            print(size, clf, "neural minus controls", x.rsub(x.net, axis=0).mean().round(4).to_dict())
