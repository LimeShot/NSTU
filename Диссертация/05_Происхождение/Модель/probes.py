"""Linear probes on the frozen model and literal (not loss-weighted) mixtures."""
import os
for key in ["OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"]:
    os.environ[key]="2"
import json
from hashlib import sha256
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import normalize
from sklearn.metrics import roc_auc_score, f1_score
from design import HERE, SEED, FOLDS, N, make, read, digest

REPS=12


def check():
    meta=json.loads((HERE/"runs/info.json").read_text())
    assert meta["inputs"]==digest()
    assert meta["code"]==[sha256((HERE/q).read_bytes()).hexdigest() for q in ["design.py","train.py"]]
    return sha256(json.dumps(meta,sort_keys=True).encode()).hexdigest()


def cosine(a,b):
    return float(a@b/(np.linalg.norm(a)*np.linalg.norm(b)))


def train(x,y):
    # All settings fixed across folds and arms, without tuning on held-out data.
    return LogisticRegression(C=5.,max_iter=600,tol=1e-6).fit(x,y)


def run():
    exp=check()
    rows=read()
    features=np.load(HERE/"cache"/f"{exp}.npy").astype("float64")
    assert features.shape==(len(rows),1024)
    origin=np.array([r["origin"]>0 for r in rows],int)
    y=np.array([r["y"] for r in rows])
    out=[]
    mixtures=[]
    for fold in range(FOLDS):
        d=make(rows,fold)
        tr=d["train"].ravel()
        z=normalize(features-features[tr].mean(axis=0))
        model=train(z[tr],origin[tr])
        axis=model.coef_[0]
        rng=np.random.default_rng(SEED+500+fold)
        shuffled=np.arange(len(tr))%2
        shuffled=shuffled^np.repeat(rng.integers(2,size=len(tr)//2),2)
        for condition,det in (("normal",model),("randomized",train(z[tr],shuffled))):
            for subset in ["matched","transfer"]:
                ix=d[subset].ravel()
                y0=origin[ix]
                assert y0.mean()==.5
                s=det.decision_function(z[ix])
                out.append(dict(fold=fold,subset=subset,condition=condition,n=len(ix),
                                accuracy=100*((s>0)==y0).mean(),auc=roc_auc_score(y0,s)))
        # Every class contains N matched pairs. Select just one member per pair.
        # With one random order, vary counts by the same amounts for + and -.
        for rep in range(REPS):
            ranks=np.stack([rng.permutation(N) for _ in range(3)])
            for neg_fraction in (.1,.2,.3,.5,.7,.8,.9):
                counts=np.rint(N*np.array([.5,1-neg_fraction,neg_fraction])).astype(int)
                pick=(ranks<counts[:,None]).astype(int)
                selected=np.take_along_axis(d["train"],pick[:,:,None],axis=-1).ravel()
                assert np.allclose(np.bincount(y[selected],weights=origin[selected]),counts)
                assert np.bincount(y[selected]).tolist()==[N]*3 and origin[selected].mean()==.5
                sentiment=train(z[selected],y[selected])
                neg_minus_pos=sentiment.coef_[2]-sentiment.coef_[1]
                row=dict(fold=fold,rep=rep,neg_fraction=neg_fraction,
                         cosine=cosine(neg_minus_pos,axis),
                         real_macro=100*f1_score(y[d["real"]],sentiment.predict(z[d["real"]]),average="macro"))
                for subset in ["matched","transfer"]:
                    ix=d[subset][0].ravel()
                    assert not y[ix].any()
                    pr=sentiment.predict_proba(z[ix])
                    margin=(pr[:,2]-pr[:,1]).reshape(-1,2).mean(axis=0)
                    row[subset+"_real"]=100*margin[0]
                    row[subset+"_synth"]=100*margin[1]
                mixtures.append(row)
    for name,records,group in [("probe",out,["condition","subset"]),
                               ("mixtures",mixtures,["neg_fraction"])]:
        df=pd.DataFrame(records)
        df.to_csv(HERE/(name+".csv"),index=False,float_format="%.8f")
        print(df.drop(columns=["fold","rep"],errors="ignore").groupby(group).mean().round(4).to_string())


if __name__=="__main__":
    run()
