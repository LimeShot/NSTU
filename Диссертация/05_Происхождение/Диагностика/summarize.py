"""Independent experimental units for resampling are normalized sentences."""
from design_news import HERE
from diagnose import METHODS, strata
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

ALL = METHODS+["short","long","uncertain"]
TARGETS = ["toward","toward_n","toward_p","eligible","new_neutral","other","new","fixed","noise","noise_all"]


def frac(a,b):
    return 100*a/b if b else np.nan


def pick(df,key):
    return df["rank_"+key]<=df["size"]//4


def captures(df):
    totals = {k:df[k].sum() for k in TARGETS if k in df and df[k].notna().all()}
    for key in ALL:
        p = df[pick(df,key)]
        result = dict(method=key,selected=len(p),total=len(df),hits=p.toward.sum(),cases=df.toward.sum())
        for indicator,v in totals.items():
            result[indicator] = frac(p[indicator].sum(),v)
        yield result


def interval(df):
    """Fixed predictions per item. Jointly resample all model runs and competing scores."""
    tmp = pd.DataFrame(dict(total=df.toward,id=df.id,eligible=df.eligible))
    for k in ALL:
        tmp[k] = df.toward*pick(df,k)
    tmp["elig_sel"] = df.eligible*pick(df,"vector")
    if df.noise.notna().all():
        tmp["noise"] = df.noise
        tmp["noise_sel"] = df.noise*pick(df,"vector")
    grouped = tmp.groupby("id").sum()
    def estimates(v):
        main = 100*v.vector/v.total
        out = {"coverage":main,"vs_random":main-25}
        out.update({"vs_"+k:main-100*v[k]/v.total for k in ALL if k!="vector"})
        out["risk_delta"] = 50*(v.vector/v.elig_sel-(v.total-v.vector)/(v.eligible-v.elig_sel))
        if "noise" in v:
            out["above_noise"] = 50*(v.vector-v.noise_sel)/v.elig_sel
            out["noise_contrast"] = out["above_noise"]-50*(
                v.total-v.vector-v.noise+v.noise_sel)/(v.eligible-v.elig_sel)
        return out
    raw = estimates(grouped.sum())
    rng = np.random.default_rng(413310)
    x = grouped.to_numpy(dtype=np.float64)
    batches = []
    for i in range(50):
        ix = rng.integers(0,len(x),size=(100,len(x)))
        weights = np.bincount((ix+len(x)*np.arange(100)[:,None]).ravel(),minlength=100*len(x))
        batches.append(weights.reshape(100,-1)@x)
    boot = estimates(pd.DataFrame(np.vstack(batches),columns=grouped.columns))
    for k,v in raw.items():
        lo,hi = np.nanpercentile(boot[k],[2.5,97.5])
        yield dict(metric=k,estimate=v,lo=lo,hi=hi)


def breakdown(df):
    main = pick(df,"vector")
    bottom = df.rank_vector>df["size"]-df["size"]//4
    for name,p in (("overall",df),("chosen",df[main]),("rest",df[~main]),("bottom",df[bottom])):
        neutral = p[p.y==0]
        n = len(p)
        el = p.eligible.sum()
        record = dict(group=name,exposures=n,unique=p.id.nunique(),neutral=len(neutral),eligible=el,
                      toward_n=p.toward_n.sum(),toward_p=p.toward_p.sum(),hits=p.toward.sum(),
                      affected=p.loc[p.toward>0,"id"].nunique(),risk=frac(p.toward.sum(),2*el),
                      other=p.other.sum(),new_neutral=p.new_neutral.sum(),new=p.new.sum(),
                      fixed=p.fixed.sum(),net=p.net.sum(),net_pp=frac(p.net.sum(),2*n),
                      base_err=100*p.err_R.mean(),aug_err=50*(p.err_N.mean()+p.err_P.mean()),
                      shift_neg=100*neutral.neg.mean(),shift_pos=100*neutral.pos.mean(),
                      soft_neg=100*neutral.soft_neg.mean(),soft_pos=100*neutral.soft_pos.mean())
        if p.noise.notna().all():
            record.update(noise=p.noise.sum(),noise_rate=frac(p.noise.sum(),2*el),
                          above_noise=frac(p.toward.sum()-p.noise.sum(),2*el))
        yield record


def within(df):
    """Standardize on length, source and entity with overlap weights."""
    el = df[df.eligible==1].copy()
    el["chosen"] = pick(el,"vector")
    el["cell"] = el.groupby(strata(el)).ngroup()
    agg = el.groupby(["cell","chosen"]).toward.agg(["sum","size"]).unstack()
    agg = agg.dropna()
    weights = agg["size"].min(axis=1)
    rates = agg["sum"]/agg["size"]*50
    high,others = (np.average(rates[v],weights=weights) for v in (True,False))
    return dict(cells=len(weights),weight=weights.sum(),chosen=high,other=others,delta=high-others)


def main():
    cap,groups,ci,quality,matched = [],[],[],[],[]
    for name in ("social","linear","cross","neural"):
        full = pd.read_csv(HERE/("events_"+name+".csv.gz"))
        if "noise" not in full:
            full["noise"] = np.nan
        for key,df in full.groupby("dataset"):
            assert df.groupby("id").y.nunique().max()==1
            assert df.groupby("id").rank_vector.nunique().max()==1
            assert not df.duplicated(["draw","id"]).any()
            assert (df.groupby("draw").size()==df.groupby("draw")["size"].first()).all()
            assert (pick(df,"vector").groupby(df.draw).sum()==df.groupby("draw")["size"].first()//4).all()
            for draw,part in [("all",df),*list(df.groupby("draw"))]:
                prefix = dict(dataset=key,draw=draw)
                for row in captures(part):
                    cap.append({**prefix,**row})
                for row in breakdown(part):
                    groups.append({**prefix,**row})
                matched.append({**prefix,**within(part)})
                if draw!="all":
                    for a in "RNPS":
                        if a in part:
                            quality.append(dict(**prefix,arm=a,
                                          macro=100*f1_score(part.y,part[a],average="macro"),
                                          error=100*part["err_"+a].mean()))
            for row in interval(df):
                ci.append(dict(dataset=key,**row))
    for fname,records in [("coverage",cap),("groups",groups),("intervals",ci),
                          ("matched",matched),("quality",quality)]:
        pd.DataFrame(records).to_csv(HERE/(fname+".csv"),float_format="%.6f",index=False)
    print(pd.DataFrame(cap).query("draw=='all'").pivot(index="dataset",columns="method",values="toward").round(2).to_string())
    print(pd.DataFrame(ci).query("dataset=='news_neural'").round(2).to_string(index=False))


if __name__=="__main__":
    main()
