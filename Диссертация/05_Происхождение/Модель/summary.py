"""Recalculate the out-of-fold results only from the saved model outputs."""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import softmax
from sklearn.metrics import f1_score,roc_auc_score
from design import HERE, SEED, FOLDS, make, read, ARMS
from probes import check

RUN=HERE/"runs"
SENT=(*ARMS,"repeat")
POOLS=("matched","transfer")


def runs(fold,d,exp,n):
    result={}
    fingerprints=set()
    orders=set()
    used=np.unique(np.concatenate([d[k].ravel() for k in (*POOLS,"real")]))
    for arm in ("origin",*SENT):
        with np.load(RUN/f"{fold}_{arm}.npz") as r:
            assert r["experiment"]==exp and r["arm"]==arm and r["fold"]==fold
            assert np.array_equal(r["ids"],used)
            assert not np.intersect1d(r["ids"],d["train"]).size
            assert len(r["loss"])==80 and np.isfinite(r["loss"]).all()
            assert r["seed"]==SEED+31*fold
            orders.add(str(r["order"]))
            if arm!="origin":
                fingerprints.add(str(r["head"]))
            z=r["logits"].astype("float64")
            assert np.isfinite(z).all() and z.shape==(len(used),2 if arm=="origin" else 3)
            out=np.full((n,z.shape[1]),np.nan)
            out[used]=z
            result[arm]=out
    assert len(orders)==len(fingerprints)==1
    return result


def summarize(complete=True):
    rows=read()
    exp=check()
    y=np.array([r["y"] for r in rows])
    synthetic=np.array([r["origin"]>0 for r in rows])
    scores=[]
    binary=[]
    neutral=[]
    changes=[]
    real=[]
    for fold in range(FOLDS):
        if not complete and not (RUN/f"{fold}_repeat.npz").exists():
            continue
        d=make(rows,fold)
        z=runs(fold,d,exp,len(rows))
        test=d["real"]
        real.extend(test)
        assert not synthetic[test].any()
        for arm in SENT:
            pred=z[arm][test].argmax(1)
            recall=[(pred[y[test]==j]==j).mean()*100 for j in range(3)]
            scores.append(dict(fold=fold,arm=arm,n=len(test),
                               macro=100*f1_score(y[test],pred,average="macro"),
                               pos=100*(pred==1).mean(),neg=100*(pred==2).mean(),
                               recall0=recall[0],recall_pos=recall[1],recall_neg=recall[2]))
        for name in POOLS:
            ind=d[name].ravel()
            target=synthetic[ind]
            det=z["origin"][ind]
            assert target.mean()==.5
            binary.append(dict(fold=fold,pool=name,n=len(ind),
                               accuracy=100*(det.argmax(1)==target).mean(),
                               auc=roc_auc_score(target,det[:,1]-det[:,0])))
            idx=d[name][0].ravel()
            assert not y[idx].any() and np.array_equal(synthetic[idx],np.arange(len(idx))%2==1)
            margins={}
            decisions={}
            for arm in SENT:
                pr=softmax(z[arm][idx],axis=-1)
                pred=pr.argmax(1)
                margins[arm]=100*(pr[:,2]-pr[:,1])
                decisions[arm]=100*((pred==2).astype(int)-(pred==1).astype(int))
                for source in (0,1):
                    pos=np.arange(source,len(idx),2)
                    neutral.append(dict(fold=fold,pool=name,arm=arm,synthetic=source,n=len(pos),
                                        margin=margins[arm][pos].mean(),
                                        neg=100*(pred[pos]==2).mean(),pos=100*(pred[pos]==1).mean(),
                                        neutral=100*(pred[pos]==0).mean()))
            for hi,lo in [("neg80","pos80"),("placebo","equal")]:
                delta=margins[hi]-margins[lo]
                dvote=decisions[hi]-decisions[lo]
                re,sy=delta.reshape(-1,2).mean(0)
                changes.append(dict(fold=fold,pool=name,contrast=hi+"-"+lo,n=len(idx),
                                    real=re,synth=sy,difference=sy-re,
                                    auc=roc_auc_score(synthetic[idx],delta),
                                    diff_hard=np.diff(dvote.reshape(-1,2),axis=1).mean()))
    if complete:
        assert len(set(real))==len(real)==(~synthetic).sum()
    for title,items,keys in [("origin",binary,["pool"]),("sentiment",scores,["arm"]),
                             ("neutral",neutral,["pool","arm","synthetic"]),
                             ("shifts",changes,["pool","contrast"])]:
        df=pd.DataFrame(items)
        if complete:
            df.to_csv(HERE/(title+".csv"),index=False,float_format="%.8f")
        print(df.drop(columns="fold").groupby(keys,sort=False).mean().round(3).to_string())
    print(pd.DataFrame(scores).pivot(index="arm",columns="fold",values="macro").round(2).to_string())
    print(pd.DataFrame(changes).round(2).to_string(index=False))


if __name__=="__main__":
    summarize()
