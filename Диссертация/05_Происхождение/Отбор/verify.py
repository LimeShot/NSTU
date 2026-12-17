"""Audit splits, optimal matching, saved IDs, repeated seeds, scores and comparison tables."""
from selection import ARMS, REPS, ROOT, Dataset, assign, quantiles
from itertools import permutations
from collections import Counter
import argparse
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score
from origin_filter import select_by_origin


def verify_design(data):
    small = np.array([-.8, -.3, -.1, .2, 1.])
    target = np.array([-.43, -.38, .4])
    cost = lambda x: np.square(target - small[list(x)]).sum()
    assert np.isclose(cost(assign(target, small)), min(map(cost, permutations(range(5), 3))))
    assert np.array_equal(quantiles(np.arange(100), 300), np.arange(100).repeat(3))
    assert np.array_equal(np.sort(np.concatenate([d["real"] for d in data.eval])), np.flatnonzero(data.src == 0))
    assert [sum(len(d[k][0]) for d in data.eval) for k in ("matched", "transfer")] == [449, 369]
    for fold in range(4):
        for rep in range(REPS):
            arms, scores = data.sample(fold, rep)
            base = arms["real"]
            assert np.bincount(data.y[base]).tolist() == [400, 400, 100]
            assert len(np.unique(base)) == 900 and not data.src[base].any()
            assert set(Counter(arms["repeat"][800:]).values()) == {4}
            for arm in ("selected", "random"):
                add = arms[arm][900:]
                assert len(set(add)) == 300 and (data.src[add] == 1).all() and (data.y[add] == 2).all()
                assert np.all(data.fold[add] != fold)
            targets = np.sort(scores[base[800:]]).repeat(3)
            errs = {arm: np.linalg.norm(np.sort(scores[arms[arm][900:]]) - targets)
                    for arm in ("random", "selected")}
            assert errs["selected"] <= errs["random"]
            if rep == 0:
                # The selection must survive replacing all evaluation rows and unused real rows by zeros.
                hidden = (data.fold == fold) | ((data.src == 0) & ~np.isin(np.arange(len(data.y)), base))
                saved = data.x[hidden]
                data.x[hidden] = 0.
                try:
                    other, _ = data.sample(fold, rep)
                    assert all(np.array_equal(arms[k], other[k]) for k in ARMS)
                finally:
                    data.x[hidden] = saved
    print("Verified assignment, quota, 4164 unique holdouts and independence from excluded embeddings.")


