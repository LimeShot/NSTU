"""Сравнение архивов без генерации, переобучения и обращения к тесту."""
import os
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "2"
import csv
from collections import defaultdict, Counter
from pathlib import Path
import re
import sys
import unicodedata

import numpy as np
from sklearn.preprocessing import normalize

HERE = Path(__file__).resolve().parent
THESIS = HERE.parents[2]
sys.path.insert(0, str(THESIS / "05_Происхождение" / "Модель"))
from design import read
from probes import check

SEED = 151226


def save(name, rows):
    with (HERE / name).open("w", newline="", encoding="utf-8") as file:
        out = csv.DictWriter(file, fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)


def key_text(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().replace("ё", "е").split())


def tokens(text, aspect=None):
    line = key_text(text)
    if aspect is not None:
        if not aspect.strip():
            return []
        pattern = r"(?<!\w)" + re.escape(key_text(aspect)) + r"(?!\w)"
        line, n = re.subn(pattern, " __target__ ", line)
        if not n:
            return []
    return re.findall(r"\w+", line)


def lex(seqs):
    result = {"n": len(seqs), "words": sum(map(len, seqs))}
    for n in (1, 2, 3):
        counts = Counter(gram for seq in seqs for gram in zip(*(seq[i:] for i in range(n))))
        result[f"d{n}"] = 100 * len(counts) / max(1, counts.total())
    return result


def shared_pairs(rows):
    groups = {v: defaultdict(list) for v in ("v2", "v3")}
    masked = {}
    for i, row in enumerate(rows):
        if not row["origin"]:
            continue
        version = {2: "v2", 1: "v3"}[row["origin"]]
        seq = tokens(row["text"], row["target"])
        if not seq:
            continue
        masked[i] = seq
        groups[version][(*row["match"], len(seq))].append(i)
    keys = sorted(groups["v2"].keys() & groups["v3"].keys())
    rng = np.random.default_rng(SEED)
    for rep in range(20):
        pairs = []
        for k in keys:
            a, b = [rng.permutation(groups[v][k]) for v in groups]
            pairs.extend(zip(a, b))
        yield rep, np.array(pairs), masked


def geometry(ref, y, candidates, labels):
    sim = ref @ ref.T
    np.fill_diagonal(sim, -np.inf)
    threshold = np.partition(sim, -10, axis=1)[:, -10]
    median = np.median(threshold)
    a = threshold < median
    within = candidates @ candidates.T
    np.fill_diagonal(within, -np.inf)
    sim = candidates @ ref.T
    hits = sim >= threshold
    same = labels[:, None] == y[None, :]
    return {"nn_distance": float(np.mean(1 - within.max(axis=1))),
            "sparse_pct": float(100 * np.mean(np.partition(sim, -10, axis=1)[:, -10] < median)),
            "coverage_any_pct": float(100 * hits[:, a].any(axis=0).mean()),
            "coverage_requested_pct": float(100 * (hits & same)[:, a].any(axis=0).mean())}


def main():
    rows = read()
    model = THESIS / "05_Происхождение" / "Модель"
    features = np.load(model / "cache" / (check() + ".npy"), mmap_mode="r")
    assert features.shape == (len(rows), 1024)
    y = np.array([row["y"] for row in rows])
    origin = np.array([row["origin"] for row in rows])
    fold = np.array([row["fold"] for row in rows])
    lex_rows, geo_rows = [], []
    for rep, pairs, masked in shared_pairs(rows):
        left, right = pairs.T
        assert np.array_equal(y[left], y[right])
        for version, idx in zip(("v2","v3"), (left, right)):
            lex_rows.append({"rep": rep, "version": version, **lex([masked[i] for i in idx])})
        assert lex_rows[-1]["words"] == lex_rows[-2]["words"]
        f, repeat = divmod(rep, 5)
        rng = np.random.default_rng(144201 + f*100 + repeat*10)
        ref = np.concatenate([rng.permutation(np.flatnonzero(
            (origin == 0) & (fold != f) & (y == c)))[:500] for c in range(3)])
        assert len(ref) == 1500
        take = np.concatenate([rng.choice(np.flatnonzero(y[left] == c), 150, replace=False)
                               for c in range(3)])
        z = normalize(features.astype(np.float32) - features[ref].astype(np.float32).mean(0))
        for version, idx in zip(("v2","v3"), (left[take], right[take])):
            geo_rows.append({"fold": f, "repeat": repeat, "version": version,
                             **geometry(z[ref], y[ref], z[idx], y[idx])})
    save("lex.csv", lex_rows)
    save("geometry.csv", geo_rows)
    print("По каждому из двух архивов, среднее по 20 подвыборкам")
    for bunch in (lex_rows, geo_rows):
        for v in ("v2","v3"):
            print(v, {k: round(float(np.mean([r[k] for r in bunch if r["version"] == v])), 5)
                      for k in bunch[0] if k not in ("version","rep","fold","repeat")})
    with (HERE.parent / "folds.csv").open() as fp:
        data = [r for r in csv.DictReader(fp) if r["k"] == "10" and r["added"] == "450"]
    for real in ("150","600","1500"):
        for v in ("v2","v3"):
            vals = [float(r["sparse_minus_random"]) for r in data if r["pool"] == v and r["real"] == real]
            print(real, v, round(np.mean(vals), 3), "п. п.")


if __name__ == "__main__":
    main()
