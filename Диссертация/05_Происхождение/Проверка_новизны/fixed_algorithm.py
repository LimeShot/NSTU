"""Follow-up, same estimator for both representations. Previously observed test data."""
from references import HERE, DIAG, news, social, measure, DRAWS, conditions, digest
from compare import SOURCES,detector
from matching import with_target,paired,contrast
import pandas as pd
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import normalize
from sklearn.metrics import f1_score


def vectorfit(rows,x,arms,test):
    out={}
    for arm,ii in arms.items():
        assert not np.intersect1d(ii,test).size
        y=np.array([rows[i]["y"] for i in ii])
        assert (np.bincount(y)==300).all()
        mu=x[ii].mean(axis=0)
        model=LogisticRegression(C=5,max_iter=600,tol=1e-6).fit(normalize(x[ii]-mu),y)
        out[arm]=model.predict(normalize(x[test]-mu))
    return out


def evaluate(tag,d,t,rows,x,h,s,archive,p):
    prev=archive[(archive.dataset==("news_linear" if tag=="news" else "tfidf_"+tag))&(archive.draw==d)]
    assert np.array_equal(prev.id,t)
    vc=detector(x,t,h,s)
    cc=with_target(rows,t,h,s)
    assert np.array_equal(vc,prev.rank_vector.to_numpy()<=len(t)//4)
    df=prev[["id","draw","y","R","N","P"]].copy()
    df["dataset"]=tag
    df["vector"]=vc.astype(int)
    df["char_target"]=cc.astype(int)
    for k in "RNP":
        df[k+"_embed"]=p[k]
    correct=(df.y==0)&(df.R_embed==0)
    df["e_vec"]=correct*((df.N_embed==2).astype(int)+(df.P_embed==1).astype(int))
    df["e_char"]=((df.y==0)&(df.R==0))*((df.N==2).astype(int)+(df.P==1).astype(int))
    assert np.array_equal(df.e_char,prev.toward)
    return df


def collect():
    data,x=news()
    rows,test,h,s,_=data
    prev=pd.read_csv(DIAG/"events_linear.csv.gz")
    for d in DRAWS:
        p=vectorfit(rows,x,{k:v for k,v in conditions(data,d).items() if k!="S"},test)
        yield evaluate("news",d,test,rows,x,h,s,prev,p)
    rows,x,_=social(data,x)
    prev=pd.read_csv(DIAG/"events_cross.csv.gz")
    for d in range(4):
        arms,test,ref=measure.extra_split(rows,d)
        p=vectorfit(rows,x,arms,test)
        for tag,i in SOURCES.items():
            arms_3={"R":p["repeat"],"N":p[tag+"_N"],"P":p[tag+"_P"]}
            yield evaluate(tag,d,test,rows,x,ref[0],ref[i],prev,arms_3)


def main():
    df=pd.concat(collect(),ignore_index=True)
    stats=[]
    sub=[]
    for tag,a in df.groupby("dataset"):
        for z,condition in [("vector","e_vec"),("char","e_char")]:
            f=a.copy()
            f["toward"]=f[condition]
            stats.append(dict(dataset=tag,task=z,n=f.toward.sum(),**contrast(f,"vector","char_target")))
            for d,g in f.groupby("draw"):
                suffix="_embed" if z=="vector" else ""
                sub.append(dict(dataset=tag,draw=d,task=z,hits_vector=g.toward@g.vector,
                     hits_char=g.toward@g.char_target,cases=g.toward.sum(),
                     **{"macro_"+k:100*f1_score(g.y,g[k+suffix],average="macro") for k in "RNP"}))
        dif=a.vector-a.char_target
        both=pd.DataFrame(dict(id=a.id,e1=a.e_vec,m1=a.e_vec*dif,e2=a.e_char,m2=a.e_char*dif))
        stats.append(dict(dataset=tag,task="interaction",**paired(both,"vector_gap","char_gap")))
    out=pd.DataFrame(stats)
    out.to_csv(HERE/"fixed_algorithm.csv",index=False,float_format="%.6f")
    pd.DataFrame(sub).to_csv(HERE/"fixed_draws.csv",index=False,float_format="%.6f")
    df.to_csv(HERE/"fixed_labels.csv",index=False)
    print(out.round(2).to_string(index=False))


if __name__=="__main__":
    main()
