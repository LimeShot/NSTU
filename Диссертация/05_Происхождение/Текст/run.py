"""Text-only origin tests. Run from repository root with Paper/.venv/bin/python -B."""
import os
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[key] = "2"
import csv
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
import numpy as np
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import roc_auc_score, balanced_accuracy_score, f1_score
from sklearn.pipeline import FeatureUnion, make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVC

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[2] / "Paper/data"
SOURCES = {"real":"train_no_test_overlap.jsonl",
           "v3":"synthetic_aspect_attr_v3_batch_5.json",
           "v2":"synthetic_aspect_attr_v2_batch_5.json",
           "static5":"synthetic_basic_aspect_static5_v2.json",
           "basic":"synthetic_basic_aspect_v1.json"}
Y = ("neutral","positive","negative")
FOLDS = 5
SEED = 150324

@dataclass(frozen=True)
class Item:
    pool: str
    i: int
    text: str
    words: str
    masked: str
    label: str
    source: str
    ner: str

def normalize(s):
    return " ".join(unicodedata.normalize("NFKC",s).split())

def lexical(s):
    return " ".join(re.findall(r"\w+",s.casefold().replace("ё","е")))

def rows(pool):
    path = DATA / SOURCES[pool]
    with path.open(encoding="utf-8") as f:
        data = [json.loads(s) for s in f if s.strip()]
    idx = np.arange(len(data))
    if pool == "real":
        # With multiple targets keep one uniformly chosen eligible row of the message.
        np.random.default_rng(SEED).shuffle(idx)
    else:
        assert len(data)==4500
        assert all(len(set(r["label"] for r in data[i:i+1500]))==1 for i in range(0,4500,1500))
        assert set(r["generator_model"] for r in data)=={"deepseek/deepseek-v4-flash"}
    out, seen, seen_mask = [], set(), set()
    for i in idx:
        rec = data[i]
        t = normalize(rec["context"]["text"] if pool=="real" else rec["text"])
        a = normalize(rec["aspect"]["text"])
        s, hits = re.subn(r"(?<!\w)" + re.escape(a) + r"(?!\w)", "цельтекста", t, flags=re.I)
        if hits!=1:
            continue
        w, mask = lexical(t), lexical(s)
        if w in seen or mask in seen_mask or mask=="цельтекста":
            continue
        seen.add(w)
        seen_mask.add(mask)
        label = Y[rec["label"]] if pool=="real" else rec["label"]
        assert label in Y and rec["aspect"]["ner"] in ("PER","ORG")
        out.append(Item(pool,int(i),t,w,mask,label,rec.get("source"),rec["aspect"]["ner"]))
    print(pool,len(data),len(out),dict(Counter(x.label for x in out)),flush=True)
    return out

def groups(items, mode):
    d = defaultdict(list)
    for x in items:
        key = (x.label,)
        if mode=="matched":
            key += (x.source,x.ner,len(x.masked.split()))
        d[key].append(x)
    return d

def partition(corpus):
    rng = np.random.default_rng(SEED+1)
    folds = []
    real_folds = {x:i%FOLDS for i,x in enumerate(rng.permutation(corpus["real"]))}
    for fold in range(FOLDS):
        tr={"real":[x for x in corpus["real"] if real_folds[x]!=fold]}
        te={"real":[x for x in corpus["real"] if real_folds[x]==fold]}
        # Hold out contiguous blocks per label. Four rows on each side are
        # excluded from training in case a request generated 5 adjacent texts.
        lo,hi = 300*fold,300*(fold+1)
        tr["v3"]=[x for x in corpus["v3"] if x.i%1500 < lo-4 or x.i%1500 >= hi+4]
        for pool in SOURCES:
            if pool!="real":
                te[pool]=[x for x in corpus[pool] if lo <= x.i%1500 < hi]
        train = tr["real"]+tr["v3"]
        for view in ("text","words","masked"):
            used = set(getattr(x,view) for x in train)
            assert len(used)==len(train)
            for items in te.values():
                assert used.isdisjoint(getattr(x,view) for x in items)
        folds.append((tr,te))
    return folds

def paired(part, mode, pools, rng):
    # Match each synthetic pool to the *same* held-out real data in transfer tests.
    bins=[groups(part[pool],mode) for pool in pools]
    result={pool:[] for pool in pools}
    for k in sorted(bins[0]):
        n=min(len(b.get(k,[])) for b in bins)
        if n>0:
            for pool,b in zip(pools,bins):
                result[pool].extend(b[k][j] for j in rng.choice(len(b[k]),n,replace=False))
    assert len(result["real"])>0
    return result

