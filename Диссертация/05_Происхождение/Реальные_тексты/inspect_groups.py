"""Post hoc illustrations. Additional groups ranked before conditioning on the neutral label."""
from cohort import HERE, samples
import pandas as pd
import numpy as np


def main():
    frame = pd.read_csv(HERE/"human.csv")
    selected = []
    flips = []
    for (gen,f),s in frame.groupby(["generator","fold"]):
        z = s.sort_values("emb_"+gen)
        neutral = z[z.y==0]
        for tag,w in (("primary",neutral), ("blind",z)):
            k = len(w)//4
            for side,group in (("low",w.head(k)),("high",w.tail(k))):
                g = group[group.y==0]
                selected.append(dict(generator=gen,fold=f,condition=tag,side=side,n=len(g),
                                     dn=g.dn.mean(),dminus=g.dminus.mean(),dp=g.dp.mean(),
                                     plus_to_minus=((g.Pplus==100)&(g.Nminus==100)).sum(),
                                     minus_to_plus=((g.Pminus==100)&(g.Nplus==100)).sum()))
        flips.extend((gen,i) for i in neutral[(neutral.Pplus==100)&(neutral.Nminus==100)].id)
    a = pd.DataFrame(selected)
    a.to_csv(HERE/"sensitivity.csv",index=False,float_format="%.8f")
    q = a.pivot(index=["generator","fold","condition"],columns="side",values="dn")
    print((q.high-q.low).groupby(["generator","condition"]).agg(["mean","min"]))
    print(a.query('condition=="primary"').groupby(["generator","side"])[["n","plus_to_minus"]].sum())
    counts = pd.DataFrame(flips,columns=["generator","id"]).groupby("id").size()
    ids = counts[counts==3].index
    print("All three",len(ids),list(ids))
    example = frame[frame.id==2701]
    assert len(example)==3 and 2701 in ids and (example.Rneu>90).all()
    assert samples()[2701]["ix"]==4352 and samples()[2701]["target"]=="Света"
    print(example[["generator","Ppos","Nneg","Rneu"]].round(2).to_string(index=False))


if __name__=="__main__":
    main()
