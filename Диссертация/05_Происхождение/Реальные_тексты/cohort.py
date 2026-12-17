"""Inputs and fixed, paired designs. No use of the official test set."""
from pathlib import Path
import hashlib
import json
import re
import sys
import unicodedata
import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "Модель"
sys.path.insert(0,str(BASE))
import design

QFILES = [HERE.parents[1] / "01_Постановка" / "Поиск_темы" / "local" / f"{n}.jsonl"
          for n in ("first", "repeat", "fresh")]
SEED = 879161
GEN = {"deepseek":2, "qwen":3}
ARMS = ["repeat", "deepseek_N", "deepseek_P", "qwen_N", "qwen_P"]
EPOCHS = 3
BS = 30


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def key(text):
    return tuple(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold().replace("ё","е")))


def read(path):
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def samples():
    rows = design.read()
    seen = {key(r["text"]) for r in rows}
    assert len(seen) == len(rows)
    raw = read(design.DATA / design.FILES[0])
    anchors = set()
    for path in QFILES:
        for record in read(path):
            assert record["digest"].startswith("2a654d98e6")
            items = json.loads(record["answer"])["items"]
            assert len(record["anchor"]) == len(items) == 5
            for ix, obj in zip(record["anchor"], items):
                assert raw[ix]["label"] == record["label"]
                anchors.add(key(raw[ix]["context"]["text"]))
                text = " ".join(unicodedata.normalize("NFKC",obj["text"]).split())
                target = " ".join(unicodedata.normalize("NFKC",obj["aspect"]).split())
                token = key(text)
                if not token or token in seen or not target or target not in text:
                    continue
                seen.add(token)
                rows.append(dict(text=text, target=target, y=record["label"], origin=3,
                                 fold=-1, ix=len(rows), match=None))
    assert len(anchors) == 375
    for r in rows:
        r["ok"] = key(r["text"]) not in anchors
    return rows


def split(rows, fold):
    rng = np.random.default_rng(SEED + fold * 71)
    def ids(origin, c):
        return np.array([i for i,r in enumerate(rows) if r["ok"] and r["origin"] == origin
                         and r["fold"] != fold and r["y"] == c],dtype=int)
    real = [rng.permutation(ids(0,c)) for c in range(3)]
    groups = [real[0][:300],real[1][:75],real[2][:75]]
    test = np.array([i for i,r in enumerate(rows) if r["ok"] and not r["origin"] and r["fold"] == fold])
    base = np.concatenate(groups)
    repeats = [rng.permutation(np.tile(g,3)) for g in groups[1:]]
    arms = {"repeat": np.r_[base, repeats[0], repeats[1]]}
    for name, src in GEN.items():
        neg = rng.permutation(ids(src,2))[:225]
        pos = rng.permutation(ids(src,1))[:225]
        arms[name+"_N"] = np.r_[base,repeats[0],neg]
        arms[name+"_P"] = np.r_[base,pos,repeats[1]]
    y = np.array([r["y"] for r in rows])
    orig = np.array([r["origin"] for r in rows])
    ref = {i:ids(i,0) for i in (1,2,3)}
    ref[0] = real[0][300:]
    refs = np.concatenate(list(ref.values()))
    assert not np.any(y[refs]) and not np.intersect1d(test,refs).size
    for arm,a in arms.items():
        assert len(a) == 900 and np.array_equal(y[a],y[arms["repeat"]])
        assert (np.bincount(y[a]) == 300).all()
        assert set(a[orig[a]==0]) == set(base)
        assert not np.intersect1d(a,np.r_[test,refs]).size
        add = a[orig[a]!=0]
        if arm != "repeat":
            assert len(np.unique(add))==len(add)==225
            assert np.all(orig[add]==GEN[arm.split("_")[0]])
            assert np.all(y[add]==(2 if arm.endswith("_N") else 1))
    return arms, test, ref


if __name__ == "__main__":
    rows = samples()
    for f in range(4):
        a,b,c = split(rows, f)
        print(f, len(b), np.bincount([rows[i]["y"] for i in b]), [len(c[i]) for i in range(4)])
