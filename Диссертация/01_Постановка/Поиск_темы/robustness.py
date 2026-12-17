"""Repeat diagnostic on a masked input and on interpretable scalar features."""
import sys
from hashlib import sha256
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from sklearn.preprocessing import normalize
from sklearn.svm import LinearSVC
from generate import CACHE, DIR, OUT, data, setup
from collect import read, encoder


def compute():
    a, v = read()
    b, w = read(repeat=True)
    order = ["block", "row", "pos"]
    a, b = a[a.method == "random"].sort_values(order), b.sort_values(order)
    assert a.anchor.tolist() == b.anchor.tolist()
    df = pd.concat([a, b], ignore_index=True)
    _, ids, _, y, _, x = next(setup())
    _, _, group, _ = data()
    mean = np.load(CACHE / "emb.npy", mmap_mode="r")[ids].mean(0)
    z = normalize(np.vstack([v[a.index], w[b.index]]) - mean)
    ref = ids[~np.isin(group[ids], group[df.anchor])]
    judge = LinearSVC(dual=True, C=1, random_state=42, max_iter=3000).fit(x[ref], y[ref])
    features = {"cos": z, "own": (x[df.anchor] * z).sum(1),
                "length": df.text.str.split().str.len().to_numpy(),
                "name": np.array([bool(n) and n.lower() in t.lower() for t, n in zip(df.text, df.target)]),
                "agreement": judge.predict(z) == df.label.to_numpy()}
    df.text = [t.lower().replace(name.lower(), " ") if name else t.lower() for t, name in zip(df.text, df.target)]
    sig = sha256(df.to_csv(index=False).encode()).hexdigest()
    path = DIR / "masked.npz"
    if not path.exists():
        np.savez(path, values=encoder()(df, text_only=True), signature=sig)
    with np.load(path) as f:
        assert sig == str(f["signature"])
        h = f["values"]
        features["masked"] = normalize(h - h.mean(0))
    result = a.drop_duplicates(["block", "row"])[["block", "row", "label"]].reset_index(drop=True)
    for key, feat in features.items():
        delta = np.diff(feat.astype(float).reshape(2, 45, 5, -1), axis=0)[0]
        # Half of the squared difference estimates the variance across independent runs.
        pair = (delta @ delta.transpose(0, 2, 1)) * .5
        # Trace of covariance; does not depend on dimension for scalars.
        diag = np.trace(pair, axis1=1, axis2=2)
        result[key+"_variance"] = diag/5
        result[key+"_covariance"] = (pair.sum((1, 2)) - diag)/20
    return result


def report(df):
    rng = np.random.default_rng(99822)
    # Resample whole 25-anchor blocks within each sentiment. The pilot has only
    # three blocks per sentiment. Intervals describe sensitivity to block mix.
    blocks = df.groupby(["label", "block"]).mean()
    idx = np.hstack([rng.integers(i, i+3, size=(30000, 3)) for i in [0, 3, 6]])
    print("feature, covariance, bootstrap range, variance, variance multiplier, positive blocks")
    for var in [c for c in df if c.endswith("_variance")]:
        name = var.removesuffix("_variance")
        observed = blocks[name+"_covariance"].to_numpy()
        ci = np.quantile(observed[idx].mean(1), [.025, .975])
        m = observed.mean()
        print(name, round(m, 6), ci.round(6), round(df[var].mean(), 6),
              round(1 + 4*m/df[var].mean(), 4), (observed > 0).sum())
    other = pd.read_csv(OUT / "repeat.csv").sort_values(["block", "row"])
    assert np.allclose(other.cos, df.cos_covariance, atol=1e-6)
    for variable in ("char", "cos_control"):
        observed = other.groupby(["label", "block"])[variable].mean().to_numpy()
        print(variable, np.quantile(observed[idx].mean(1), [.025, .975]).round(6))


if __name__ == "__main__":
    if "--summary" in sys.argv:
        result = pd.read_csv(OUT / "robustness.csv")
    else:
        with threadpool_limits(limits=1):
            result = compute()
        result.to_csv(OUT / "robustness.csv", index=False)
    report(result)
