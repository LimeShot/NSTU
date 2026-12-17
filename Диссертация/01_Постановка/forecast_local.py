"""Small additional screen: localized, potentially overlapping candidate neighborhoods."""
from forecast_model import *
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits
localcols='size mass entropy radius concentration density mix support loss neg pos'.split()
def runlocal(pair):
    f,size=pair
    ids,inner,val,y,s,X=task(f,size)
    g=data()[2]
    error=np.zeros(len(y))
    for tr,va in StratifiedGroupKFold(3,shuffle=True,random_state=945).split(ids,y[ids],g[ids]):
        aux=LogisticRegression(C=10,max_iter=500).fit(X[ids[tr]],y[ids[tr]])
        prob=aux.predict_proba(X[ids[va]])
        error[ids[va]]=1-prob[np.arange(len(va)),y[ids[va]]]
    root=Fast(design(X),y,ids,np.r_[inner,val])
    check=np.r_[inner,val]
    def score(w):
        p=(root.X[check]@w).argmax(1)
        return np.array([metric(y[inner],p[:len(inner)]),metric(y[val],p[len(inner):])])
    base=score(root.w)
    with threadpool_limits(limits=1):
        km=KMeans(n_clusters=8,random_state=92,n_init=5).fit(X[ids])
    centers=normalize(km.cluster_centers_)
    d,m,sup=features(X,y,ids,ids,10,True)
    result=[]
    for p in range(1,5):
        pool=np.flatnonzero(s==p)
        cos=X[pool]@centers.T
        for arm in range(8):
            b=km.labels_==arm
            probs=np.bincount(y[ids[b]],minlength=3)/sum(b)
            sim=X[ids[b]]@centers[arm]
            feats=[size,b.mean(),1-(probs**2).sum(),sim.mean(),sim.std(),d[b].mean(),m[b].mean(),sup[b].mean(),error[ids[b]].mean(),probs[2],probs[1]]
            lists=[]
            for c in range(3):
                ix=np.flatnonzero(y[pool]==c)
                lists.append(ix[np.argsort(-cos[ix,arm])[:100]])
            for rep in range(3):
                order=np.random.default_rng(7741+100*f+10*p+rep).permutation(len(pool))
                def draw(seq): return np.concatenate([order[np.isin(order,q)][:20] for q in seq])
                sub=draw(lists)
                if arm==0:
                    control=draw([np.flatnonzero(y[pool]==c) for c in range(3)])
                    ref=score(root.extend(pool[control]))-base
                    if rep==0: refs=[]
                    refs.append(ref[1])
                gain=score(root.extend(pool[sub]))-base
                result.append([f,p,arm,rep,*feats,np.mean(cos[sub].argmax(1)==arm),*gain,refs[rep]])
    return result
if __name__=='__main__':
    with Pool(3) as w: rows=w.map(runlocal,[(f,size) for size in (150,600,1500) for f in range(5)])
    df=pd.DataFrame(sum(rows,[]),columns=['fold','pool','region','rep',*localcols,'hit','gain_i','gain','random'])
    ix=['fold','pool','rep','size']
    df['rank_i']=df.groupby(ix).gain_i.rank()
    df['rank_o']=df.groupby(ix).gain.rank()
    for (f,p),te in df.groupby(['fold','pool']):
        tr=df[(df.fold==f)&(df.pool!=p)]
        model=trees().fit(tr[localcols],tr.rank_i)
        df.loc[te.index,'pred']=model.predict(te[localcols])
        df.loc[te.index,'prior']=te.set_index(['size','region']).index.map(tr.groupby(['size','region']).gain_i.mean())
    df.to_csv(ROOT/'local.csv',index=False)
    for sz,q in df.groupby('size'):
        print('size',sz,'nearest center fraction',q.hit.mean(),'random gain',q.random.mean())
        for method in ('pred','prior','loss'):
            pick=q.loc[q.groupby(ix)[method].idxmax()]
            print(method,'rank corr',q.groupby(ix)[method].rank().corr(q.rank_o),'winner',np.mean(pick.rank_o==8),'vs random',(pick.gain-pick.random).mean(),'by fold',(pick.gain-pick.random).groupby(pick.fold).mean().round(3).tolist())
