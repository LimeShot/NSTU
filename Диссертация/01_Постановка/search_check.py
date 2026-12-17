"""Small ablation. Compare true out-of-fold difficulty weights with classwise permutations."""
from search_rules import *
def verify(f):
    task=next(t for t in setup() if t[0]==f)
    _,ids,val,y,s,X=task
    errors,_,_=scores(task,data()[2])
    out=[]
    for p in (1,2,3,4):
        for rep in range(4):
            pieces=[]
            for c in range(3):
                real=ids[y[ids]==c]
                sub=np.flatnonzero((s==p)&(y==c))
                w=errors[real]
                if rep: w=np.random.default_rng(1168+f*10+c*100+rep).permutation(w)
                pieces.append(sub[greedy(X[real]@X[sub].T,100,w)])
            train=np.r_[ids,np.concatenate(pieces)]
            clf=LinearSVC(dual=True,C=1,max_iter=3000,random_state=42).fit(X[train],y[train])
            out.append((f,p,rep,100*f1_score(y[val],clf.predict(X[val]),average='macro')))
    return out
if __name__=='__main__':
    with Pool(5) as w: rows=w.map(verify,range(5))
    a=pd.DataFrame(sum(rows,[]),columns='fold pool rep f1'.split())
    a.to_csv(ROOT/'permutation.csv',index=False)
    b=a.pivot(index=['fold','pool'],columns='rep',values='f1')
    s=pd.read_csv(ROOT/'screen.csv')
    assert np.allclose(b[0],s[s.method=='error_cover'].set_index(['fold','pool']).f1.sort_index())
    d=b[0]-b[[1,2,3]].mean(axis=1)
    print(d.mean(),(d>0).sum(),d.groupby(level='pool').mean(),d.groupby(level='fold').mean())
