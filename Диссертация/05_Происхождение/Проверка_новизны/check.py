"""Independent count from argmax outputs and check matching report consistency."""
from references import DIAG,HERE,verify,rows_and_split,DRAWS
import numpy as np
import pandas as pd

exp=verify()
data,test,*_=rows_and_split(reveal=True)
gold=np.array([data[i]["y"] for i in test])
table=pd.read_csv(HERE/"comparison.csv")
matching=pd.read_csv(HERE/"matching.csv")
pre=pd.read_csv(DIAG/"before.csv")
with np.load(HERE/"selections.npz") as selections:
    base={k:selections["news_101_"+k] for k in ["neutral","mixed","full","cos_diff","char_full","human_only"]}
    assert np.array_equal(pre.rank_vector.to_numpy()<=536,base["neutral"][0])
    issues=[]
    for d in DRAWS:
        labels={}
        for arm in "RNP":
            with np.load(DIAG/"runs"/f"{d}_{arm}.npz") as r:
                assert r["exp"]==exp and np.array_equal(r["ids"],test)
                labels[arm]=r["logits"].argmax(axis=1)
        for k,mask in base.items():
            assert np.array_equal(mask,selections[f"news_{d}_{k}"])
        issue=((labels["R"]==0)&(gold==0))*((labels["N"]==2).astype(int)+(labels["P"]==1).astype(int))
        issues.append(issue)
    total=np.sum(issues,axis=0)
    assert total.sum()==300 and (total>0).sum()==153
    for m,mask in base.items():
        assert (mask.sum(axis=1)==536).all()
        hits=np.sum(np.where(mask,total,0),axis=1)
        unique=np.sum(mask & (total>0),axis=1)
        row=table[(table.dataset=="news_neural")&(table.method==m)].iloc[0]
        assert abs(100*hits.mean()/total.sum()-row["mean"])<1e-5
        print(m,"hits",hits.mean(),"unique",unique.mean())
    assert np.sum(base["neutral"][0] & (total>0))==119
    for prefix,n,l in [("news","news_neural","news_linear"),*[(tag,"social_"+tag,"tfidf_"+tag)
                       for tag in ["deepseek","fresh","qwen"]]]:
        def gap(name):
            r=matching[(matching.dataset==name)&(matching["first"]=="vector")].iloc[0]
            prev=table[(table.dataset==name)&(table.method=="neutral")].iloc[0]
            assert abs(prev["mean"]-r.score1)<1e-5
            return r["diff"]
        interaction=matching[matching.dataset==prefix+"_interaction"].iloc[0]
        assert abs(gap(n)-gap(l)-interaction["diff"])<1e-5
fixed=pd.read_csv(HERE/"fixed_labels.csv")
report=pd.read_csv(HERE/"fixed_algorithm.csv")
for key,df in fixed.groupby("dataset"):
    for mode,suffix in [("vector","_embed"),("char","")]:
        correct=(df["R"+suffix]==0)&(df.y==0)
        err=correct*((df["P"+suffix]==1).astype(int)+(df["N"+suffix]==2).astype(int))
        record=report[(report.dataset==key)&(report.task==mode)].iloc[0]
        assert record.n==err.sum()
        assert np.isclose(record.score1,100*err[df.vector==1].sum()/record.n)
        assert np.isclose(record.score2,100*err[df.char_target==1].sum()/record.n)
    if key=="news":
        assert [int(df[e]@df[m]) for e in ["e_vec","e_char"] for m in ["vector","char_target"]]==[203,156,653,796]
print("PASS")
