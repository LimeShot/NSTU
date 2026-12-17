"""Train-only selection for the CABSAR experiment. No model fitting on the test data."""
import os
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"

from collections import Counter
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import linear_sum_assignment
from sklearn.preprocessing import normalize

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "Модель"
sys.path.insert(0, str(BASE))
import design
from probes import check

SEED = 315927
REPS = 3
ARMS = ("random", "selected", "repeat", "real")
EXTRAS = ("strata", "centroid", "bottom", "shuffled")


def assign(target, candidates):
    """Match scalar quantiles without replacement. For 100 -> 300, repeat each target 3 times."""
    assert 0 < len(target) <= len(candidates)
    cost = np.square(np.subtract.outer(target, candidates))
    rows, cols = linear_sum_assignment(cost)
    assert np.array_equal(rows, np.arange(len(target)))
    return cols


def quantiles(ref, n):
    return np.sort(ref)[np.floor((np.arange(n) + .5) * len(ref) / n).astype(int)]


def score(x, human, synthetic):
    center = (x[human].mean(0) + x[synthetic].mean(0)) / 2
    z = normalize(x - center)
    v = z[synthetic].mean(0) - z[human].mean(0)
    return z @ (v / np.linalg.norm(v))


def key(fold, rep):
    return SEED + 1009 * rep + 13 * fold


class Dataset:
    def __init__(self):
        self.rows = design.read()
        self.exp = check()
        self.x = np.load(BASE / "cache" / f"{self.exp}.npy").astype(np.float64)
        self.y, self.src, self.fold = np.array([
            (r["y"], r["origin"], r["fold"]) for r in self.rows
        ]).T
        assert self.x.shape == (len(self.y), 1024) and np.isfinite(self.x).all()
        self.eval = [design.make(self.rows, f) for f in range(design.FOLDS)]
        self.strata = [(*r["match"][1:3], (r["match"][3] - 1) // 5) for r in self.rows]

    def indices(self, fold, src, y):
        return np.flatnonzero((self.fold != fold) & (self.src == src) & (self.y == y))

    def matched(self, selected, candidates, rng):
        """Draw at random with exactly the selected platform x NER x length-bin counts."""
        counts = Counter(self.strata[i] for i in selected)
        out = []
        for i in rng.permutation(candidates):
            k = self.strata[i]
            if counts[k]:
                out.append(i)
                counts[k] -= 1
        assert len(out) == len(selected)
        return np.asarray(out)

    def sample(self, fold, rep, source=1, scenario="scarce", controls=False):
        assert source in (1, 2)
        rng = np.random.default_rng(key(fold, rep))
        real = [rng.permutation(self.indices(fold, 0, c)) for c in range(3)]
        if scenario == "scarce":
            real = [a[:n] for a, n in zip(real, (400, 400, 100))]
        elif scenario == "mirror":
            real = [a[:n] for a, n in zip(real, (400, 100, 400))]
        else:
            assert scenario == "natural"
        ref = self.indices(fold, source, 0)
        scores = score(self.x, real[0], ref)
        if controls:
            mix = rng.permutation(np.r_[real[0], ref])
            placebo = score(self.x, mix[:len(real[0])], mix[len(real[0]):])
        train = np.concatenate(real)
        plus = {a: [] for a in ARMS[0:3] + (EXTRAS if controls else ())}
        for c in (1, 2):
            k = len(real[0]) - len(real[c])
            if not k:
                continue
            pool = self.indices(fold, source, c)
            assert k <= len(pool)
            target = quantiles(scores[real[c]], k)
            selected = pool[assign(target, scores[pool])]
            # Independent RNGs make the main arms invariant to additional controls.
            draw = np.random.default_rng(key(fold, rep) + 71 * c)
            plus["selected"].append(draw.permutation(selected))
            plus["random"].append(draw.permutation(pool)[:k])
            copies = np.tile(draw.permutation(real[c]), (k + len(real[c]) - 1) // len(real[c]))[:k]
            plus["repeat"].append(draw.permutation(copies))
            if controls:
                plus["strata"].append(self.matched(selected, pool, draw))
                centered = self.x[real[c]].mean(axis=0)
                dist = np.linalg.norm(self.x[pool] - centered, axis=1)
                plus["centroid"].append(pool[np.argsort(dist)[:k]])
                plus["bottom"].append(pool[np.argsort(scores[pool])[:k]])
                fake = quantiles(placebo[real[c]], k)
                plus["shuffled"].append(pool[assign(fake, placebo[pool])])
        arms = {"real": train, **{a: np.concatenate([train, *parts]) for a, parts in plus.items()}}
        for name, ids in arms.items():
            assert np.all(self.fold[ids] != fold) and np.array_equal(ids[:len(train)], train)
            if name != "real":
                assert np.all(np.bincount(self.y[ids]) == len(real[0]))
                assert np.array_equal(self.y[ids], self.y[arms["random"]])
                if name != "repeat":
                    assert len(np.unique(ids)) == len(ids) and np.all(self.src[ids[len(train):]] == source)
                else:
                    assert set(ids) == set(train)
        return arms, scores

    def tests(self, fold):
        d = self.eval[fold]
        ids = np.unique(np.r_[d["real"], d["matched"][0].ravel(), d["transfer"][0].ravel()])
        assert np.all(self.fold[ids] == fold)
        return ids
