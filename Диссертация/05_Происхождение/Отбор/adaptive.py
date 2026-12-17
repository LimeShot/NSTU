"""Supplementary experiment. How many synthetic examples pass a fixed detector threshold?"""
from selection import Dataset, REPS, ROOT, key
from diagnostics import detect
from metrics import stats
from probes import train
from sklearn.preprocessing import normalize
from itertools import product
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import numpy as np
import pandas as pd

NEW_REPS = 10


def adaptive_arms(data, fold, rep, source, scenario):
    original, _ = data.sample(fold, rep, source, scenario)
    base, repeat = original["real"], original["repeat"]
    ref = np.r_[base[data.y[base] == 0], data.indices(fold, source, 0)]
    assert not data.y[ref].any() and np.all(data.fold[ref] != fold)
    center = data.x[ref].mean(axis=0)
    z = normalize(data.x[ref] - center)
    arms = {"repeat": repeat, "adaptive": repeat.copy(), "same_n": repeat.copy()}
    added = []
    rng = np.random.default_rng(key(fold, rep) + 77)
    for c in (1, 2):
        slot = np.flatnonzero(data.y[repeat[len(base):]] == c) + len(base)
        if not len(slot):
            added.append(0)
            continue
        pool = data.indices(fold, source, c)
        s = detect(z, normalize(data.x[pool] - center), (data.src[ref] == source).astype(int))
        n = min(len(slot), int((s <= 0).sum()))
        pos = rng.permutation(slot)[:n]
        arms["adaptive"][pos] = rng.permutation(pool[np.argsort(s)[:n]])
        arms["same_n"][pos] = rng.permutation(pool)[:n]
        added.append(n)
    for name in ("adaptive", "same_n"):
        ids = arms[name]
        extra = ids[data.src[ids] != 0]
        assert len(np.unique(extra)) == len(extra) == sum(added)
        assert np.all(data.fold[ids] != fold)
        assert np.array_equal(data.y[ids], data.y[repeat])
        assert np.array_equal(data.src[ids], data.src[arms["same_n"]])
        assert np.array_equal(ids[data.src[ids] == 0], repeat[data.src[ids] == 0])
    return arms, added


def compute(task):
    scenario, source, fold, rep = task
    arms, added = adaptive_arms(data, fold, rep, source, scenario)
    tests = data.tests(fold)
    out = []
    for arm, ids in arms.items():
        x = data.x[ids]
        center = x.mean(axis=0)
        clf = train(normalize(x-center), data.y[ids])
        p = clf.predict_proba(normalize(data.x[tests]-center))
        n_pos, n_neg = (0, 0) if arm == "repeat" else added
        out.append(dict(scenario=scenario, source=source, fold=fold, rep=rep, arm=arm,
                        n_pos=n_pos, n_neg=n_neg, phase="initial" if rep < REPS else "additional",
                        **stats(data, fold, tests, p, focus=(1 if scenario == "mirror" else 2))))
    return out


if __name__ == "__main__":
    data = Dataset()
    jobs = list(product(("scarce", "mirror", "natural"), (1, 2), range(4), range(REPS)))
    jobs += list(product(("scarce",), (1, 2), range(4), range(REPS, REPS + NEW_REPS)))
    with ProcessPoolExecutor(max_workers=3, mp_context=mp.get_context("fork")) as workers:
        frame = pd.DataFrame([r for result in workers.map(compute, jobs) for r in result])
    keys = ["scenario", "source", "rep", "fold"]
    ref = pd.read_csv(ROOT / "linear.csv").query('arm == "repeat"').sort_values(keys)
    new = frame.query('arm == "repeat" and phase == "initial"').sort_values(keys)
    assert np.allclose(ref.macro, new.macro, atol=1e-6, rtol=0)
    frame.to_csv(ROOT / "adaptive.csv", index=False, float_format="%.8f")
    cols = ["macro", "f_neg", "n_pos", "n_neg", "gap", "gap_v2"]
    print(frame.groupby(["phase", "scenario", "source", "arm"])[cols].mean().round(3).to_string())
