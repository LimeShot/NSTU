"""Repeat the first vs third batch comparison on new grouped splits."""
from geometry_curves import *
def repeat(j):
    with threadpool_limits(limits=1):
        _,y,g,s=data()
        E=np.load(CACHE/'emb.npy',mmap_mode='r')
        real=np.flatnonzero(s==0)
        cv=StratifiedGroupKFold(5,shuffle=True,random_state=79483+j//5)
        tr,va=list(cv.split(real,y[real],g[real]))[j%5]
        train,val=real[tr],real[va]
        assert not set(g[train])&set(g[val])
        rng=np.random.default_rng(411741+j)
        order=[rng.permutation(train[y[train]==c]) for c in range(3)]
        rows=[]
        for p in range(1,5):
            seq=np.stack([rng.permutation(np.flatnonzero((s==p)&(y==c)))[:150] for c in range(3)],1).ravel()
            for size in (150,600,1500):
                ids=np.concatenate([q[:size//3] for q in order])
                X=normalize(E-E[ids].mean(0))
                D=design(X)
                root=Fast(D,y,ids,val)
                scores=[metric(y[val],(D[val]@w).argmax(1)) for w in
                        [root.w]+[root.extend(seq[:n]) for n in (150,300,450)]]
                rows.append([j,p,size,scores[0],*np.diff(scores)])
        return rows
if __name__=='__main__':
    with Pool(5) as w: rows=w.map(repeat,range(20))
    df=pd.DataFrame(sum(rows,[]),columns='split pool size base first second third'.split())
    df.to_csv(ROOT/'geometry_repeat.csv',index=False)
    print(df.groupby('size')[['first','second','third']].mean())
    for size,q in df.groupby('size'):
        x=q['first']-q.third
        print(size,sum(x.groupby(q.split).mean()>0),x.groupby(q.pool).mean().round(3).tolist())
