"""Post-hoc control of source pool choice. No downstream predictions used to rank rows."""
from references import HERE, DIAG, news, social, measure, DRAWS, conditions
from diagnose import ranking, fit_score, TfidfVectorizer
from sklearn.preprocessing import normalize
import numpy as np
import pandas as pd

REPS=24
SOURCES={"deepseek":2,"qwen":3,"fresh":4}


def top(x):
    return ranking(x)<=len(x)//4


def detector(x,test,h,s):
    refs=x[np.r_[h,s]]
    center=refs.mean(axis=0)
    return top(fit_score(normalize(refs-center),normalize(x[test]-center),len(h)))


def alternatives(rows,x,test,h,s,pool_h,pool_s,unused_h,unused_s,seed,alt=(),base=None):
    assert not np.intersect1d(test,np.r_[pool_h,pool_s]).size
    assert np.isin(h,unused_h).all() and np.isin(s,unused_s).all()
    assert np.isin(unused_h,pool_h).all() and np.isin(unused_s,pool_s).all()
    def sample(a,b,k):
        rng=np.random.default_rng(k)
        return np.array([detector(x,test,rng.choice(a,len(h),replace=False),
                        rng.choice(b,len(s),replace=False)) for _ in range(REPS)])
    if base is None:
        xt=normalize(x[test])
        real=xt@normalize(x[h]).mean(axis=0)
        synth=xt@normalize(x[s]).mean(axis=0)
        vec=TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5),sublinear_tf=True,min_df=3,max_features=50000)
        tf=vec.fit_transform([rows[i]["text"] for i in np.r_[pool_h,pool_s]])
        te=vec.transform([rows[i]["text"] for i in test])
        base={"neutral":detector(x,test,h,s)[None,:],
              "mixed":sample(pool_h,pool_s,seed),
              "full":detector(x,test,pool_h,pool_s)[None,:],
              "char_full":top(fit_score(tf,te,len(pool_h)))[None,:],
              "cos_diff":top(synth-real)[None,:],
              "human_only":top(-real)[None,:]}
        for name,ss in alt:
            base["swap_"+name]=detector(x,test,h,ss)[None,:]
    return {**base,"disjoint":sample(unused_h,unused_s,seed+9876)}


def blocks():
    data,x=news()
    rows,test,h,s,remain=data
    hs=np.sort(np.r_[h,remain])
    ss=np.flatnonzero([i["origin"] for i in rows])
    assert len(hs)==2250 and len(ss)==862
    base=None
    for d in DRAWS:
        used=np.unique(np.concatenate(list(conditions(data,d).values())))
        pred=alternatives(rows,x,test,h,s,hs,ss,np.setdiff1d(hs,used),np.setdiff1d(ss,used),
                          85721+d,base=base)
        base={k:v for k,v in pred.items() if k!="disjoint"}
        yield "news",d,test,pred
    rows,x,_=social(data,x)
    for d in range(4):
        a,test,ref=measure.extra_split(rows,d)
        used=np.unique(np.concatenate(list(a.values())))
        def pool(k):
            return np.array([i for i,r in enumerate(rows) if r["ok"] and r["origin"]==k and r["fold"]!=d])
        hs=pool(0)
        for tag,k in SOURCES.items():
            ss=pool(k)
            alt=[(n,ref[v]) for n,v in SOURCES.items() if k!=v]
            pred=alternatives(rows,x,test,ref[0],ref[k],hs,ss,
                              np.setdiff1d(hs,used),np.setdiff1d(ss,used),
                              31067+d*257+k*59,alt)
            yield tag,d,test,pred


def main():
    out={}
    for name,d,test,methods in blocks():
        print(name,d,len(test),flush=True)
        prefix=f"{name}_{d}_"
        out[prefix+"id"]=test
        for key,z in methods.items():
            assert z.shape[1]==len(test) and (z.sum(1)==len(test)//4).all()
            out[prefix+key]=z
    np.savez_compressed(HERE/"selections.npz",**out)


if __name__=="__main__":
    main()