def verify_network(data, prefix=""):
    additional = bool(prefix)
    extreme = prefix == "extreme_"
    method = "adaptive" if additional else "selected"
    df = pd.read_csv(ROOT / (prefix+"network.csv")).set_index(["rep", "fold", "arm"]).sort_index()
    assert len(df) == (1 if extreme else REPS) * 4 * (3 if additional else len(ARMS)) and df.index.is_unique
    if extreme:
        assert np.array_equal(df.n_syn.unstack().adaptive, df.n_syn.unstack().same_n)
    elif additional:
        primary = pd.read_csv(ROOT / "network.csv").set_index(["rep", "fold", "arm"]).sort_index()
        pd.testing.assert_frame_equal(df.xs("repeat", level="arm"), primary.xs("repeat", level="arm"))
        aux = pd.read_csv(ROOT / "adaptive.csv").query('scenario == "scarce" and phase == "initial" and source == 1')
        assert np.array_equal(aux.sort_values(["rep","fold","arm"]).n_neg, df.n_syn)
    matrices = {arm: np.zeros((3, 3), dtype=int) for arm in df.index.get_level_values("arm").unique()}
    for (rep, fold, arm), record in df.iterrows():
        d = data.eval[fold]
        folder = "runs_adaptive" if extreme or arm in ("adaptive","same_n") else "runs"
        with np.load(ROOT / folder / f"{rep}_{fold}_{arm}.npz") as r:
            assert not np.intersect1d(r["ids"], r["train"]).size
            assert record.n_syn == np.count_nonzero(data.src[r["train"]])
            assert len(np.unique(r["train"][data.y[r["train"]] == 2])) == (25 if extreme else 100) + record.n_syn
            if arm == "adaptive":
                ref = data.indices(fold, 1, 0)
                pool = data.indices(fold, 1, 2)
                quota = 375 if extreme else 300
                chosen, remaining, scores = select_by_origin(
                    data.x[r["train"][:400]], data.x[ref], data.x[pool], quota)
                assert set(pool[chosen]) == set(r["train"][data.src[r["train"]] != 0])
                assert remaining == quota - record.n_syn and np.all(scores[chosen] <= 0)
            p = np.full((len(data.y), 3), np.nan)
            exp = np.exp(r["logits"].astype(float))
            p[r["ids"]] = exp / exp.sum(axis=1, keepdims=True)
        true = data.y[d["real"]]
        pred = p[d["real"]].argmax(axis=1)
        matrices[arm] += np.bincount(3*true+pred, minlength=9).reshape(3, 3)
        f = f1_score(true, pred, average=None)*100
        assert np.isclose(record.macro, f.mean()) and np.isclose(record.f_neg, f[2])
        for k, suffix in (("matched", ""), ("transfer", "_v2")):
            a = p[d[k][0]]
            assert np.all(np.isfinite(a))
            gap = 100 * (a[:, 1, 2] - a[:, 0, 2]).mean()
            assert np.isclose(record["gap"+suffix], gap)
            assert np.isclose(record["err_s"+suffix], 100*(a[:, 1].argmax(1) == 2).mean())
    confusion = pd.read_csv(ROOT / (prefix+"confusion.csv"))
    labels = ["neutral", "positive", "negative"]
    for arm, cm in matrices.items():
        rows = confusion[confusion.arm == arm].set_index("actual").loc[labels]
        assert np.array_equal(rows.decisions, cm.sum(1))
        assert np.allclose(rows[labels], 100*cm/cm.sum(1,keepdims=True), rtol=0, atol=1e-7)
    delta = pd.read_csv(ROOT / (prefix+"delta.csv"))
    for row in delta.itertuples():
        t = df[row.metric].unstack()
        diff = t[method] - t[row.baseline]
        assert np.isclose(diff.mean(), row.mean, atol=1e-7)
        assert np.isclose(diff.median(), row.median, atol=1e-7)
        assert int((diff > 0).sum()) == row.positive
        assert int((diff < 0).sum()) == row.negative
    print("Verified", len(df), "network results for", method, "including neutral controls and paired differences.")


def verify_auxiliary():
    linear = pd.read_csv(ROOT / "linear.csv")
    extra = pd.read_csv(ROOT / "diagnostics.csv")
    adaptive = pd.read_csv(ROOT / "adaptive.csv")
    assert len(linear) == 576 and len(extra) == 96 and len(adaptive) == 456
    curve = pd.read_csv(ROOT / "curve.csv")
    assert len(curve) == 1200
    cols = ["source", "rep", "fold", "arm"]
    a = adaptive.query('phase == "additional"').sort_values(cols)
    b = curve[curve["count"] == 100].sort_values(cols)
    assert np.allclose(a.macro, b.macro, rtol=0, atol=1e-6)
    keys = ["source", "rep", "fold"]
    a = adaptive.query('scenario == "scarce" and phase == "initial" and arm == "adaptive"')
    b = extra[extra.arm == "selected"]
    assert np.array_equal(a.sort_values(keys).n_neg, b.sort_values(keys).emb_passing)
    for count in ("n_pos", "n_neg"):
        grouped = adaptive.set_index(["scenario", *keys, "arm"])[count].unstack()
        assert (grouped.adaptive == grouped.same_n).all() and not grouped["repeat"].any()
    print("Verified all supplementary tables and identical synthetic budgets.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--design-only", action="store_true")
    parser.add_argument("--primary-only", action="store_true")
    args = parser.parse_args()
    data = Dataset()
    verify_design(data)
    if not args.design_only:
        verify_network(data)
        verify_auxiliary()
        if not args.primary_only:
            verify_network(data, "adaptive_")
            verify_network(data, "extreme_")
