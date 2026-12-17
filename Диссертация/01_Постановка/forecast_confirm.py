"""Fresh training subsets; no validation feedback or labels beyond the base for selection."""
from forecast_model import *
def compare(pair):
    f,rep=pair
    _,_,val,y,s,_=task(f,150)
    g=data()[2]
    rng=np.random.default_rng(550911+100*rep+f)
    avail=np.flatnonzero((s==0)&~np.isin(g,g[val]))
    order=[rng.permutation(avail[y[avail]==i]) for i in range(3)]
    result=[]
    raw=np.load(CACHE/'emb.npy')
    for size in (150,300):
        ids=np.concatenate([q[:size//3] for q in order])
        X=normalize(raw-raw[ids].mean(0))
        def fit(sub):
            idx=np.r_[ids,np.array(sub,int)]
            clf=LinearSVC(C=1,dual=True,max_iter=3000,random_state=42).fit(X[idx],y[idx])
            return metric(y[val],clf.predict(X[val]))
        base=fit([])
        for p in range(1,5):
            pool=np.flatnonzero(s==p)
            sets,_,_=plan(X,y,ids,pool)
            for draw in range(2):
                seq=rng.permutation(len(pool))
                for name in ['random','sparse','sparse_low','sparse_high']:
                    mask=sets[name][seq]
                    combined=np.r_[seq[mask],seq[~mask]]
                    sub=np.concatenate([combined[y[pool[combined]]==c][:150] for c in range(3)])
                    assert len(set(sub))==450
                    gain=fit(pool[sub])-base
                    result.append((f,rep,size,p,draw,name,base,gain,sum(~sets[name][sub])))
    return result
if __name__=='__main__':
    with Pool(5) as w: rows=w.map(compare,[(f,r) for f in range(5) for r in range(3)])
    df=pd.DataFrame(sum(rows,[]),columns='fold train_draw size pool rep rule base gain fallback'.split())
    df.to_csv(ROOT/'confirm.csv',index=False)
    for sz,q in df.groupby('size'):
        d=q.pivot(index=['fold','train_draw','pool','rep'],columns='rule',values='gain')
        print(sz,'fallback',q.fallback.max(),'base',q.base.mean(),d.mean())
        for col in ['random','sparse','sparse_high']:
            delta=d.sparse_low-d[col]
            print('low vs',col,delta.mean(),'wins',sum(delta>0),len(delta))
            for key in ['fold','pool','train_draw']: print(key,delta.groupby(level=key).mean().round(3).tolist())
