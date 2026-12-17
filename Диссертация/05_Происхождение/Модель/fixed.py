"""Post hoc check. Same 1200 examples for every treatment, weighted linear fits."""
import os
for key in ["OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"]:
    os.environ[key]="2"
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import normalize
from sklearn.metrics import f1_score
from design import HERE, SEED, FOLDS, make, read, weight, ARMS
from probes import check


def run():
    x=np.load(HERE/"cache"/f"{check()}.npy").astype("float64")
    rows=read()
    y=np.array([r["y"] for r in rows])
    out=[]
    for fold in range(FOLDS):
        d=make(rows,fold)
        ix=d["train"].ravel()
        test=d["real"]
        z=normalize(x-x[ix].mean(0))
        pair=d["train"][0]
        delta=z[pair[:,1]]-z[pair[:,0]]
        rng=np.random.default_rng(SEED+800+fold)
        randomized=rng.permutation(np.tile([-1,1],len(pair)//2))
        for mode,sign in [("raw",None),("neutral",np.ones(len(pair))),("placebo",randomized)]:
            if sign is None:
                q=z
            else:
                g=sign@delta
                g/=np.linalg.norm(g)
                q=z-np.outer(z@g,g)
            for arm in ARMS:
                clf=LogisticRegression(C=5.,max_iter=600,tol=1e-6).fit(q[ix],y[ix],sample_weight=weight(arm,fold))
                p=clf.predict_proba(q[d["matched"][0].ravel()])
                gap=(p[:,2]-p[:,1]).reshape(-1,2).mean(axis=0)
                out.append(dict(fold=fold,mode=mode,arm=arm,
                                macro=100*f1_score(y[test],clf.predict(q[test]),average="macro"),
                                gap=100*(gap[1]-gap[0])))
    df=pd.DataFrame(out)
    df.to_csv(HERE/"fixed.csv",index=False,float_format="%.8f")
    print(df.groupby(["arm","mode"])[["macro","gap"]].mean().round(3))
    print(df.pivot(index=["fold","arm"],columns="mode",values="macro").round(2))


if __name__=="__main__":
    run()
