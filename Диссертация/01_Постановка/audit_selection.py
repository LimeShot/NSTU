"""Exploratory lexical diagnostics. Run with numpy and scikit-learn. No test data."""
import json
from pathlib import Path
from collections import Counter, defaultdict
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

DATA = Path(__file__).resolve().parents[2] / "Paper/data"
LABELS = ["neutral", "positive", "negative"]


def read(path):
    def norm(s):
        return " ".join(s.lower().split())
    with path.open(encoding="utf8") as f:
        for line in f:
            x = json.loads(line)
            a = x["aspect"]
            y = x["label"]
            yield (norm(x.get("text") or x["context"]["text"]), norm(a["text"]),
                   a["ner"], LABELS[y] if isinstance(y, int) else y)


def features(row, mode):
    t, name = row[:2]
    return [t, t + " " + name, t.replace(name, "цель")][mode]


def select(sim, limit):
    best = np.zeros(len(sim))
    picks = set()
    for _ in range(limit):
        gains = np.maximum(sim - best[:, None], 0).sum(axis=0)
        i = gains.argmax()
        if gains[i] <= 0:
            break
        picks.add(i)
        best = np.maximum(best, sim[:, i])
    return picks


def audit(real, pool):
    stats = []
    for mode in range(3):
        vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
        r = vec.fit_transform([features(x, mode) for x in real])
        s = vec.transform([features(x, mode) for x in pool])
        sim = (r @ s.T).toarray()
        rr = (r @ r.T).toarray()
        np.fill_diagonal(rr, -np.inf)
        threshold = np.partition(rr, -5, axis=1)[:, -5]
        binary = sim > threshold[:, None]
        nearest = [pool[i] for i in sim.argmax(axis=1)]
        stats.append((sum(x[1] == y[1] for x,y in zip(real, nearest)),
                      sum(x[2] == y[2] for x,y in zip(real, nearest)),
                      int(binary.any(axis=1).sum()), len(select(binary.astype(float), 500)),
                      select(sim, 100)))
    return stats


if __name__ == "__main__":
    train = list(read(DATA / "train_no_test_overlap.jsonl"))
    groups = defaultdict(list)
    for t, a, n, y in train:
        groups[t].append((a, y))
    print("texts, multiple names, mixed labels, opposite polarities")
    multi = [g for g in groups.values() if len(set(a for a,y in g)) > 1]
    print(len(groups), len(multi), sum(len(set(y for a,y in g)) > 1 for g in multi),
          sum({"positive","negative"} <= set(y for a,y in g) for g in multi))
    print(Counter((y,n) for t,a,n,y in train))
    rng = np.random.default_rng(42)
    samples = {}
    for y in LABELS:
        rows = [x for x in train if x[-1] == y]
        samples[y] = [rows[i] for i in rng.choice(len(rows), 500, replace=False)]
    print("mode, top1 same name/type, coverable, positive binary steps, continuous picks, shared with text (sum over classes)")
    for file in sorted(DATA.glob("synthetic*aspect*.json")):
        pool = list(read(file))
        print(file.name, len(pool), len(set(x[0] for x in pool)), "unique texts")
        results = [audit(samples[y], [x for x in pool if x[-1] == y]) for y in LABELS]
        for j, mode in enumerate(["text", "append", "mask"]):
            print(mode, *[sum(row[j][i] for row in results) for i in range(4)],
                  sum(len(row[j][4]) for row in results),
                  sum(len(row[j][4] & row[0][4]) for row in results))
