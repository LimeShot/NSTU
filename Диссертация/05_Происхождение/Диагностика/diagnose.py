"""Scoring uses disjoint neutral reference samples and unlabeled candidate texts."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import normalize
from sklearn.feature_extraction.text import TfidfVectorizer

METHODS = ["vector","lengths","metadata","char","cosine"]


def ranking(score):
    """1-based ranks. The same random tie break is used for every method."""
    score = np.asarray(score)
    assert np.isfinite(score).all()
    order = np.lexsort((np.random.default_rng(413309).permutation(len(score)),-score))
    return np.argsort(order)+1


def fit_score(a,b,n_h):
    y = (np.arange(a.shape[0])>=n_h).astype(int)
    model = LogisticRegression(C=5, class_weight="balanced", max_iter=600, tol=1e-6).fit(a,y)
    return model.decision_function(b)


def strata(meta):
    return [meta.source,meta.ner,np.digitize(meta.length,[6,11,16,21,26,31,41])]


def scores(x_h,x_s,x_eval,ref_text,eval_text,meta):
    """Arrays contain embeddings only. Text lists contain (sentence, target) pairs."""
    assert len(x_h)+len(x_s)==len(ref_text) and len(x_eval)==len(eval_text)==len(meta)
    assert set(meta.columns)=={"id","line","source","ner","length"}
    x = np.concatenate((x_h,x_s),axis=0).astype(float)
    center = x.mean(axis=0)
    out = meta.copy().reset_index(drop=True)
    out["vector"] = fit_score(normalize(x-center),normalize(x_eval-center),len(x_h))
    out["cosine"] = normalize(x_eval.astype(float)) @ normalize(x_s.astype(float)).mean(axis=0)
    # Word counts as bins, to allow for an interval instead of a linear trend.
    def lengths(pairs):
        return np.array([[min(len(s.split()),40),min(len(t.split()),5)] for s,t in pairs])
    def bins(pairs):
        n = lengths(pairs)
        return np.c_[np.eye(41)[n[:,0]], np.eye(6)[n[:,1]]]
    out["lengths"] = fit_score(bins(ref_text),bins(eval_text),len(x_h))
    cv = TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5),sublinear_tf=True,min_df=3,max_features=50000)
    out["char"] = fit_score(cv.fit_transform([a[0] for a in ref_text]),
                            cv.transform([a[0] for a in eval_text]),len(x_h))
    g = out.groupby(strata(out))["vector"]
    rest = (out.vector.sum()-out.vector)/(len(out)-1)
    out["metadata"] = (g.transform("sum")-out.vector+10*rest)/(g.transform("size")-1+10)
    for name in METHODS:
        out["rank_"+name] = ranking(out[name])
    return out


def predict(data,x):
    rows, test, h, s, _ = data
    assert all(rows[i]["y"]==-100 for i in test)
    assert all(rows[i]["y"]==0 for i in np.r_[h,s])
    def pairs(ids):
        return [(rows[i]["text"],rows[i]["target"]) for i in ids]
    meta = pd.DataFrame([dict(id=i,**{k:rows[i][k] for k in ("line","source","ner","length")}) for i in test])
    return scores(x[h],x[s],x[test],pairs(np.r_[h,s]),pairs(test),meta)
