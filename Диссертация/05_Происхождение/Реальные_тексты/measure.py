"""Evaluate the paired shifts on human texts only. All probabilities in percentage points."""
import os
for k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[k] = "1"
from cohort import HERE, BASE, SEED, GEN, ARMS, QFILES, digest, samples, split
from addition import OUT, extra_meta, extra_split, complete_rows
from probes import check
import numpy as np
from scipy.special import softmax
from scipy.stats import spearmanr
from sklearn.linear_model import LogisticRegression
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize
from sklearn.metrics import f1_score
import pandas as pd
import json
import hashlib
import argparse

RUN = HERE/"runs"
SOURCES = {"v3":1, **GEN, "fresh":4}


def fingerprint(meta):
    return hashlib.sha256(json.dumps(meta,sort_keys=True).encode()).hexdigest()


def features(rows, extra):
    meta = json.loads((RUN/"info.json").read_text())
    assert meta["features"] == check()
    assert meta["code"] == {p.name:digest(p) for p in (HERE/"cohort.py", HERE/"retrain.py", *QFILES)}
    exp = {RUN:fingerprint(meta)}
    files = [(RUN, "qwen",3)]
    if extra:
        info = json.loads((OUT/"info.json").read_text())
        assert info == extra_meta()
        exp[OUT] = fingerprint(info)
        files.append((OUT,"fresh",4))
    x0 = np.load(BASE/"cache"/(meta["features"]+".npy"))
    x = np.full((len(rows),x0.shape[1]),np.nan)
    x[:len(x0)] = x0
    for folder, name, src in files:
        with np.load(folder/(name+"_neutral.npz")) as r:
            assert r["exp"] == exp[folder]
            assert np.array_equal(r["ids"],[i for i,a in enumerate(rows) if a["origin"]==src and a["y"]==0])
            x[r["ids"]] = r["x"]
    return x,exp


def score(x, rows, train_h, train_s, test, char):
    train = np.r_[train_h,train_s]
    y = np.r_[np.zeros(len(train_h)),np.ones(len(train_s))]
    assert not np.intersect1d(test,train).size and all(rows[i]["y"]==0 for i in train)
    if char:
        cv = TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5),sublinear_tf=True,min_df=3,max_features=50000)
        a = cv.fit_transform([rows[i]["text"] for i in train])
        b = cv.transform([rows[i]["text"] for i in test])
    else:
        center = x[train].mean(axis=0)
        a = normalize(x[train]-center)
        b = normalize(x[test]-center)
    model = LogisticRegression(C=5, class_weight="balanced", max_iter=600, tol=1e-6).fit(a,y)
    return model.decision_function(b)


def predictions(fold,exp,arms,test):
    out, heads, orders, padding = {},set(),set(),{}
    for arm, ids in arms.items():
        folder = OUT if arm.startswith("fresh") else RUN
        with np.load(folder/f"{fold}_{arm}.npz") as r:
            assert r["exp"]==exp[folder] and r["arm"]==arm and r["seed"]==SEED+71*fold+12
            assert np.array_equal(r["train"],ids) and np.array_equal(test,r["ids"])
            assert not np.intersect1d(ids,test).size and len(r["loss"])==90 and np.isfinite(r["loss"]).all()
            assert np.isfinite(r["logits"]).all()
            out[arm] = 100*softmax(r["logits"].astype(float),axis=1)
            heads.add(str(r["head"]))
            orders.add(str(r["order"]))
            padding[arm] = r["widths"]
    assert len(heads)==len(orders)==1
    assert all(np.array_equal(padding["repeat"], padding[k]) for k in ARMS)
    if "fresh_N" in arms:
        assert np.array_equal(padding["fresh_N"], padding["fresh_P"])
    return out


