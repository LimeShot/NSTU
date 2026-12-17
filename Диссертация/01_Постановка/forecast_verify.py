"""Last fresh-draw check of the exploratory sparse/high-mixing winner. Fixed k=10."""
from forecast_model import *
def verify(f):
    _,_,val,y,s,_=task(f,150)
    g=data()[2]
    raw=np.load(CACHE/'emb.npy')
    avail=np.flatnonzero((s==0)&~np.isin(g,g[val]))
    out=[]
    for rep in range(2):
        rng=np.random.default_rng(864212+f*10+rep)
        order=[rng.permutation(avail[y[avail]==i]) for i in range(3)]
        for size in (150,300,1500):
            ids=np.concatenate([q[:size//3] for q in order])
            X=normalize(raw-raw[ids].mean(0))
            D=design(X)
            root=Fast(D,y,ids,val)
            def classify(sub):
                z=np.r_[ids,sub]
                W=root.extend(sub) if len(sub) else root.w
                svm=LinearSVC(dual=True,C=1,max_iter=3000,random_state=42).fit(X[z],y[z])
                return np.array([metric(y[val],(D[val]@W).argmax(1)),metric(y[val],svm.predict(X[val]))])
            base=classify(np.array([],int))
            for p in (1,2,3,4):
                pool=np.flatnonzero(s==p)
                sets,_,_=plan(X,y,ids,pool)
                seq=rng.permutation(len(pool))
                for name in ['random','sparse','sparse_high','sparse_low']:
                    flag=sets[name][seq]
                    ordered=np.r_[seq[flag],seq[~flag]]
                    sub=np.concatenate([ordered[y[pool[ordered]]==c][:150] for c in range(3)])
                    assert len(set(sub))==450
                    gain=classify(pool[sub])-base
                    out.append([f,rep,p,size,name,sum(~sets[name][sub]),*base,*gain])
    return out
if __name__=='__main__':
    with Pool(5) as w: rows=w.map(verify,range(5))
    df=pd.DataFrame(sum(rows,[]),columns='fold train_draw pool size rule fallback ridge0 svm0 ridge svm'.split())
    df.to_csv(ROOT/'verify.csv',index=False)
    for sz,q in df.groupby('size'):
        print(sz,'fallback',q.fallback.max(),sum(q.fallback>0))
        for method in ['ridge','svm']:
            a=q.pivot(index=['fold','train_draw','pool'],columns='rule',values=method)
            print(method,a.mean().round(3).to_dict())
            for key in ['random','sparse','sparse_low']:
                d=a.sparse_high-a[key]
                print('high vs',key,round(d.mean(),3),sum(d>0),d.groupby(level=0).mean().round(3).tolist(),d.groupby(level=2).mean().round(3).tolist())
