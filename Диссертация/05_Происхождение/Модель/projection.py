"""Post hoc diagnostic with only the 600 selected training examples in each fit."""
import numpy as np
import pandas as pd
from sklearn.preprocessing import normalize
from sklearn.metrics import f1_score,roc_auc_score
from design import HERE, SEED, FOLDS, N, make, read
from probes import check, train, REPS


def run():
    x=np.load(HERE/"cache"/f"{check()}.npy").astype("float64")
    rows=read()
    y=np.array([r["y"] for r in rows])
    origin=np.array([int(r["origin"]>0) for r in rows])
    results=[]
    for fold in range(FOLDS):
        d=make(rows,fold)
        test=d["real"]
        neutral=d["matched"][0].ravel()
        rng=np.random.default_rng(SEED+500+fold)
        # Reproduce the RNG call for shuffled labels in probes.py
        rng.integers(2,size=d["train"].size//2)
        null_rng=np.random.default_rng(SEED+900+fold)
        for rep in range(REPS):
            ranks=np.stack([rng.permutation(N) for _ in range(3)])
            shuffle=null_rng.permutation(N)
            for f in (.2,.5,.8):
                counts=np.rint(N*np.array([.5,1-f,f])).astype(int)
                ix=np.take_along_axis(d["train"],(ranks<counts[:,None]).astype(int)[:,:,None],axis=-1).ravel()
                assert np.bincount(y[ix]).tolist()==[N]*3
                assert np.array_equal(np.bincount(y[ix],weights=origin[ix]),counts)
                allids=np.concatenate([ix,test,neutral])
                z=normalize(x[allids]-x[ix].mean(0))
                # Estimate a single direction using ONLY the selected neutral training texts.
                tags=origin[ix[:N]]
                assert tags.sum()==N//2 and not y[ix[:N]].any()
                for treatment,t in [("raw",None),("neutral",tags),("randomized",tags[shuffle])]:
                    if t is not None:
                        axis=(2*t-1)@z[:N]
                        axis/=np.linalg.norm(axis)
                        q=z-np.outer(z@axis,axis)
                        assert abs(q@axis).max()<1e-8
                    else:
                        q=z
                    a=len(ix)
                    b=a+len(test)
                    classifier=train(q[:a],y[ix])
                    macro=f1_score(y[test],classifier.predict(q[a:b]),average="macro")
                    p=classifier.predict_proba(q[b:])
                    margin=(p[:,2]-p[:,1]).reshape(-1,2).mean(axis=0)
                    detector=train(q[:a],origin[ix])
                    results.append(dict(fold=fold,rep=rep,neg_fraction=f,treatment=treatment,
                                        macro=100*macro, gap=100*(margin[1]-margin[0]),
                                        auc=roc_auc_score(origin[neutral],detector.decision_function(q[b:]))))
    df=pd.DataFrame(results)
    df.to_csv(HERE/"projection.csv",index=False,float_format="%.8f")
    print(df.groupby(["neg_fraction","treatment"])[["macro","gap","auc"]].mean().round(4).to_string())
    print(df.groupby(["fold","neg_fraction","treatment"]).macro.mean().unstack().round(3).to_string())


if __name__=="__main__":
    run()
