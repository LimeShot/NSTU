"""Fresh draws of 150 training pairs. No real labels beyond these pairs until final assessment."""
from forecast_local import *
from scipy.linalg import solve
def trial(pair):
    f,rep=pair
    _,_,val,y,s,_=task(f,150)
    g=data()[2]
    rng=np.random.default_rng(45150+f+100*rep)
    avail=np.flatnonzero((s==0)&~np.isin(g,g[val]))
    ids=np.concatenate([rng.choice(avail[y[avail]==c],50,False) for c in range(3)])
    raw=np.load(CACHE/'emb.npy')
    X=normalize(raw-raw[ids].mean(0))
    with threadpool_limits(limits=1):
        km=KMeans(n_clusters=8,random_state=92,n_init=5).fit(X[ids])
    centers=normalize(km.cluster_centers_)
    def clf(train,test,kind):
        if kind=='svm':
            return LinearSVC(C=1,dual=True,max_iter=3000,random_state=42).fit(X[train],y[train]).predict(X[test])
        A=X[train].astype(float)
        T=np.eye(3)[y[train]]
        B=A-A.mean(0)
        coef=solve(B@B.T+np.eye(len(A)),T-T.mean(0),assume_a='pos')
        return ((X[test]-A.mean(0))@(B.T@coef)+T.mean(0)).argmax(1)
    def cv(sub):
        pred=np.zeros(len(ids),int)
        for t,v in folds:
            pred[v]=clf(np.r_[ids[t],sub],ids[v],'ridge')
        return metric(y[ids],pred)
    folds=list(StratifiedGroupKFold(3,shuffle=True,random_state=246).split(ids,y[ids],g[ids]))
    calibration=np.empty((4,8))
    groups={}
    for p in range(1,5):
        pool=np.flatnonzero(s==p)
        cos=X[pool]@centers.T
        for arm in range(8):
            groups[p,arm]=[]
            for c in range(3):
                ix=np.flatnonzero(y[pool]==c)
                groups[p,arm].append(pool[ix[np.argsort(-cos[ix,arm])[:100]]])
            sub=np.concatenate([rng.choice(q,20,False) for q in groups[p,arm]])
            calibration[p-1,arm]=cv(sub)
    out=[]
    base={k:metric(y[val],clf(ids,val,k)) for k in ('ridge','svm')}
    for p in range(1,5):
        arm=np.delete(calibration,p-1,axis=0).mean(0).argmax()
        pool=np.flatnonzero(s==p)
        for r in range(3):
            order=rng.permutation(pool)
            targeted=np.concatenate([order[np.isin(order,q)][:20] for q in groups[p,arm]])
            random=np.concatenate([order[y[order]==c][:20] for c in range(3)])
            assert not set(g[val])&set(g[np.r_[ids,targeted,random]])
            for k in base:
                gains=[metric(y[val],clf(np.r_[ids,sub],val,k))-base[k] for sub in [targeted,random]]
                out.append([f,rep,p,r,arm,k,base[k],*gains])
    return out
if __name__=='__main__':
    with Pool(3) as w: rows=w.map(trial,[(f,r) for f in range(5) for r in range(3)])
    df=pd.DataFrame(sum(rows,[]),columns='fold train_draw pool synth_draw region model base targeted random'.split())
    df['diff']=df.targeted-df.random
    df.to_csv(ROOT/'limited.csv',index=False)
    print(df.groupby('model')[['base','targeted','random','diff']].mean())
    print(df.groupby(['fold','model'])['diff'].mean().unstack())
    print(df.groupby(['model','train_draw'])['diff'].mean())
    print(df.groupby(['model','pool'])['diff'].mean())
