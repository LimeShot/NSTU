"""Exploratory crossover: fit a second classifier family on the old CABSAR splits."""
from outcomes import HERE, OLD, linear, events, np, pd
from addition import complete_rows, extra_split
from diagnose import METHODS


def build():
    rows = complete_rows()
    tab = pd.read_csv(HERE/"events_social.csv.gz")
    cols = ["id","line","source","ner","length",*METHODS,*["rank_"+m for m in METHODS]]
    for d in range(4):
        arms,ids,_ = extra_split(rows,d)
        p = linear(rows,arms,ids)
        for key in ["deepseek","fresh","qwen"]:
            part = tab[(tab.dataset=="social_"+key)&(tab.draw==d)]
            assert np.array_equal(part.id,ids)
            pair = dict(R=p["repeat"],N=p[key+"_N"],P=p[key+"_P"])
            yield events(part[cols],part.y.to_numpy(),pair,"tfidf_"+key,d)


if __name__=="__main__":
    df = pd.concat(build(),ignore_index=True)
    df.to_csv(HERE/"events_cross.csv.gz",index=False,float_format="%.9f",
              compression={"method":"gzip","compresslevel":5,"mtime":0})
    for key,part in df.groupby("dataset"):
        print(key,part.toward.sum(),{m:part.loc[part["rank_"+m]<=part["size"]//4,"toward"].sum()
                                       for m in ("vector","char")})