def evaluate(extra=True, partial=False):
    rows = complete_rows() if extra else samples()
    x,exp = features(rows,extra)
    parts, quality = [], []
    for f in range(4):
        if partial and not ((OUT/f"{f}_fresh_P.npz") if extra else (RUN/f"{f}_qwen_P.npz")).exists():
            continue
        arms,test,ref = (extra_split if extra else split)(rows,f)
        assert all(rows[i]["origin"]==0 and rows[i]["ok"] and rows[i]["fold"]==f for i in test)
        preds = predictions(f,exp,arms,test)
        meta = pd.DataFrame([rows[i]["match"] for i in test],columns=["y","source","ner","length"])
        meta["id"] = test
        meta["fold"] = f
        for arm,p in preds.items():
            quality.append(dict(fold=f,arm=arm,n=len(test),macro=100*f1_score(meta.y,p.argmax(1),average="macro")))
        for name,src in SOURCES.items():
            if src not in ref:
                continue
            for char in (False,True):
                meta[("char_" if char else "emb_")+name] = score(x,rows,ref[0],ref[src],test,char)
        for name in (["deepseek","qwen","fresh"] if extra else ["deepseek","qwen"]):
            s = meta.copy()
            s["generator"] = name
            for sym,arm in [("N",name+"_N"),("P",name+"_P"),("R","repeat")]:
                p = preds[arm]
                s[sym+"neg"],s[sym+"pos"],s[sym+"neu"] = p[:,2],p[:,1],p[:,0]
                s[sym+"minus"] = 100*(p.argmax(1)==2).astype(int)
                s[sym+"plus"] = 100*(p.argmax(1)==1).astype(int)
            s["dn"] = s.Nneg-s.Pneg
            s["dp"] = s.Ppos-s.Npos
            s["dminus"] = s.Nminus-s.Pminus
            s["dplus"] = s.Pplus-s.Nplus
            s["dn_base"] = s.Nneg-s.Rneg
            s["dp_base"] = s.Ppos-s.Rpos
            s["avg"] = (s.dn+s.dp)/2
            s["hard"] = (s.dminus+s.dplus)/2
            parts.append(s)
    frame = pd.concat(parts,ignore_index=True)
    if not partial:
        for name,g in frame.groupby("generator"):
            assert g.id.nunique()==len(g)==3789 and (g.y==0).sum()==1723
    return frame,pd.DataFrame(quality)


def groups(g, detector, mode):
    if mode == "quarter":
        ids = np.argsort(g[detector].values,kind="stable")
        n = len(g)//4
        return ids[:n],ids[-n:]
    cells = [g.source,g.ner,(g.length-1)//5]
    if mode=="base":
        cells.append((g.Rneu/25).astype(int).clip(upper=3))
    pairs = []
    for _,indices in g.groupby(cells).indices.items():
        seq = indices[np.argsort(g[detector].values[indices],kind="stable")]
        k = len(seq)//2
        if k:
            pairs.extend(zip(seq[:k],seq[::-1][:k]))
    low,high = np.array(pairs).T
    return low,high


MEASURES = ["dn","dp","dminus","dplus","dn_base","dp_base","avg","hard",
            "Nminus","Pminus","Rminus","Nplus","Pplus","Rplus","Nneg","Pneg","Rneg","Npos","Ppos","Rpos"]


def summarize(frame):
    sections = []
    for (gen,f),g in frame[frame.y==0].groupby(["generator","fold"]):
        g = g.reset_index(drop=True)
        for tag in [v for v in g.columns if v.startswith(("emb_","char_"))]:
            for mode in ("quarter","strata","base"):
                low,high = groups(g,tag,mode)
                rec = dict(generator=gen,fold=f,detector=tag,mode=mode,n=len(low),
                           rho=spearmanr(g.dn,g[tag]).statistic)
                for col in MEASURES:
                    a,b = g[col].values[low].mean(),g[col].values[high].mean()
                    rec.update({col+"_lo":a,col+"_hi":b,col:b-a})
                sections.append(rec)
    return pd.DataFrame(sections)


def own(table):
    return table[table.detector=="emb_"+table.generator]


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base",action="store_true")
    parser.add_argument("--preview",action="store_true")
    args = parser.parse_args()
    frame,quality = evaluate(not args.base,args.preview)
    s = summarize(frame)
    if not args.preview and not args.base:
        for name,t in (("human",frame),("macro",quality),("contrasts",s)):
            t.to_csv(HERE/(name+".csv"),index=False,float_format="%.8f")
    cols = ["dn_lo","dn_hi","dn","dp","dminus","dplus","dn_base","dp_base","rho"]
    print(own(s).query("mode=='quarter'").set_index(["generator","fold"])[cols].round(2).to_string())
    print(own(s).groupby(["generator","mode"])[cols].mean().round(2).to_string())
    print(s.query("mode=='quarter'").pivot_table(index="generator",columns="detector",values="dn").round(2).to_string())
