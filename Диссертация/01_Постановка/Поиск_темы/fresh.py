"""Predict the relative closeness of items 2–5 from the first output only."""
import sys
import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits
from generate import CACHE, OUT, data, setup
from collect import read, remote_answers


def compute(series):
    if series == "deepseek":
        df, vectors = remote_answers()
    else:
        df, vectors = read(fresh=series == "fresh", transfer=series == "transfer")
    old = pd.read_csv(OUT / "qwen.csv")
    _, ids, val, y, _, x = next(setup())
    inputs, _, group, _ = data()
    idx = df.anchor.to_numpy()
    assert len(set(group[idx])) == (150 if series == "fresh" else 225) and set(idx) <= set(ids)
    assert not set(group[idx]) & set(group[old.anchor])
    if series != "fresh":
        assert not set(group[idx]) & set(group[pd.read_csv(OUT / "fresh_items.csv").anchor])
    assert np.array_equal(df.label, y[idx])
    center = np.load(CACHE / "emb.npy", mmap_mode="r")[ids].mean(0)
    z = normalize(vectors - center)
    df["own"] = (z * x[idx]).sum(1)
    norm = np.array([" ".join(t.lower().split()) for t in df.text])
    df["copy"] = np.isin(norm, group[idx])
    df["name"] = [bool(n) and n.lower() in t.lower() for t, n in zip(df.text, df.target)]
    df["val"] = np.isin(norm, group[val])
    df["len"] = df.text.str.split().str.len()
    # Estimate the association with length on the initial 675 examples only.
    def length_features(part):
        source = np.log([len(s.split()) for s in group[part.anchor]])
        generated = np.log(part["len"].clip(lower=1).to_numpy())
        return np.column_stack([source, generated, source**2, generated**2,
                                source * generated, abs(source - generated)])
    reg = LinearRegression().fit(length_features(old), old.own)
    df["adjusted"] = df.own - reg.predict(length_features(df))
    def masked(t, name):
        return t.lower().replace(name.lower(), " ") if name else t.lower()
    original = [masked(group[i], inputs[i].rsplit("Аспект: ", 1)[-1]) for i in idx]
    changed = [masked(t, n) for t, n in zip(df.text, df.target)]
    tf = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit(group[ids])
    df["lex"] = tf.transform(original).multiply(tf.transform(changed)).sum(axis=1).A1
    df["duplicated_text"] = pd.Series(norm).duplicated(keep=False)
    from generate import centers
    c = centers(x, ids)
    df["hit6"] = (z @ c.T).argmax(1) == (x[idx] @ c.T).argmax(1)
    df.drop(columns=["text", "target", "digest"]).to_csv(OUT / f"{series}_items.csv", index=False)
    prefix = "new" if series == "fresh" else series
    rows = []
    for (label, row), q in df.groupby(["label", "row"]):
        a, b = [q[q.method == m].sort_values("pos") for m in (prefix+"0", prefix+"1")]
        assert len(a) == 5 and a.anchor.tolist() == b.anchor.tolist()
        # The decision only observes the score of the first position.
        if a.own.iloc[0] < b.own.iloc[0]:
            a, b = b, a
        rec = dict(label=label, row=row, chosen=a.method.iloc[0], copies=int(q["copy"].sum()),
                   first=a.own.iloc[0]-b.own.iloc[0], chosen_rest=a.own.iloc[1:].mean(),
                   other_rest=b.own.iloc[1:].mean())
        for key in ["own", "len", "lex", "adjusted", "name"]:
            delta = a[key].to_numpy(dtype=float)-b[key].to_numpy(dtype=float)
            rec[key] = delta[1:].mean()
            rec[key+"_variance"] = np.mean(delta**2)/2
            rec[key+"_covariance"] = (delta.sum()**2 - (delta**2).sum())/40
        h = z[a.index] - z[b.index]
        m = h @ h.T / 2
        rec["between"] = (m.sum()-m.trace())/20
        rec["within"] = ((z[a.index] @ z[a.index].T).sum() + (z[b.index] @ z[b.index].T).sum()-10)/40
        rec["cross"] = rec["within"]-rec["between"]
        rec["same_response"] = int((a.text.to_numpy() == b.text.to_numpy()).all())
        rows.append(rec)
    tab = pd.DataFrame(rows)
    tab["rank"] = tab["first"].rank(method="first", ascending=False).astype(int)
    if series == "deepseek":
        usage = pd.read_csv(OUT / "deepseek_usage.csv")
        flags = usage.groupby(["block", "row"]).provider.nunique().eq(1)
        tab["provider_match"] = [flags.loc[r.label, r.row] for r in tab.itertuples()]
    return tab


def report(summary, series):
    obs = pd.read_csv(OUT / f"{series}_items.csv")
    print("item counts", len(obs), obs[["name", "copy", "val", "hit6", "duplicated_text"]].sum().to_dict())
    print("same responses", summary.same_response.sum(), "mean", summary[["within", "cross", "between"]].mean().to_dict())
    parts = [("top third", summary[summary["rank"] <= len(summary)//3]),
             ("rest", summary[summary["rank"] > len(summary)//3])]
    if series == "deepseek":
        parts += [("same provider", summary[summary.provider_match]),
                  ("top same provider", summary[summary.provider_match & (summary["rank"]<=15)])]
    for desc, p in parts:
        print(desc, (p.own>0).sum()+.5*(p.own==0).sum(), "of", len(p), "diff", round(p.own.mean(), 5),
              "variance ratio", round(1+4*p.own_covariance.sum()/p.own_variance.sum(),4), "between", round(p.between.mean(),6))
    for name, part in [("all", summary), ("exclude copies", summary[summary.copies == 0]),
                       *summary.groupby("label")]:
        print(name, len(part), "prompts")
        for key in ["own", "lex", "adjusted", "len", "name"]:
            d = part[key]
            variance = part[key+"_variance"].mean()
            multiplier = 1+4*part[key+"_covariance"].mean()/variance if variance > 0 else None
            print(key, "wins", (d > 0).sum()+.5*(d == 0).sum(), "mean", round(d.mean(), 5),
                  "multiplier", round(multiplier, 4) if multiplier is not None else "undefined")
    wins = int((summary.own > 0).sum())
    if not (summary.own == 0).any() and not (summary["first"] == 0).any():
        print("one-sided sign test", binomtest(wins, len(summary), .5, alternative="greater").pvalue)
        print("two-sided 95% interval", binomtest(wins, len(summary)).proportion_ci())
    print(summary[["first", "chosen_rest", "other_rest", "own"]].mean())
    rng = np.random.default_rng(62513)
    sample = np.stack([rng.choice(q.own, size=(30000, len(q))) for _, q in summary.groupby("label")])
    print("paired bootstrap", np.quantile(sample.mean((0, 2)), [.025, .975]))


if __name__ == "__main__":
    series = "deepseek" if "--deepseek" in sys.argv else ("transfer" if "--transfer" in sys.argv else "fresh")
    path = OUT / f"{series}.csv"
    if "--summary" in sys.argv:
        table = pd.read_csv(path)
    else:
        with threadpool_limits(limits=1):
            table = compute(series)
        table.to_csv(path, index=False)
    report(table, series)
