"""Use every answer once per policy, averaging complementary training sets."""
import sys
import numpy as np
import pandas as pd
from sklearn.preprocessing import normalize
from sklearn.svm import LinearSVC
from threadpoolctl import threadpool_limits
from generate import CACHE, OUT, setup
from collect import read, remote_answers
from forecast_data import Fast, design, metric


def allocation():
    rng = np.random.default_rng(907121)
    for draw in range(50):
        switch = rng.integers(2, size=(45, 1))
        keep = np.repeat(switch, 5, axis=1)
        change = keep ^ (rng.random((45, 5)).argsort(1) < 2)
        assert ((keep != change).sum(1) == 2).all()
        for policy, p in [("whole", keep), ("split", change)]:
            for complement in (0, 1):
                index = np.arange(225) + (p.ravel() ^ complement) * 225
                yield draw, policy, complement, index


def measure(remote=False):
    if remote:
        df, v = remote_answers()
        a = df[df.method == "deepseek0"]
        b, w = df[df.method == "deepseek1"], v
    else:
        a, v = read()
        a = a[a.method == "random"]
        b, w = read(repeat=True)
    order = ["block", "row", "pos"]
    a = a.sort_values(order)
    b = b.sort_values(order)
    assert a[order+["anchor", "label"]].to_numpy().tolist() == b[order+["anchor", "label"]].to_numpy().tolist()
    _, ids, val, y, _, _ = next(setup())
    base = np.sort(a.anchor.to_numpy())
    raw = np.load(CACHE / "emb.npy", mmap_mode="r")
    extra = np.vstack([v[a.index], w[b.index]])
    orig = np.tile(a.anchor.to_numpy(), 2)
    z = normalize(extra - raw[ids].mean(0))
    center = z.reshape(2, 45, 5, -1).mean((0, 2))
    rows = []
    for train in (base, ids):
        real = np.r_[train, val]
        x = normalize(np.vstack([raw[real], extra])-raw[train].mean(0))
        labels = y[np.r_[real, orig]]
        learn = np.arange(len(train))
        test = np.arange(len(train), len(real))
        d = design(x)
        root = Fast(d, labels, learn, test)
        for draw, policy, half, index in allocation():
            idx = index[np.argsort(orig[index])]
            assert np.array_equal(orig[idx], base)
            new = idx + len(real)
            samples = np.r_[learn, new]
            coef = root.extend(new)
            pred = (d[test] @ coef).argmax(1)
            svm = LinearSVC(dual=True, C=1, random_state=42, max_iter=3000).fit(x[samples], labels[samples])
            mean = z[index].reshape(45, 5, -1).mean(1)
            cosine = (5 * np.sum(mean**2, axis=1) - 1).mean()/4
            spread = np.sum((mean-center)**2, axis=1).mean()
            rows.append(dict(size=len(train), draw=draw, policy=policy, half=half, cos=cosine,
                             spread=spread, ridge=metric(y[val], pred), svm=metric(y[val], svm.predict(x[test]))))
    return pd.DataFrame(rows)


def report(table):
    print(table.groupby(["size", "policy"])[["cos", "spread", "ridge", "svm"]].mean().round(5))
    print("SD per training set")
    print(table.groupby(["size", "policy"])[["ridge", "svm"]].std().round(4))
    for model in ["ridge", "svm"]:
        means = table.groupby(["size", "draw", "policy"])[model].mean().unstack()
        delta = means.split - means.whole
        print(model, "split - whole by size")
        print(delta.groupby(level=0).agg(["mean", "std", lambda x: (x > 0).sum()]))


if __name__ == "__main__":
    remote = "--deepseek" in sys.argv
    target = OUT / ("deepseek_selection.csv" if remote else "selection.csv")
    if "--summary" in sys.argv:
        table = pd.read_csv(target)
    else:
        with threadpool_limits(limits=1):
            table = measure(remote=remote)
        table.to_csv(target, index=False)
    report(table)