def surface(t):
    return [len(t),len(t.split()),len(re.findall(r"\w+",t)),
            sum(c.isdigit() for c in t),sum(c.isupper() for c in t),
            len(re.findall(r"[a-zA-Z]",t)),sum(c in ".,;:!?…()[]—-«»" for c in t),
            t.endswith("."),t.startswith(("«",'"',"-","—")),t[:1].isupper(),
            *[t.count(ch) for ch in (",",".","!","?",":","(",")","—","-","«","»",'"',"@","#","…")]]
    
def texts(pts,view):
    return np.array([surface(x.text) for x in pts]) if view=="surface" else [getattr(x,view) for x in pts]

def fit(tr, view):
    pts=tr["real"]+tr["v3"]
    y = np.array([x.pool!="real" for x in pts],int)
    assert np.mean(y)==0.5
    clf = LinearSVC(C=1.,dual="auto",random_state=SEED,max_iter=4000)
    if view=="surface":
        transform=StandardScaler()
    else:
        transform=FeatureUnion([
            ("w",TfidfVectorizer(token_pattern=r"(?u)\b\w+\b",ngram_range=(1,2),min_df=2,sublinear_tf=True,dtype=np.float32)),
            ("c",TfidfVectorizer(analyzer="char",ngram_range=(3,5),min_df=3,sublinear_tf=True,dtype=np.float32))])
    model=make_pipeline(transform,clf).fit(texts(pts,view),y)
    return model

def evaluate(model,view,ev,pool,fold,mode,ntrain):
    pts=ev["real"]+ev[pool]
    n=len(ev["real"])
    assert len(pts)==2*n
    assert Counter({k:len(v) for k,v in groups(ev["real"],mode).items()})==Counter({k:len(v) for k,v in groups(ev[pool],mode).items()})
    z=model.decision_function(texts(pts,view))
    y=np.arange(2*n)>=n
    pred=z>0
    recs=[]
    for group in ("all",*Y):
        sel=np.array([group=="all" or x.label==group for x in pts])
        assert y[sel].mean()==.5
        recs.append(dict(fold=fold,mode=mode,view=view,pool=pool,group=group,train=ntrain,
                         heldout=int(sum(sel)),balanced_accuracy=balanced_accuracy_score(y[sel],pred[sel]),
                         auc=roc_auc_score(y[sel],z[sel]),macro_f1=f1_score(y[sel],pred[sel],average="macro"),
                         real_recall=float((~pred[sel & ~y]).mean()),synthetic_recall=float(pred[sel & y].mean())))
    return recs

def save(name,rs):
    with (HERE/name).open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rs[0].keys())
        w.writeheader()
        w.writerows(rs)

def summary(rs):
    rows=defaultdict(list)
    for r in rs:
        rows[(r["mode"],r["view"],r["pool"],r["group"])].append(r)
    for key,vals in rows.items():
        assert len(vals)==FOLDS
        row=dict(zip(("mode","view","pool","group"),key))
        row["train_mean"]=np.mean([r["train"] for r in vals])
        row["heldout_total"]=sum(r["heldout"] for r in vals)
        for k in ("balanced_accuracy","auc","macro_f1","real_recall","synthetic_recall"):
            row[k]=round(np.mean([r[k] for r in vals]),6)
        for k,fn in [("min",min),("max",max)]:
            row[k+"_accuracy"]=round(fn(r["balanced_accuracy"] for r in vals),6)
        yield row

def main():
    print(sys.version,sklearn.__version__,np.__version__,flush=True)
    corpus={p:rows(p) for p in SOURCES}
    folds=partition(corpus)
    rs=[]
    for mode in ("balanced","matched"):
        for fold,(t,e) in enumerate(folds):
            rng=np.random.default_rng(SEED+100*fold+(mode=="matched"))
            pools=tuple(SOURCES) if mode=="balanced" else ("real","v3","v2")
            tr=paired(t,mode,("real","v3"),rng)
            # Strict primary test maximizes overlap for v3; evaluate v2 separately if matched.
            test=paired(e,mode,pools if mode=="balanced" else ("real","v3"),rng)
            alt=paired(e,mode,("real","v2"),rng) if mode=="matched" else test
            for view in ("surface","text","masked"):
                m=fit(tr,view)
                for pool in pools[1:]:
                    ev=alt if pool=="v2" else test
                    scores=evaluate(m,view,ev,pool,fold,mode,2*len(tr["real"]))
                    rs.extend(scores)
                    print(mode,fold,view,pool,scores[0]["train"],scores[0]["heldout"],
                          round(scores[0]["balanced_accuracy"],4),round(scores[0]["auc"],4),flush=True)
    save("folds.csv",rs)
    save("summary.csv",list(summary(rs)))
    save("inputs.csv",[dict(pool=p,file=v,sha256=hashlib.sha256((DATA/v).read_bytes()).hexdigest()) for p,v in SOURCES.items()])

if __name__=="__main__":
    main()
