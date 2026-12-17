"""Fixed folds of unique texts. Exact matching within original label and metadata."""
from collections import defaultdict
from pathlib import Path
from hashlib import sha256
import json
import re
import unicodedata
import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[2] / "Paper" / "data"
FILES = ["train_no_test_overlap.jsonl", "synthetic_aspect_attr_v3_batch_5.json",
         "synthetic_aspect_attr_v2_batch_5.json"]
LABELS = ["neutral", "positive", "negative"]
FOLDS = 4
N = 200
SEED = 68435
ARMS = {"equal":0., "neg80":.6, "pos80":-.6, "placebo":.6}
REV = "5192d064ca6ac67c14c40e017ce41612e010f05f"


def digest():
    return [sha256((DATA / f).read_bytes()).hexdigest() for f in FILES]


def read():
    rows, seen = [], set()
    rng = np.random.default_rng(SEED)
    for origin, file in enumerate(FILES):
        with (DATA / file).open() as fp:
            raw = [json.loads(s) for s in fp if s.strip()]
        # A representative target is chosen before splitting multi-target texts.
        for ix in rng.permutation(len(raw)):
            r = raw[ix]
            text = " ".join(unicodedata.normalize("NFKC",r.get("context",r)["text"]).split())
            key = tuple(re.findall(r"\w+", text.casefold().replace("ё","е")))
            if key in seen or not key:
                continue
            seen.add(key)
            y = LABELS.index(r["label"]) if origin else int(r["label"])
            attr = r["aspect"]
            rows.append(dict(text=text, target=" ".join(attr["text"].split()),
                             y=y, origin=origin, ix=int(ix),
                             match=(y, r["source"], attr["ner"], len(key))))
    # Keep neighbouring synthetic rows together where possible. No explicit prompt ID.
    for origin in range(len(FILES)):
        group_size = 25 if origin else 1
        for y in range(3):
            block = [r for r in rows if r["origin"] == origin and r["y"] == y]
            groups = sorted(set(r["ix"]//group_size for r in block))
            which = {g:i%FOLDS for i,g in enumerate(rng.permutation(groups))}
            for r in block:
                r["fold"] = which[r["ix"]//group_size]
    return rows


def match(rows, fold, origin, train, rng):
    # Each i-th real text is matched to the i-th synthetic text.
    buckets = defaultdict(lambda: [[], []])
    for i,r in enumerate(rows):
        if r["origin"] in (0,origin) and (r["fold"] != fold) == train:
            buckets[r["match"]][int(r["origin"]>0)].append(i)
    pairs = [[] for _ in LABELS]
    for key,(a,b) in buckets.items():
        pairs[key[0]].extend(zip(rng.permutation(a),rng.permutation(b)))
    if train:
        assert min(map(len,pairs)) >= N
    k = N if train else min(map(len,pairs))
    return np.array([rng.permutation(p)[:k] for p in pairs])


def make(rows, fold):
    rng = np.random.default_rng(SEED + 200 + fold)
    train = match(rows, fold, 1, True, rng)
    test = match(rows, fold, 1, False, rng)
    other = match(rows, fold, 2, False, rng)
    real = np.array([i for i,r in enumerate(rows) if r["fold"]==fold and r["origin"]==0])
    assert not set(train.flat) & (set(test.flat)|set(other.flat)|set(real))
    assert set(test[...,0].flat) <= set(real)
    for data in (train, test, other):
        assert len(set(data.flat)) == data.size
        for a,b in data.reshape(-1,2):
            assert rows[a]["match"]==rows[b]["match"] and not rows[a]["origin"] and rows[b]["origin"]
    return dict(train=train, matched=test, transfer=other, real=real)


def weight(arm,fold):
    # Layout [neutral, positive, negative] x N pairs x [real, synthetic].
    y = np.array([0,-1,1])[:,None,None]
    sign = np.broadcast_to(np.array([-1,1]),(3,N,2)).copy()
    if arm == "placebo":
        rng = np.random.default_rng(SEED+400+fold)
        for group in sign:
            group[rng.permutation(N)[:N//2]] *= -1
    w = 1 + ARMS[arm]*y*sign
    assert np.allclose(w.mean(axis=(1,2)),1) and np.allclose(w.mean(axis=(0,1)),1)
    if arm=="placebo":
        assert np.allclose(w.mean(axis=1),1)
    return w.ravel().astype("f")


if __name__=="__main__":
    rows = read()
    tests = []
    print([sum(r["origin"]==j for r in rows) for j in range(3)])
    for fold in range(FOLDS):
        d = make(rows, fold)
        print(fold,{k:x.shape for k,x in d.items()})
        tests.extend(d["real"])
        for arm in ARMS:
            print(arm, weight(arm,fold).reshape(3,N,2).mean(axis=1).round(2).tolist())
    assert len(set(tests))==len(tests)==sum(r["origin"]==0 for r in rows)
