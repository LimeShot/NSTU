"""Exploratory candidate counts, using only training data and raw v3 labels."""
from collections import Counter
import json
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors
from audit_selection import DATA, LABELS, read, features

def main():
    train = list(read(DATA / "train_no_test_overlap.jsonl"))
    path = DATA / "synthetic_aspect_attr_v3_batch_5.json"
    pool = list(read(path))
    with path.open(encoding="utf8") as f:
        conflict = np.array([x["overall_sentiment"] != x["label"] for x in map(json.loads, f)])
    rng = np.random.default_rng(42)
    real = []
    for y in LABELS:
        rows = [x for x in train if x[-1] == y]
        real.extend(rows[i] for i in rng.choice(len(rows), 500, replace=False))
    labels = np.array([x[-1] for x in real])
    groups = {}
    for mode in [1, 2]:
        vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
        r = vec.fit_transform([features(x, mode) for x in real])
        s = vec.transform([features(x, mode) for x in pool])
        dist, idx = NearestNeighbors(metric="cosine", n_neighbors=20).fit(r).kneighbors(s)
        print("mode",mode,"dense mixed | counts by label | global-target disagreement")
        for k in (10, 20):
            p = np.column_stack([(labels[idx[:, :k]] == y).mean(axis=1) for y in LABELS])
            mix = 1 - (p**2).sum(axis=1)
            dense = dist[:, k-1] <= np.median(dist[:, k-1])
            mixed = mix > np.median(mix)
            groups[mode,k] = 2*dense.astype(int) + mixed
            print("k", k, "median radius and Gini", round(np.median(dist[:,k-1]),4),round(np.median(mix),4))
            for a in [True,False]:
                for b in [True,False]:
                    mask = (dense == a) & (mixed == b)
                    c = Counter(x[-1] for x, use in zip(pool,mask) if use)
                    print(a,b,[c[y] for y in LABELS],round(conflict[mask].mean(),3))
    for i, j in [((1,10),(1,20)),((2,10),(2,20)),((1,10),(2,10)),((1,20),(2,20))]:
        print(i, j, "changed", np.sum(groups[i] != groups[j]))
if __name__ == "__main__":
    main()
