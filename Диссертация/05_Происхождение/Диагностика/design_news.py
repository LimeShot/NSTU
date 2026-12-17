"""Independent news set, fixed before fitting the downstream models."""
import os
for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[name] = "1"
from pathlib import Path
import csv
import hashlib
import sys
import unicodedata
import json
import numpy as np

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "Реальные_тексты"
sys.path.insert(0,str(OLD))
from cohort import SEED, digest, key
import fresh

FILES = {"validation_data_labeled.csv":"e52595886128a46a12f53c174abc8b17347b9e4685e56905d09817c41f5c1252",
         "train_data.csv":"75c443abcdee178b4e2ac2cbdd63179f9202347b9cc49a652e2f164bb8b8a31d"}
DRAWS = range(101,105)
OUT = HERE/"runs"


def normalize(s):
    return " ".join(unicodedata.normalize("NFKC",s).split())


def digest_data(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def rows_and_split(reveal=False):
    """Leave validation labels masked even in the arrays used for fine-tuning."""
    rng = np.random.default_rng(413307)
    rows, seen = [], set()
    for no, (file,sha) in enumerate(FILES.items()):
        assert digest(HERE/file)==sha
        with (HERE/file).open(encoding="utf-8") as fd:
            raw = list(csv.DictReader(fd, delimiter="\t", quoting=csv.QUOTE_NONE))
        for i in rng.permutation(len(raw)):
            a = raw[i]
            text, target = normalize(a["sentence"]), normalize(a["entity"])
            k = key(text)
            if not k or k in seen:
                continue
            seen.add(k)
            label = {0:0,1:1,-1:2}[int(a["label"])] if no or reveal else -100
            rows.append(dict(text=text,target=target,origin=0,y=label,line=int(i)+2,
                             ner=a["entity_tag"],length=len(k),source="news"))
        if not no:
            test = np.arange(len(rows))
    assert len(test)==2144 and len(rows)==4394
    train = np.arange(len(test),len(rows))
    for task in fresh.prompts():
        for i,a in enumerate(fresh.parse(fresh.load(task))):
            text, target = normalize(a["text"]), normalize(a["aspect"])
            k = key(text)
            if k in seen or not k or not target or target not in text:
                continue
            seen.add(k)
            rows.append(dict(text=text,target=target,origin=1,y=task["y"],length=len(k),
                             source=task["id"],line=i))
    y = np.array([a["y"] for a in rows])
    assert np.array_equal(np.bincount(y[train]),[1603,294,353])
    assert np.array_equal(np.bincount(y[4394:]),[288,287,287])
    ref_h = np.random.default_rng(413308).permutation(train[y[train]==0])[:1000]
    ref_s = np.flatnonzero((np.arange(len(rows))>=4394)&(y==0))
    train = np.setdiff1d(train,ref_h)
    assert len(set(map(lambda a:key(a["text"]),rows)))==len(rows)
    return rows, test, ref_h, ref_s, train


def conditions(data, draw):
    rows, test, human, synth, train = data
    rng = np.random.default_rng(SEED + draw*71)
    y = np.array([a["y"] for a in rows])
    origin = np.array([a["origin"] for a in rows])
    groups = [rng.permutation(train[y[train]==c])[:n] for c,n in enumerate([300,75,75])]
    base = np.concatenate(groups)
    pos,neg = (rng.permutation(np.tile(g,3)) for g in groups[1:])
    def aug(c):
        return rng.permutation(np.flatnonzero((origin==1)&(y==c)))[:225]
    arms = dict(R=np.r_[base,pos,neg],N=np.r_[base,pos,aug(2)],P=np.r_[base,aug(1),neg],
                S=np.r_[base,rng.permutation(pos),rng.permutation(neg)])
    for name,ids in arms.items():
        assert not np.intersect1d(ids,np.r_[test,human,synth]).size
        assert np.array_equal(y[ids],y[arms["R"]]) and np.all(np.bincount(y[ids])==300)
        assert set(ids[origin[ids]==0])==set(base)
        assert len(set(ids))==(675 if name in ("N","P") else 450)
    assert np.array_equal(np.sort(arms["S"]),np.sort(arms["R"]))
    return arms


if __name__=="__main__":
    data = rows_and_split()
    print([len(x) for x in data])
    print("Frozen input",digest_data(data[0]))
    for d in DRAWS:
        print(d,{a:len(np.unique(b)) for a,b in conditions(data,d).items()})
