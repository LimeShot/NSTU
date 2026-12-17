"""Vary only the supply of real negative texts, with nested samples and no threshold tuning."""
from selection import Dataset, REPS, ROOT, key
from adaptive import NEW_REPS
from diagnostics import detect
from metrics import stats
from probes import train
from sklearn.preprocessing import normalize
from itertools import product
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import numpy as np
import pandas as pd

LEVELS = (25, 50, 100, 200, 250)


def nested_arms(data, source, fold, rep, levels=LEVELS):
    seed = key(fold, rep)
    rng = np.random.default_rng(seed)
    neutral, positive, negative = [rng.permutation(data.indices(fold, 0, c)) for c in range(3)]
    const = np.r_[neutral[:400], positive[:400]]
    ref = np.r_[neutral[:400], data.indices(fold, source, 0)]
    pool = data.indices(fold, source, 2)
    center = data.x[ref].mean(axis=0)
    s = detect(normalize(data.x[ref]-center), normalize(data.x[pool]-center),
               (data.src[ref] == source).astype(int))
    for count in levels:
        base = np.r_[const, negative[:count]]
        missing = 400 - count
        draw = np.random.default_rng(seed + 71 * 2)
        draw.permutation(300)  # Synchronize with draw for the 100-real arm in selection.py.
        draw.permutation(pool)
        clones = np.tile(draw.permutation(negative[:count]), (missing + count-1)//count)[:missing]
        repeat = np.r_[base, draw.permutation(clones)]
        n = min(missing, (s <= 0).sum())
        policy = np.random.default_rng(seed + 77)
        slots = policy.permutation(np.arange(len(base), len(repeat)))[:n]
        selected = policy.permutation(pool[np.argsort(s)[:n]])
        random = policy.permutation(pool)[:n]
        arms = {}
        for arm, replace in (("adaptive", selected), ("same_n", random), ("repeat", None)):
            ids = repeat.copy()
            if replace is not None:
                ids[slots] = replace
            assert np.all(data.fold[ids] != fold) and np.bincount(data.y[ids]).tolist() == [400]*3
            arms[arm] = ids
        assert np.array_equal(data.src[arms["same_n"]], data.src[arms["adaptive"]])
        yield count, arms


def curve(task):
    source, fold, rep = task
    tests = data.tests(fold)
    rows = []
    for count, arms in nested_arms(data, source, fold, rep):
        for arm, ids in arms.items():
            x = data.x[ids]
            m = x.mean(axis=0)
            fit = train(normalize(x-m), data.y[ids])
            p = fit.predict_proba(normalize(data.x[tests]-m))
            rows.append(dict(source=source, fold=fold, rep=rep, arm=arm, count=count,
                             n_syn=np.count_nonzero(data.src[ids]), **stats(data, fold, tests, p)))
    return rows


if __name__ == "__main__":
    data = Dataset()
    jobs = list(product((1, 2), range(4), range(REPS, REPS+NEW_REPS)))
    with ProcessPoolExecutor(max_workers=3, mp_context=mp.get_context("fork")) as workers:
        frame = pd.DataFrame([r for result in workers.map(curve, jobs) for r in result])
    keys = ["source", "rep", "fold", "arm"]
    old = pd.read_csv(ROOT / "adaptive.csv").query('phase == "additional"').sort_values(keys)
    check = frame[frame["count"] == 100].sort_values(keys)
    assert np.allclose(old.macro, check.macro, atol=1e-6, rtol=0)
    assert np.array_equal(old.n_neg, check.n_syn)
    frame.to_csv(ROOT / "curve.csv", index=False, float_format="%.8f")
    means = frame.groupby(["source", "count", "arm"]).macro.mean().unstack()
    means["vs_random"] = means.adaptive - means.same_n
    means["vs_repeat"] = means.adaptive - means["repeat"]
    print(means.round(3).to_string())
