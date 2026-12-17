"""Compute coverage conditional on archived runs. Resample whole messages jointly."""
from references import HERE, DIAG
import numpy as np
import pandas as pd

def evaluate(name,group,choices):
    key="news" if name.startswith("news_") else name.split("_")[1]
    methods={}
    fold_rows=[]
    for d,frame in group.groupby("draw",sort=True):
        prefix=f"{key}_{d}_"
        assert np.array_equal(frame.id.to_numpy(),choices[prefix+"id"])
        scores={c[len(prefix):]:choices[c] for c in choices.files if c.startswith(prefix) and c!=prefix+"id"}
        assert np.array_equal(scores["neutral"][0],frame.rank_vector<=len(frame)//4)
        scores["char_neutral"]=(frame.rank_char.to_numpy()<=len(frame)//4)[None,:]
        for m,mask in scores.items():
            assert np.all(mask.sum(axis=1)==len(frame)//4)
            methods.setdefault(m,[]).append(mask)
            per=100*mask@frame.toward.to_numpy()/frame.toward.sum()
            fold_rows.append(dict(dataset=name,draw=d,method=m,coverage=per.mean()))
    group=group.sort_values("draw",kind="stable")
    y=group.toward.to_numpy()
    results={}
    agg=pd.DataFrame(dict(id=group.id.to_numpy(),events=y))
    for k,masks in methods.items():
        z=np.concatenate(masks,axis=1)
        rate=100*z@y/y.sum()
        agg[k]=z.mean(axis=0)*y
        results[k]=dict(dataset=name,method=k,repeats=len(z),cases=y.sum(),mean=rate.mean(),
                        min_rate=rate.min(),max_rate=rate.max(),sd=rate.std(),
                        all_new=100*(z.mean(axis=0)@group.new.to_numpy())/group.new.sum())
    counts=agg.groupby("id").sum()
    assert len(counts)==(2144 if key=="news" else 3789)
    a=counts.to_numpy(float)
    rng=np.random.default_rng(413310)
    boot=[]
    for _ in range(50):
        ix=rng.integers(0,len(a),size=(100,len(a)))
        w=np.bincount((ix+len(a)*np.arange(100)[:,None]).ravel(),minlength=100*len(a))
        boot.append(w.reshape(100,-1)@a)
    b=pd.DataFrame(np.vstack(boot),columns=counts.columns)
    for k,v in results.items():
        diff=100*(b.neutral-b[k])/b.events
        lo,hi=np.percentile(diff,[2.5,97.5])
        v.update(neutral_minus=results["neutral"]["mean"]-v["mean"],lo=lo,hi=hi)
    return list(results.values()),fold_rows


if __name__=="__main__":
    summaries,folds=[],[]
    with np.load(HERE/"selections.npz") as p:
        for f in ["neural","social","linear","cross"]:
            x=pd.read_csv(DIAG/f"events_{f}.csv.gz")
            for name,g in x.groupby("dataset"):
                rows,extra=evaluate(name,g,p)
                summaries.extend(rows)
                folds.extend(extra)
    tab=pd.DataFrame(summaries)
    ref=pd.read_csv(DIAG/"coverage.csv").query('draw=="all" and method=="vector"').set_index("dataset")
    for row in tab.query('method=="neutral"').itertuples():
        assert abs(row.mean-ref.loc[row.dataset,"toward"])<1e-5
    tab.to_csv(HERE/"comparison.csv",index=False,float_format="%.6f")
    pd.DataFrame(folds).to_csv(HERE/"per_draw.csv",index=False,float_format="%.6f")
    print(tab.pivot(index="dataset",columns="method",values="mean").round(2).to_string())
    print(tab.query('dataset=="news_neural" or (dataset.str.startswith("social") and method in ["mixed","disjoint","cos_diff","full"])').round(2).to_string(index=False))
