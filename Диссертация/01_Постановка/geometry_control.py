"""Exploratory paired learning curves on cached CABSAR embeddings."""
from forecast_data import (data, CACHE, ROOT, np, pd, normalize, StratifiedGroupKFold,
                           features, Fast, design, metric, LinearSVC, Pool)
from threadpoolctl import threadpool_limits

def selections(z,d,m,rng):
    # Split by density deciles within class. Compare halves by mixing inside each.
    arms={a:[] for a in ('sparse','random','dense_low','dense_high','sparse_low','sparse_high')}
    for c in range(3):
        q=rng.permutation(np.flatnonzero(z==c))
        assert len(q)>=1200
        arms['random'].append(q[:150])
        bins=np.array_split(q[np.argsort(d[q])],10)
        arms["sparse"].append(np.stack([rng.permutation(b)[:30] for b in bins[:5]],1).ravel())
        for label,group in [('sparse',bins[:5]),('dense',bins[5:])]:
            halves=[np.array_split(b[np.argsort(m[b],kind='stable')],2) for b in group]
            for i,level in enumerate(['low','high']):
                arms[label+'_'+level].append(np.stack([rng.permutation(h[i])[:30] for h in halves],1).ravel())
    return {k:np.stack(v,1).ravel() for k,v in arms.items()}

def run(j):
    with threadpool_limits(limits=1):
        _,y,g,s=data()
        E=np.load(CACHE/'emb.npy',mmap_mode='r')
        assert len(y)==len(E)
        real=np.flatnonzero(s==0)
        cv=StratifiedGroupKFold(5,shuffle=True,random_state=65813+j//5)
        tr,va=list(cv.split(real,y[real],g[real]))[j%5]
        train,val=real[tr],real[va]
        assert not set(g[train])&set(g[val])
        rng=np.random.default_rng(193214+j)
        order=[rng.permutation(train[y[train]==c]) for c in range(3)]
        rows=[]
        for size in (600,):
            ids=np.concatenate([q[:size//3] for q in order])
            X=normalize(E-E[ids].mean(0))
            D=design(X)
            root=Fast(D,y,ids,val)
            def ridge(w):
                return metric(y[val],(D[val]@w).argmax(1))
            def svm(ix):
                model=LinearSVC(dual=True,C=1,max_iter=3000,random_state=42).fit(X[ix],y[ix])
                return metric(y[val],model.predict(X[val]))
            base=ridge(root.w)
            ref=svm(ids)
            for p in range(1,5):
                pool=np.flatnonzero(s==p)
                d,m,sup=features(X,y,ids,pool,10)
                for name,seq in selections(y[pool],d,m,rng).items():
                    if name not in ("random","sparse_high","sparse"): continue
                    assert len(np.unique(seq))==450
                    for n in (450,):
                        sub=seq[:n]
                        a=pool[sub]
                        assert np.all(np.bincount(y[a])==n//3)
                        rows.append([j,p,size,name,n,d[sub].mean(),m[sub].mean(),sup[sub].mean(),
                                     base,ridge(root.extend(a))-base,ref,svm(np.r_[ids,a])-ref if n==450 else np.nan])
            print(j,size,flush=True)
        return rows

if __name__=='__main__':
    with Pool(5) as w:
        rows=w.map(run,range(10))
    df=pd.DataFrame(sum(rows,[]),columns='split pool size arm n density mix support base ridge base_svm svm'.split())
    df.to_csv(ROOT/'geometry_control.csv',index=False)
    print(df.groupby(['size','n','arm']).ridge.mean().unstack().round(3).to_string())
    print(df.groupby(['size','arm']).svm.mean().unstack().round(3).to_string())
