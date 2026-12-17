"""Descriptive uncertainty conditional on fitted models. Each held-out text used once per generator."""
from measure import HERE, MEASURES, SEED, groups, own
import numpy as np
import pandas as pd

DRAWS = 4999


def repeat(frame, report):
    rng = np.random.default_rng(SEED+87)
    alltests = []
    for gen,s in frame[frame.y==0].groupby("generator"):
        det = "emb_"+gen
        for mode in ("quarter","strata","base"):
            boot = np.zeros((DRAWS,3))
            perm = np.zeros(DRAWS)
            a_obs = np.zeros(3)
            n = 0
            for f,g in s.groupby("fold"):
                g = g.reset_index(drop=True)
                lo,hi = groups(g,det,mode)
                assert len(set(lo)&set(hi))==0
                n += len(lo)
                a = g[["dn","dp","hard"]].values
                delta = a[hi]-a[lo]
                a_obs += delta.mean(axis=0)/4
                if mode != "quarter":
                    assert (g.source.values[hi]==g.source.values[lo]).all()
                    assert (g.ner.values[hi]==g.ner.values[lo]).all()
                    assert np.max(abs(g.length.values[hi]-g.length.values[lo])) <= 4
                for j in range(0,DRAWS,200):
                    size = min(DRAWS-j,200)
                    sl = slice(j,j+size)
                    k = rng.integers(len(lo),size=(size,len(lo)))
                    if mode == "quarter":
                        m = rng.integers(len(lo),size=(size,len(lo)))
                        boot[sl] += (a[hi[k]]-a[lo[m]]).mean(axis=1)/4
                    else:
                        boot[sl] += delta[k].mean(axis=1)/4
                    # Exchange high/low score within a pair; metadata matched for strata/base.
                    signs = 2*rng.integers(2,size=k.shape)-1
                    perm[sl] += (signs*delta[:,0]).mean(axis=1)/4
            r = own(report)
            rr = r[(r.generator==gen)&(r["mode"]==mode)]
            assert np.allclose(rr[["dn","dp","hard"]].mean(),a_obs)
            assert rr.n.sum()==n
            p = (1 + (np.abs(perm)>=abs(a_obs[0])).sum()) / (DRAWS+1)
            rec = dict(generator=gen, mode=mode, pairs=n, swaps=DRAWS, p_exchange=p,
                       null025=np.percentile(perm,2.5),null975=np.percentile(perm,97.5))
            for col in ("dn","dp","hard"):
                i = ("dn","dp","hard").index(col)
                low,high = np.percentile(boot[:,i],[2.5,97.5])
                rec.update({col:a_obs[i],col+"_low":low,col+"_high":high})
            alltests.append(rec)
    return pd.DataFrame(alltests)


if __name__=="__main__":
    df = pd.read_csv(HERE/"human.csv")
    out = repeat(df,pd.read_csv(HERE/"contrasts.csv"))
    out.to_csv(HERE/"uncertainty.csv",index=False,float_format="%.8f")
    print(out.round(3).to_string(index=False))
