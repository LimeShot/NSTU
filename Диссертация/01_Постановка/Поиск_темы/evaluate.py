"""Use the same reference set and competitors for every grouping."""
import sys
from itertools import combinations
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import f1_score
from sklearn.svm import LinearSVC
from sklearn.preprocessing import normalize
from generate import CACHE, METHODS, OUT, setup, data, centers
from collect import read
from forecast_data import Fast, design


def mean_cos(z):
    return ((z @ z.T).sum() - len(z)) / (len(z) * (len(z)-1))


def inspect(df, v):
    _, ids, val, y, _, x = next(setup())
    inputs, _, group, _ = data()
    idx = df.anchor.to_numpy()
    base = np.unique(idx)
    assert len(base) == 225 and set(base) <= set(ids)
    assert not set(group[val]) & set(group[ids])
    assert np.array_equal(y[idx], df.label)
    raw = np.load(CACHE / "emb.npy", mmap_mode="r")
    z = normalize(v - raw[ids].mean(0))
    for k in (6, 12):
        c = centers(x, ids, k)
        df[f"a{k}"] = (x[idx] @ c.T).argmax(1)
        df[f"z{k}"] = (z @ c.T).argmax(1)
        df[f"hit{k}"] = (df[f"a{k}"] == df[f"z{k}"]).astype(int)
    df["own"] = (z * x[idx]).sum(1)
    df["name"] = [int(bool(t) and t.casefold() in a.casefold()) for a, t in zip(df.text, df.target)]
    df["len"] = df.text.str.split().str.len()
    norm = [" ".join(t.lower().split()) for t in df.text]
    df["copy"] = pd.Series(norm).isin(set(group)).astype(int)
    df["dup"] = df.assign(normalized=norm).duplicated(["method", "normalized"], keep=False).astype(int)
    # Do not let the consistency diagnostic train on an anchor or its other mentions.
    ref = ids[~np.isin(group[ids], group[base])]
    judge = LinearSVC(dual=True, C=1, random_state=42, max_iter=3000).fit(x[ref], y[ref])
    df["agreement"] = (judge.predict(z) == df.label).astype(int)
    # A second, lexical view of similarity: remove the specified target string.
    def masked(t, name):
        return t.lower().replace(name.lower(), " ") if name else t.lower()
    original = [masked(group[i], inputs[i].rsplit("Аспект: ", 1)[-1]) for i in idx]
    changed = [masked(t, n) for t, n in zip(df.text, df.target)]
    tf = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit([group[i] for i in ids])
    df["lex"] = tf.transform(original).multiply(tf.transform(changed)).sum(axis=1).A1
    for (b, m), part in df.groupby(["block", "method"]):
        a = part.anchor.to_numpy()
        assert len(a) == 25 and len(np.unique(a)) == 25
        assert part.a6.value_counts().eq(5).all()
        t = z[part.index]
        sim = t @ x[a].T
        region = part.a6.to_numpy()
        # All policies must identify the same origin among the same 25 anchors
        # or among the same five from its cluster, regardless of prompt grouping.
        df.loc[part.index, "top25"] = (sim.argmax(1) == np.arange(len(a))).astype(int)
        within = np.where(region[:, None] == region, sim, -np.inf)
        df.loc[part.index, "top5"] = (within.argmax(1) == np.arange(len(a))).astype(int)
        np.fill_diagonal(within, -np.inf)
        df.loc[part.index, "margin"] = sim.diagonal() - within.max(1)
        df.loc[part.index, "block_cos"] = mean_cos(t)
        for _, prompt in part.groupby("row"):
            index = prompt.index
            assert len(index) == 5
            df.loc[index, "prompt_cos"] = mean_cos(z[index])
            df.loc[index, "input_cos"] = mean_cos(x[idx[index]])
    df.drop(columns=["text", "target", "digest"]).to_csv(OUT / "qwen.csv", index=False)
    # Compare grouping changes for identical anchors in the same position.
    pairs = []
    for left, right in combinations(METHODS, 2):
        a, b = [df[df.method == name].sort_values("anchor") for name in (left, right)]
        assert a.anchor.tolist() == b.anchor.tolist() and a.pos.tolist() == b.pos.tolist()
        def neighbors(part, vectors):
            table = pd.DataFrame(vectors[part.index], index=part.index)
            return (table.groupby([part.block, part.row]).transform("sum") - table).to_numpy() / 4
        delta = z[a.index] - z[b.index]
        for sp, points in [("input", x[idx]), ("output", z)]:
            diff = (delta * (neighbors(a, points) - neighbors(b, points))).sum(1) * .5
            for block in range(9):
                part = diff[a.block.to_numpy() == block]
                pairs.append(dict(left=left, right=right, space=sp, block=block,
                                  effect=part.mean(), positive=int((part>0).sum())))
    pd.DataFrame(pairs).to_csv(OUT / "context.csv", index=False)

    def quality(X, labels, train):
        d = design(X)
        w = Fast(d, labels, train, val).w
        svm = LinearSVC(dual=True, C=1, random_state=42, max_iter=3000).fit(X[train], labels[train])
        return [100 * f1_score(y[val], pred, average="macro") for pred in
                [(d[val] @ w).argmax(1), svm.predict(X[val])]]
    scores = []
    for train in (base, ids):
        features = normalize(np.vstack([raw, v]) - raw[train].mean(0))
        target = np.r_[y, df.label.to_numpy()]
        scores.append([len(train), "base", *quality(features, target, train)])
        for name in METHODS:
            extra = df[df.method == name].sort_values("anchor").index.to_numpy() + len(raw)
            scores.append([len(train), name, *quality(features, target, np.r_[train, extra])])
    pd.DataFrame(scores, columns=["size", "method", "ridge", "svm"]).to_csv(OUT / "utility.csv", index=False)


def report():
    df = pd.read_csv(OUT / "qwen.csv")
    cols = "hit6 hit12 own top25 top5 margin lex agreement name len block_cos prompt_cos input_cos".split()
    print(df.groupby("method")[cols].mean().round(4).T)
    print(df.groupby("method")[["hit6", "hit12", "top25", "top5", "name", "copy", "dup"]].sum())
    for metric in ("hit6", "hit12", "own", "top5", "margin", "agreement"):
        tab = df.groupby(["block", "method"])[metric].mean().unstack()
        print(metric, "same - random", (tab.same-tab.random).round(4).tolist(),
              "same - mixed", (tab.same-tab.mixed).round(4).tolist())
    print(df.groupby(["label", "method"])[["hit6", "own", "top5", "name"]].mean().round(4))
    print(pd.read_csv(OUT / "context.csv").groupby(["left", "right", "space"]).agg(
        effect=("effect", "mean"), positive=("positive", "sum"), blocks=("effect", lambda s: int((s>0).sum()))))
    print(pd.read_csv(OUT / "utility.csv").round(3))


if __name__ == "__main__":
    if "--summary" not in sys.argv:
        with threadpool_limits(limits=1):
            inspect(*read())
    report()
