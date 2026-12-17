"""Independent checks for quoted figures and for train/holdout separation (CPU only)."""
import numpy as np
import pandas as pd
from design import HERE, FOLDS, make, read, weight
from probes import check


def verify():
    tag=check()
    rows=read()
    labels=np.array([r["y"] for r in rows])
    real=np.array([r["origin"]==0 for r in rows])
    origin=pd.read_csv(HERE/"origin.csv")
    perf=pd.read_csv(HERE/"sentiment.csv")
    shifts=pd.read_csv(HERE/"shifts.csv")
    text=pd.read_csv(HERE.parent/"Текст/folds.csv")
    for mode,view,pool,want in [("balanced","text","v3",95.80),("matched","masked","v3",92.22),
                                ("matched","masked","v2",89.31)]:
        r=text[(text.group=="all")&(text["mode"]==mode)&(text["view"]==view)&(text.pool==pool)]
        assert len(r)==5 and round(r.balanced_accuracy.mean()*100,2)==want
    held=[]
    for f in range(FOLDS):
        d=make(rows,f)
        held.extend(d["real"])
        for arm,proportions in [("neg80",[.5,.2,.8]),("pos80",[.5,.8,.2]),
                                ("equal",[.5,.5,.5]),("placebo",[.5,.5,.5])]:
            ids=d["train"].ravel()
            w=weight(arm,f)
            for k,share in enumerate(proportions):
                sel=labels[ids]==k
                assert np.isclose(w[sel].sum(),400) and np.isclose(w[sel&~real[ids]].sum(),400*share)
        m={}
        for arm in ("origin","equal","neg80","pos80","placebo","repeat"):
            with np.load(HERE/f"runs/{f}_{arm}.npz") as r:
                assert r["experiment"]==tag
                a=r["ids"]
                assert all(rows[i]["fold"]==f for i in a)
                z=r["logits"].astype(float)
                assert np.isfinite(z).all() and len(set(a))==len(a)
                pred=np.full(len(rows),-1)
                pred[a]=np.argmax(z,axis=1)
                if arm=="origin":
                    for pool in ("matched","transfer"):
                        b=d[pool].ravel()
                        ref=origin[(origin.fold==f)&(origin.pool==pool)]
                        assert np.isclose(100*(pred[b]==(~real[b])).mean(),ref.accuracy.item())
                    continue
                b=d["real"]
                assert (pred[b]>=0).all()
                cm=np.bincount(3*labels[b]+pred[b],minlength=9).reshape(3,3)
                macro=100*np.mean(2*np.diag(cm)/(cm.sum(0)+cm.sum(1)))
                assert np.isclose(macro,perf[(perf.fold==f)&(perf.arm==arm)].macro.item())
                prob=np.exp(z)
                m[arm]=np.full(len(rows),np.nan)
                m[arm][a]=(prob[:,2]-prob[:,1])/prob.sum(1)
        for pool in ("matched","transfer"):
            pairs=d[pool][0]
            assert not labels[pairs].any()
            assert real[pairs[:,0]].all() and not real[pairs[:,1]].any()
            for contrast in ["neg80-pos80","placebo-equal"]:
                a,b=contrast.split("-")
                change=100*(m[a]-m[b])[pairs]
                ref=shifts[(shifts.fold==f)&(shifts.pool==pool)&(shifts.contrast==contrast)]
                assert np.isclose(np.mean(change[:,1]-change[:,0]),ref.difference.item())
                if contrast=="neg80-pos80":
                    assert np.mean(change[:,1])>0>np.mean(change[:,0])
    assert len(set(held))==len(held)==real.sum()==4164
    assert origin.groupby("pool").n.sum().to_dict()==dict(matched=2694,transfer=2214)
    assert round(origin.query("pool=='matched'").accuracy.mean(),2)==93.36
    assert round(origin.query("pool=='transfer'").accuracy.mean(),2)==92.97
    assert perf.groupby("arm").macro.mean().round(2).to_dict()==dict(
        equal=67.69,neg80=64.25,pos80=66.66,placebo=58.53,repeat=68.17)
    assert len(pd.read_csv(HERE/"mixtures.csv"))==4*12*7
    proj=pd.read_csv(HERE/"projection.csv")
    a=proj.groupby(["neg_fraction","treatment"]).macro.mean().unstack()
    assert np.allclose((a.neutral-a.raw).round(2),[2.16,.05,1.06])
    print("Verified 24 runs, disjoint holdouts, loss weights, macro-F1, detector accuracy, neutral shifts and summary numbers.")


if __name__=="__main__":
    verify()
