"""Cross-check held-out logits and recompute main effects from saved data by a separate path."""
from cohort import HERE, SEED, QFILES, read, key
from addition import complete_rows, extra_split
import fresh
import pandas as pd
import numpy as np
from sklearn.metrics import f1_score
from pathlib import Path
from collections import Counter


def main():
    df = pd.read_csv(HERE/"human.csv")
    report = pd.read_csv(HERE/"contrasts.csv")
    quality = pd.read_csv(HERE/"macro.csv")
    ci = pd.read_csv(HERE/"uncertainty.csv")
    rows = complete_rows()
    assert len(set(key(r["text"]) for r in rows)) == len(rows)
    assert df.id.nunique() == 3789 and len(df)==3789*3
    assert len(report)==4*3*8*3 and len(quality)==28 and len(ci)==9
    for f in range(4):
        arms,ids,ref = extra_split(rows,f)
        assert not {j for a in arms.values() for j in a}.intersection(set(ids)|set(np.concatenate(list(ref.values()))))
        assert not set(np.concatenate(list(ref.values()))).intersection(ids)
        assert (df[df.fold==f].groupby("generator").size()==len(ids)).all()
        truth = np.array([rows[i]["y"] for i in ids])
        for name,a in arms.items():
            src = np.array([rows[i]["origin"] for i in a])
            y = np.array([rows[i]["y"] for i in a])
            assert (np.bincount(y)==300).all()
            assert np.count_nonzero(src)==(0 if name=="repeat" else 225)
            assert not src[y==0].any()
            if name != "repeat":
                assert np.all(y[src>0]==(2 if name.endswith("_N") else 1))
            folder = "extra" if name.startswith("fresh") else "runs"
            with np.load(HERE/folder/f"{f}_{name}.npz") as r:
                assert np.array_equal(a,r["train"]) and np.array_equal(r["ids"],ids)
                z = r["logits"].astype(float)
            vote = z.argmax(axis=1)
            p = np.exp(z)
            p = p / p.sum(axis=1,keepdims=True)
            result = 100*f1_score(truth,vote,average="macro")
            assert np.isclose(quality[(quality.fold==f)&(quality.arm==name)].macro.item(),result)
            for gen in ("deepseek","qwen","fresh"):
                if not (name=="repeat" or name.startswith(gen+"_")):
                    continue
                tag = "R" if name=="repeat" else name[-1]
                g = df[(df.generator==gen)&(df.fold==f)].set_index("id").loc[ids]
                assert np.array_equal(g.y,truth)
                assert np.allclose(g[tag+"neg"],p[:,2]*100)
                assert np.allclose(g[tag+"pos"],p[:,1]*100)
                assert np.array_equal(g[tag+"minus"],100*(vote==2))
                assert np.array_equal(g[tag+"plus"],100*(vote==1))
    output = []
    for (gen,f),s in df[df.y==0].groupby(["generator","fold"]):
        s = s.sort_values("emb_"+gen)
        assert s["emb_"+gen].is_unique
        k = len(s)//4
        low,high = s.head(k),s.tail(k)
        ref = report[(report.generator==gen)&(report.fold==f)&(report.detector=="emb_"+gen)&(report["mode"]=="quarter")]
        assert len(ref)==1 and k==ref.n.item()
        for u,v,measure in (("Nneg","Pneg","dn"),("Ppos","Npos","dp"),("Nminus","Pminus","dminus"),("Pplus","Nplus","dplus")):
            for g,end in ((low,"lo"),(high,"hi")):
                assert np.isclose((g[u]-g[v]).mean(),ref[f"{measure}_{end}"].item(),atol=1e-7)
            diff = (high[u]-high[v]).mean()-(low[u]-low[v]).mean()
            assert np.isclose(diff,ref[measure].item())
        for group,frame in (("low",low),("high",high)):
            output.append(dict(generator=gen,fold=f,group=group,n=len(frame),
                               **{c:frame[c].mean() for c in ("Nminus","Pminus","Rminus","Nplus","Pplus","Rplus","dn","dp")}))
    out = pd.DataFrame(output)
    out.to_csv(HERE/"groups.csv",index=False,float_format="%.8f")
    print(out.groupby(["generator","group"]).mean().drop(columns="fold").round(2).to_string())
    print(quality.groupby("arm").macro.mean().round(2))
    print("New generations, cost, class counts:")
    fresh.summary(list(fresh.prompts()))
    print("Verified 28 models, paired predictions, training quotas, detector separation and all 12 contrasts.")


if __name__=="__main__":
    main()
