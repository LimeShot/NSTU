"""Exploratory paired contrasts. Use whole prompts and blocks for summaries."""
from itertools import combinations
import sys
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits
from generate import CACHE, OUT, METHODS, data, setup
from collect import read


def mean(m, mask):
    return float(m[mask].mean())


def prepare(with_repeat):
    df, vectors = read()
    if with_repeat:
        second, v = read(repeat=True)
        df = pd.concat([df, second], ignore_index=True)
        vectors = np.vstack([vectors, v])
    assert df.digest.nunique() == 1
    _, ids, val, _, _, _ = next(setup())
    _, _, group, _ = data()
    center = np.load(CACHE / "emb.npy", mmap_mode="r")[ids].mean(0)
    z = normalize(vectors - center)
    masked = [t.lower().replace(name.lower(), " ") if name else t.lower()
              for t, name in zip(df.text, df.target)]
    tf = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit(group[ids])
    w = tf.transform(masked)
    original = np.array([" ".join(t.lower().split()) for t in df.text])
    df["copy"] = original == group[df.anchor]
    df["val"] = np.isin(original, group[val])
    df["name"] = [bool(n) and n.lower() in t.lower() for t, n in zip(df.text, df.target)]
    print(df.groupby("method")[["copy", "val", "name"]].sum())
    return df, {"cos": z @ z.T, "char": (w @ w.T).toarray()}


def regroup(df, matrices):
    rows = []
    for (block, label), sub in df.groupby(["block", "label"]):
        for l, r in combinations(METHODS, 2):
            a, b = [sub[sub.method == m].sort_values("anchor") for m in (l, r)]
            assert a.anchor.tolist() == b.anchor.tolist() and a.pos.tolist() == b.pos.tolist()
            same = lambda v: np.equal.outer(v.to_numpy(), v.to_numpy())
            in_a, in_b = same(a.row), same(b.row)
            for control in ("all", "no_copy", "names_present"):
                keep = np.ones(len(a), dtype=bool)
                if control == "no_copy":
                    keep = ~(a["copy"].to_numpy() | b["copy"].to_numpy())
                if control == "names_present":
                    keep = a.name.to_numpy() & b.name.to_numpy()
                switch = np.triu((in_a ^ in_b) & np.logical_and.outer(keep, keep), 1)
                assert not (switch & same(a.pos)).any()
                if control == "all":
                    assert (switch & in_a).sum() == (switch & in_b).sum()
                info = dict(block=block, label=label, left=l, right=r, control=control,
                            n=int(switch.sum()))
                for space, m in matrices.items():
                    x, y = m[np.ix_(a.index, a.index)], m[np.ix_(b.index, b.index)]
                    info[space+"_joint"] = mean(np.where(in_a, x, y), switch)
                    info[space+"_apart"] = mean(np.where(in_a, y, x), switch)
                    info[space] = info[space+"_joint"] - info[space+"_apart"]
                rows.append(info)
    pd.DataFrame(rows).to_csv(OUT / "regroup.csv", index=False)


def identical(df, matrices):
    rows = []
    for (block, label), sub in df.groupby(["block", "label"]):
        a, b = [sub[sub.method == m].sort_values(["row", "pos"]) for m in ("random", "repeat")]
        assert len(a) == len(b) == 25
        assert a[["anchor", "row", "pos"]].equals(b[["anchor", "row", "pos"]].set_axis(a.index))
        idx = a.row.to_numpy()
        pos = a.pos.to_numpy()
        copied = a["copy"].to_numpy() | b["copy"].to_numpy()
        for j in range(5):
            mask = np.triu(np.logical_and.outer(idx == j, idx == j), 1)
            # Distinct positions, labels and blocks held fixed. Other request is different.
            null = (idx == j)[:, None] & (idx != j) & (pos[:, None] != pos)
            assert mask.sum() == 10 and null.sum() == 80
            info = dict(block=block, label=label, row=j, copies=copied[idx == j].sum())
            for key, m in matrices.items():
                get = lambda u, v: m[np.ix_(u.index, v.index)]
                within = (get(a, a) + get(b, b)) * .5
                cross = (get(a, b) + get(b, a)) * .5
                info[key+"_within"] = mean(within, mask)
                info[key+"_cross"] = mean(cross, mask)
                info[key] = mean(within-cross, mask)
                info[key+"_control"] = mean(within-cross, null)
            rows.append(info)
    pd.DataFrame(rows).to_csv(OUT / "repeat.csv", index=False)


def report(repeat):
    q = pd.read_csv(OUT / "regroup.csv")
    print(q.groupby(["control", "left", "right"]).agg(
        n=("n", "sum"), joint=("cos_joint", "mean"), apart=("cos_apart", "mean"),
        delta=("cos", "mean"), plus=("cos", lambda s: (s > 0).sum()),
        lexical=("char", "mean"), lex_plus=("char", lambda s: (s > 0).sum())).round(5).to_string())
    if not repeat:
        return
    r = pd.read_csv(OUT / "repeat.csv")
    assert len(r) == 45
    print(r.mean().round(6))
    print("by block")
    print(r.groupby("block")[["cos", "cos_control", "char", "char_control"]].mean().round(5))
    print("by label")
    print(r.groupby("label")[["cos", "char"]].mean().round(5))
    print("wins", (r[["cos", "char"]] > 0).sum())
    print("excluding prompts with copies", len(r[r.copies == 0]), r[r.copies == 0][["cos", "char"]].mean())


if __name__ == "__main__":
    repeat = "--first" not in sys.argv
    if "--summary" not in sys.argv:
        with threadpool_limits(limits=1):
            frame, sims = prepare(repeat)
            regroup(frame, sims)
            if repeat:
                identical(frame, sims)
    report(repeat)
