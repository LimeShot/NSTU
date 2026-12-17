"""Exploratory controls: both representations see the target, generator pools of equal size."""
from references import HERE, DIAG, news, social, measure
from compare import detector, fit_score, top, TfidfVectorizer, SOURCES, REPS
import pandas as pd
import numpy as np


def with_target(rows,test,h,s):
    def pairs(ids):
        return [rows[i]["text"]+" [SEP] "+rows[i]["target"] for i in ids]
    tf=TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5),sublinear_tf=True,min_df=3,max_features=50000)
    return top(fit_score(tf.fit_transform(pairs(np.r_[h,s])),tf.transform(pairs(test)),len(h)))


def get_groups():
    data,x=news()
    rows,test,h,s,_=data
    yield "news",None,test,with_target(rows,test,h,s),{}
    rows,x,_=social(data,x)
    for d in range(4):
        _,test,ref=measure.extra_split(rows,d)
        h=ref[0]
        picks={}
        for tag,k in SOURCES.items():
            rng=np.random.default_rng(81471+17*d+131*k)
            assert len(ref[k])>=288
            if len(ref[k])==288:
                picks[tag]=detector(x,test,h,ref[k]).astype(float)
            else:
                picks[tag]=np.mean([detector(x,test,h,rng.choice(ref[k],288,replace=False))
                                    for _ in range(REPS)],axis=0)
        for tag,k in SOURCES.items():
            yield tag,d,test,with_target(rows,test,h,ref[k]),picks


def paired(z,a,b=None):
    rng=np.random.default_rng(413310)
    tab=z.groupby("id").sum().to_numpy(float)
    def rate(m):
        return 100*m[:,1]/m[:,0]
    def delta(m):
        return rate(m)-100*m[:,3]/m[:,2]
    base=tab.sum(axis=0,keepdims=True)
    stats=[]
    for _ in range(50):
        ix=rng.integers(0,len(tab),size=(100,len(tab)))
        w=np.bincount((ix+len(tab)*np.arange(100)[:,None]).ravel(),minlength=100*len(tab))
        stats.append(delta(w.reshape(100,-1)@tab))
    l,u=np.percentile(np.concatenate(stats),[2.5,97.5])
    return dict(first=a,second=b,score1=rate(base)[0],score2=rate(base[:,2:])[0],
                diff=delta(base)[0],lo=l,hi=u)


def contrast(df,a,b):
    return paired(pd.DataFrame(dict(id=df.id,a=df.toward,x=df[a]*df.toward,
                   b=df.toward,y=df[b]*df.toward)),a,b)


def main():
    prepared=list(get_groups())
    results=[]
    for source in ["news",*SOURCES]:
        pair=[]
        for label in (["neural","linear"] if source=="news" else ["social","cross"]):
            table=pd.read_csv(DIAG/f"events_{label}.csv.gz")
            key=("news_"+label if source=="news" else ("social_" if label=="social" else "tfidf_")+source)
            parts=[]
            for tag,d,test,tc,other in prepared:
                if tag!=source:
                    continue
                rows=table[table.dataset==key]
                if d is not None:
                    rows=rows[rows.draw==d]
                for _,df in rows.groupby("draw"):
                    f=df[["draw","id","toward"]].copy()
                    assert np.array_equal(f.id,test)
                    f["vector"]=(df.rank_vector<=len(test)//4).astype(float)
                    f["char_target"]=tc.astype(float)
                    for k,v in other.items():
                        f[k]=v
                    parts.append(f)
            z=pd.concat(parts,ignore_index=True)
            results.append(dict(dataset=key,**contrast(z,"vector","char_target")))
            if source!="news" and label=="social":
                for m in SOURCES:
                    if m!=source:
                        results.append(dict(dataset=key,**contrast(z,source,m)))
            pair.append(z)
        a,b=pair
        assert np.array_equal(a[["id","draw","vector","char_target"]],b[["id","draw","vector","char_target"]])
        v=a.vector-a.char_target
        z=pd.DataFrame(dict(id=a.id,e1=a.toward,m1=a.toward*v,e2=b.toward,m2=b.toward*v))
        results.append(dict(dataset=source+"_interaction",**paired(z,"neural_gap","linear_gap")))
    out=pd.DataFrame(results)
    out.to_csv(HERE/"matching.csv",index=False,float_format="%.6f")
    print(out.round(2).to_string(index=False))


if __name__=="__main__":
    main()
