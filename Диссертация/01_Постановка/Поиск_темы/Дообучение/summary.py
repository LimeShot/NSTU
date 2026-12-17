"""Verify saved predictions and compute matched, conditional macro-F1 differences."""
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from sklearn.metrics import f1_score
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
SEEDS = {225: (1, 2, 3, 4, 42), 1500: (1, 2, 3)}
ARMS = ("base", "repeat", "random", "first", "direct")
COMPARISONS = (("first", "random"), ("first", "direct"), ("first", "base"),
               ("first", "repeat"), ("random", "base"), ("random", "repeat"),
               ("direct", "base"), ("direct", "repeat"), ("direct", "random"),
               ("repeat", "base"))


def load_runs(size, seeds):
    val = []
    for data in ("decision", "additional"):
        with np.load(HERE.parent/f"{data}_predictions.npz") as f:
            val.append((f["ids"], f["y"], f["group"]))
    pred, seconds, overlap = [], [], []
    for seed in seeds:
        collected, sets, durations = [], {}, []
        for arm in ARMS:
            with np.load(HERE/"runs"/f"{size}_{seed}_{arm}.npz") as r:
                assert r["size"] == size and r["seed"] == seed and r["arm"] == arm
                assert len(r["train"]) == size+(180 if arm != "base" else 0)
                assert int(r["steps"]) == 4*((len(r["train"])+31)//32)
                for j, (ids, y, _) in enumerate(val):
                    loc = r["split"] == j
                    assert np.array_equal(r["ids"][loc], ids) and np.array_equal(r["y"][loc], y)
                sets[arm] = r["train"]
                assert np.array_equal(sets["base"], sets[arm][:size])
                assert not set(r["ids"]) & set(sets[arm])
                collected.append(r["pred"])
                durations.append(float(r["seconds"]))
        assert set(sets["repeat"][size:]) <= set(sets["base"])
        overlap.append([int(np.count_nonzero(sets["first"][size:] == sets[a][size:])) for a in ("random", "direct")])
        pred.append(collected)
        seconds.append(durations)
    print("Matching selections of 180 (first vs random, first vs direct):", overlap)
    return val, np.array(pred), np.array(seconds)


def resample(labels, groups, predictions, rng):
    # Each resampled unit is the original text, keeping all its entities together.
    n = int(groups.max())+1
    c = labels[None, None, :].astype(np.int32)*3 + predictions
    columns = 9*np.arange(np.prod(c.shape[:2])).reshape((*c.shape[:2], 1)) + c
    panel = coo_matrix((np.ones(c.size, dtype="f"), (np.tile(groups, np.prod(c.shape[:2])), columns.ravel())),
                       shape=(n, 9*np.prod(c.shape[:2]))).tocsr()
    draws = []
    for _ in range(30):
        counts = np.asarray([np.bincount(ix, minlength=n) for ix in rng.integers(n, size=(100, n))], dtype="f")
        cm = (counts @ panel).reshape((100, *c.shape[:2], 3, 3))
        pct = 200*cm.diagonal(axis1=-2, axis2=-1)/(cm.sum(-1)+cm.sum(-2))
        draws.append(pct.mean(-1).mean(1))
    return np.concatenate(draws)


def summarize(size, seeds):
    val, pred, elapsed = load_runs(size, seeds)
    rows, diffs = [], []
    start = 0
    for j, (_, y, g) in enumerate(val):
        outputs = pred[..., start:start+len(y)]
        start += len(y)
        score = np.empty((len(seeds), len(ARMS)))
        for si, seed in enumerate(seeds):
            for ai, arm in enumerate(ARMS):
                by_label = 100*f1_score(y, outputs[si, ai], average=None, labels=[0, 1, 2])
                score[si, ai] = by_label.mean()
                rows.append(dict(size=size, seed=seed, validation=len(y), arm=arm,
                                 macro_f1=by_label.mean(), neutral=by_label[0],
                                 positive=by_label[1], negative=by_label[2],
                                 seconds=elapsed[si, ai]))
        bootstrap = resample(y, g, outputs, np.random.default_rng(907117+j))
        for a, b in COMPARISONS:
            i, k = ARMS.index(a), ARMS.index(b)
            d = score[:, i]-score[:, k]
            lo, hi = np.quantile(bootstrap[:, i]-bootstrap[:, k], [.025, .975])
            diffs.append(dict(size=size, validation=len(y), method=a, reference=b, n=len(seeds),
                              delta=d.mean(), wins=int((d>0).sum()), minimum=d.min(),
                              maximum=d.max(), low=lo, high=hi))
    return rows, diffs


def report(table, diff):
    print(table.groupby(["size", "validation", "arm"]).macro_f1.mean().unstack().reindex(columns=ARMS).round(3))
    print(diff[diff.method.isin(["first", "random"])].round(3).to_string(index=False))
    print("GPU training and evaluation, seconds:", round(table.seconds.sum()/2, 1))


def main():
    if "--summary" in sys.argv:
        return report(pd.read_csv(HERE/"scores.csv"), pd.read_csv(HERE/"deltas.csv"))
    rows, contrasts = [], []
    missing = 0
    for size, planned in SEEDS.items():
        seeds = []
        for seed in planned:
            paths = [HERE/"runs"/f"{size}_{seed}_{arm}.npz" for arm in ARMS]
            missing += sum(not p.exists() for p in paths)
            if all(p.exists() for p in paths):
                seeds.append(seed)
        if seeds:
            points, diffs = summarize(size, seeds)
            rows.extend(points)
            contrasts.extend(diffs)
    print("Pending", missing, "of 40")
    if rows:
        table, diff = pd.DataFrame(rows), pd.DataFrame(contrasts)
        if not missing:
            table.to_csv(HERE/"scores.csv", index=False)
            diff.to_csv(HERE/"deltas.csv", index=False)
        report(table, diff)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
