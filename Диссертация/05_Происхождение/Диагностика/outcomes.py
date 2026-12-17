"""Load the immutable predictions, verify paired runs, and compute error indicators."""
from design_news import (HERE, OLD, OUT, DRAWS, SEED, digest, digest_data, rows_and_split, conditions)
from diagnose import scores, ranking, METHODS
import json
import numpy as np
import pandas as pd
from scipy.special import softmax
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression


def verify():
    meta = json.loads((OUT/"frozen.json").read_text())
    for name,expected in meta["code"].items():
        folder = OLD if name in {"retrain.py","cohort.py","fresh.py"} else (
            OLD.parent/"Модель" if name in {"train.py","design.py"} else HERE)
        assert digest(folder/name)==expected, name
    assert digest(HERE/"before.csv")==meta["ranking"]
    if (HERE/"vectors.npy").exists():
        assert digest(HERE/"vectors.npy")==meta["vectors"]
    masked = rows_and_split()
    assert digest_data(masked[0])==meta["data"]
    assert all(masked[0][i]["y"]==-100 for i in masked[1])
    return digest_data(meta)


def neural(exp,d,arms,test):
    p, heads, orders, padding = {},set(),set(),set()
    rng = np.random.default_rng(SEED+71*d+12)
    schedule = np.stack([rng.permutation(900) for _ in range(3)]).reshape(-1,30)
    for a,ids in arms.items():
        with np.load(OUT/f"{d}_{a}.npz") as r:
            assert r["exp"]==exp and r["arm"]==a and r["fold"]==d and r["seed"]==SEED+71*d+12
            assert np.array_equal(r["train"],ids) and np.array_equal(test,r["ids"])
            assert r["loss"].shape==(90,) and np.isfinite(r["loss"]).all()
            assert np.isfinite(r["logits"]).all() and r["logits"].shape==(len(test),3)
            p[a] = softmax(r["logits"].astype(float),axis=1)
            heads.add(str(r["head"]))
            orders.add(str(r["order"]))
            padding.add(r["widths"].tobytes())
    import hashlib
    assert orders=={hashlib.sha256(schedule.tobytes()).hexdigest()}
    assert len(heads)==len(padding)==1
    return p


def linear(rows,arms,test):
    texts = np.array([a["text"]+" [SEP] "+a["target"] for a in rows])
    y = np.array([r["y"] for r in rows])
    result = {}
    for a,ids in arms.items():
        cv = TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5),sublinear_tf=True,min_df=2,max_features=50000)
        model = LogisticRegression(C=5,max_iter=600,tol=1e-6).fit(cv.fit_transform(texts[ids]),y[ids])
        result[a] = model.predict_proba(cv.transform(texts[test]))
    return result


def events(frame, y, p, source, draw):
    out = frame.copy().reset_index(drop=True)
    out["dataset"] = source
    out["draw"] = draw
    out["y"] = y
    out["size"] = len(y)
    out["rank_uncertain"] = ranking(1-p["R"].max(axis=1))
    out["rank_short"] = ranking(-out.length)
    out["rank_long"] = ranking(out.length)
    out["q"] = 1+np.floor((out.rank_vector-1)*4/len(y)).astype(int)
    label = {a:v.argmax(axis=1) for a,v in p.items()}
    for a,lab in label.items():
        out[a] = lab
        out["err_"+a] = (lab!=y).astype(int)
    r,n,b = (label[a] for a in "RNP")
    correct = r==y
    eligible = correct&(y==0)
    out["eligible"] = eligible.astype(int)
    out["toward_n"] = (eligible & (n==2)).astype(int)
    out["toward_p"] = (eligible & (b==1)).astype(int)
    out["toward"] = out.toward_n+out.toward_p
    out["new"] = (correct & (n!=y)).astype(int) + (correct & (b!=y)).astype(int)
    out["new_neutral"] = (y==0)*out.new
    out["other"] = out.new_neutral - out.toward
    out["fixed"] = (~correct & (n==y)).astype(int) + (~correct & (b==y)).astype(int)
    out["net"] = out.new-out.fixed
    out["neg"] = (n==2).astype(int)-(b==2).astype(int)
    out["pos"] = (b==1).astype(int)-(n==1).astype(int)
    out["soft_neg"] = p["N"][:,2]-p["P"][:,2]
    out["soft_pos"] = p["P"][:,1]-p["N"][:,1]
    if "S" in label:
        out["noise"] = (eligible & (label["S"]!=0)).astype(int)
        out["noise_all"] = (correct & (label["S"]!=y)).astype(int)
    assert (out.net==out.err_N+out.err_P-2*out.err_R).all()
    assert (out.other>=0).all()
    return out


def news(model="neural"):
    exp = verify()
    data = rows_and_split()
    rows,test,_,_,_ = data
    pre = pd.read_csv(HERE/"before.csv")
    assert np.array_equal(test,pre.id) and np.array_equal(pre.line,[rows[i]["line"] for i in test])
    labels = rows_and_split(reveal=True)[0]
    y = np.array([labels[i]["y"] for i in test])
    assert np.array_equal(np.bincount(y), [1555,263,326])
    for d in DRAWS:
        arms = conditions(data,d)
        p = neural(exp,d,arms,test) if model=="neural" else linear(rows,arms,test)
        yield events(pre,y,p,"news_"+model,d)


def social():
    """Exploratory reanalysis only. Recalculate all baselines with the same references."""
    import measure
    rows = measure.complete_rows()
    x,exp = measure.features(rows,True)
    prior = pd.read_csv(OLD/"human.csv")
    for d in range(4):
        arms,test,ref = measure.extra_split(rows,d)
        prob = measure.predictions(d,exp,arms,test)
        def pairs(ids):
            return [(rows[i]["text"],rows[i]["target"]) for i in ids]
        for name,src in (("fresh",4),("deepseek",2),("qwen",3)):
            old = prior[(prior["generator"]==name)&(prior.fold==d)].reset_index(drop=True)
            assert np.array_equal(old.id,test)
            meta = old[["id","source","ner","length"]].copy()
            meta["line"] = [rows[i]["ix"]+1 for i in test]
            h,s = ref[0],ref[src]
            pre = scores(x[h],x[s],x[test],pairs(np.r_[h,s]),pairs(test),meta)
            assert np.allclose(old["emb_"+name],pre.vector,atol=1e-7)
            assert np.allclose(old["char_"+name],pre.char,atol=1e-7)
            p = {a:prob[arm]/100 for a,arm in [("N",name+"_N"),("P",name+"_P"),("R","repeat")]}
            yield events(pre,old.y.to_numpy(),p,"social_"+name,d)


def save(model):
    frames = social() if model=="social" else news(model)
    df = pd.concat(frames,ignore_index=True)
    df.to_csv(HERE/("events_"+model+".csv.gz"),index=False,float_format="%.9f",
              compression={"method":"gzip","compresslevel":5,"mtime":0})
    print(model,df.groupby("dataset")[["toward_n","toward_p","new","fixed"]].sum())


if __name__=="__main__":
    import sys
    for name in (sys.argv[1:] or ["linear","social","neural"]):
        assert name in ["linear","social","neural"]
        save(name)
