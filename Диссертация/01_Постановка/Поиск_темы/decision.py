"""Exploratory test on the existing DeepSeek responses. No API calls."""
import sys
import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.preprocessing import normalize
from sklearn.svm import LinearSVC
from threadpoolctl import threadpool_limits
from collect import remote_answers
from generate import CACHE, OUT, setup, data
from forecast_data import Fast, design, metric


def compute(check=False):
    df, vectors = remote_answers()
    _, ids, val, y, source, _ = next(setup())
    _, _, groups, _ = data()
    if check:
        val = np.flatnonzero((source == 0) & (~np.isin(groups, groups[np.r_[ids, val]])))
        assert len(val) == 2099 and len(set(groups[val])) == 1892
        assert not set(" ".join(t.lower().split()) for t in df.text) & set(groups[val])
    raw = np.load(CACHE / "emb.npy", mmap_mode="r")
    summary = pd.read_csv(OUT / "deepseek.csv").set_index(["label", "row"])
    assert summary.index.is_monotonic_increasing
    outputs = pd.read_csv(OUT / "deepseek_items.csv")
    assert df[["anchor", "pos", "method"]].equals(outputs[["anchor", "pos", "method"]])
    near, far = [], []
    for (label, row), q in df.groupby(["label", "row"]):
        pair = [q[q.method == name].sort_values("pos") for name in ("deepseek0", "deepseek1")]
        a, b = [p.index.to_numpy() for p in pair]
        assert np.array_equal(df.anchor[a].values, df.anchor[b].values)
        if outputs.own[a[0]] < outputs.own[b[0]]:
            a, b = b, a
        assert summary.loc[(label, row), "chosen"] == df.method[a[0]]
        near.append(a)
        far.append(b)
    near, far = np.array(near), np.array(far)
    assert near.shape == (45, 5)
    base = np.sort(df.anchor.unique())
    rows, predictions = [], []
    for train in (base, ids):
        real = np.r_[train, val]
        x = normalize(np.vstack([raw[real], vectors])-raw[train].mean(0))
        labels = y[np.r_[real, df.anchor]]
        learn = np.arange(len(train))
        test = np.arange(len(train), len(real))
        d = design(x)
        root = Fast(d, labels, learn, test)

        def score(name, selection):
            selection = selection.ravel()
            idx = selection[np.argsort(df.anchor.to_numpy()[selection])]
            extra = idx+len(real)
            samples = np.r_[learn, extra]
            w = root.extend(extra) if len(extra) else root.w
            ridge = (d[test] @ w).argmax(1)
            svm = LinearSVC(dual=True, C=1, random_state=42, max_iter=3000).fit(x[samples], labels[samples])
            linear = svm.predict(x[test])
            predictions.append(np.stack([ridge, linear]))
            rows.append(dict(size=len(train), extra=len(idx), policy=name, ridge=metric(y[val], ridge),
                             svm=metric(y[val], linear)))

        score("base", np.empty(0, dtype=int))
        # Exclude first position from the outcome. Include the same source anchors in every policy.
        rng = np.random.default_rng(413658)
        for keep in (summary["rank"].to_numpy() <= 15, np.ones(45, dtype=bool)):
            a, b = near[keep, 1:], far[keep, 1:]
            score("closer", a)
            score("further", b)
            own = outputs.own.to_numpy()
            score("direct", np.where(own[a] >= own[b], a, b))
            for _ in range(10):
                pick = rng.integers(2, size=(len(a), 1)).astype(bool)
                score("random", np.where(pick, a, b))
                score("random", np.where(pick, b, a))
    tab = pd.DataFrame(rows)
    name = "additional" if check else "decision"
    np.savez_compressed(OUT / f"{name}_predictions.npz", ids=val, y=y[val],
                        group=np.unique(groups[val], return_inverse=True)[1], preds=np.array(predictions, dtype=np.int8))
    return tab


def intervals(table, name):
    with np.load(OUT / f"{name}_predictions.npz") as doc:
        group, labels, pred = doc["group"], doc["y"], doc["preds"]
    rng = np.random.default_rng(413592)
    n = group.max()+1
    c = labels[None, None, :]*3 + pred
    # One row for a real text, with every entity included together.
    from scipy.sparse import coo_matrix
    indices = np.arange(c.shape[0]*2).reshape((-1, 2, 1))*9+c
    counts = coo_matrix((np.ones(c.size, dtype=np.float32),
                         (np.tile(group, c.shape[0]*2), indices.ravel())),
                        shape=(n, c.shape[0]*2*9)).tocsr()
    draws = []
    for _ in range(30):
        indexes = rng.integers(n, size=(100, n))
        freq = np.array([np.bincount(r, minlength=n) for r in indexes], np.float32)
        conf = (freq @ counts).reshape((100, len(table), 2, 3, 3))
        scores = 200 * np.mean(conf.diagonal(axis1=-2, axis2=-1)/(conf.sum(-2)+conf.sum(-1)), axis=-1)
        draws.append(scores)
    scores = np.concatenate(draws)
    results = []
    for (size, extra), part in table[table.extra > 0].groupby(["size", "extra"]):
        for other in ("random", "direct"):
            chosen = part.index[part.policy == "closer"]
            ref = part.index[part.policy == other]
            delta = scores[:, chosen].mean(1) - scores[:, ref].mean(1)
            for i, method in enumerate(["ridge", "svm"]):
                lo, hi = np.quantile(delta[:, i], [.025, .975])
                observed = part.loc[chosen, method].mean()-part.loc[ref, method].mean()
                results.append(dict(size=size, extra=extra, other=other, classifier=method,
                                    delta=observed, low=lo, high=hi))
    return pd.DataFrame(results)


def report(table):
    print(table.groupby(["size", "extra", "policy"])[["ridge", "svm"]].mean().round(4))
    t = pd.read_csv(OUT / "deepseek.csv")
    print("order by label-row", t.sort_values(["label", "row"]).equals(t))
    for cut in [15, 45]:
        sel = t[t["rank"] <= cut]
        n = len(sel)
        k = int((sel.own > 0).sum())
        assert (sel["first"] > 0).all() and (sel.own != 0).all()
        print("wins", k, n, binomtest(k, n).proportion_ci(), "p+", binomtest(k, n, alternative="greater").pvalue)
        print(sel[["first", "chosen_rest", "other_rest", "own", "adjusted", "lex", "between"]].mean().round(5))
        print("composition", sel.groupby("label").size().tolist())
    idx = np.random.default_rng(763624).integers(0, 15, size=(30000, 3, 15)) + np.arange(3)[None, :, None]*15
    for name in ["between", "own_covariance", "own_variance", "adjusted", "lex"]:
        q = t[name].to_numpy()[idx].mean((1, 2))
        print(name, np.quantile(q, [.025, .975]).round(6))
    factors = 1+4*t.own_covariance.to_numpy()[idx].mean((1, 2))/t.own_variance.to_numpy()[idx].mean((1, 2))
    print("multiplier range", np.quantile(factors, [.025, .975]))


if __name__ == "__main__":
    check = "--additional" in sys.argv
    name = "additional" if check else "decision"
    path = OUT / f"{name}.csv"
    bounds = OUT / f"{name}_intervals.csv"
    if "--summary" in sys.argv:
        table = pd.read_csv(path)
    else:
        with threadpool_limits(limits=1):
            table = compute(check)
            intervals(table, name).to_csv(bounds, index=False)
        table.to_csv(path, index=False)
    report(table)
    print(pd.read_csv(bounds).round(3).to_string(index=False))
