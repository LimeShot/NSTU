"""Cross-fit local dose response on disjoint halves of CABSAR train."""
from forecast_data import (HERE, CACHE, data, np, pd, Pool, normalize, StratifiedGroupKFold,
                           KMeans, features, Fast, design, metric, LinearSVC)
from threadpoolctl import threadpool_limits
from sklearn.ensemble import ExtraTreesRegressor
from itertools import product

OUT=HERE/'Области'
KEY=['half','draw','size','pool']
GEO=['mass','density','mix','support','div','entropy','margin']
META=['size','dose']
TASKS=list(product(range(2),range(8),(150,600)))

def setup(t, repeat=False):
    half,draw,size=t
    _,y,g,s=data()
    real=np.flatnonzero(s==0)
    split=StratifiedGroupKFold(2,shuffle=True,random_state=73819)
    halves=[real[v] for _,v in split.split(real,y[real],g[real])]
    assert not set(g[halves[0]])&set(g[halves[1]])
    avail=halves[half]
    rng=np.random.default_rng(74471+half*100+draw)
    ids=np.concatenate([rng.permutation(avail[y[avail]==i])[:size//3] for i in range(3)])
    val=avail[~np.isin(g[avail],g[ids])]
    assert len(ids)==size and len(val)>1000
    E=np.load(CACHE/'emb.npy',mmap_mode='r')
    X=normalize(E-E[ids].mean(0))
    km=KMeans(n_clusters=6,n_init=5,random_state=213).fit(X[ids])
    sim=X@normalize(km.cluster_centers_).T
    region=sim.argmax(1)
    margin=np.diff(np.sort(sim[ids],axis=1)[:,-2:],axis=1).ravel()
    d,m,u=features(X,y,ids,ids,10,True)
    geom={}
    for i in range(6):
        b=region[ids]==i
        z=ids[b]
        freq=np.bincount(y[z],minlength=3)/len(z)
        geom[i]=[b.mean(),d[b].mean(),m[b].mean(),u[b].mean(),
                 1-np.sum(X[z].mean(0)**2),1-freq@freq,margin[b].mean()]
    allowed=~pd.Series(g).duplicated(keep=False).to_numpy()
    pools={}
    for p in range(1,5):
        sets={}
        for i in range(6):
            groups=[rng.permutation(np.flatnonzero(allowed&(s==p)&(region==i)&(y==c))) for c in range(3)]
            if min(map(len,groups))>=20:
                if repeat and min(map(len,groups))<40: continue
                start=20 if repeat else 0
                sets[i]=np.stack([a[start:start+20] for a in groups],1).ravel()
        pools[p]=sets
    D=design(X)
    root=Fast(D,y,ids,val)
    def score(sub):
        w=root.extend(sub) if len(sub) else root.w
        return metric(y[val],(D[val]@w).argmax(1))
    def svm(sub):
        ind=np.r_[ids,sub]
        clf=LinearSVC(dual=True,C=1,max_iter=3000,random_state=42).fit(X[ind],y[ind])
        return metric(y[val],clf.predict(X[val]))
    return geom,pools,score,svm

def curves(t, repeat=False):
    with threadpool_limits(limits=1):
        geom,pools,score,_=setup(t, repeat)
        base=score([])
        rows=[]
        for p,sets in pools.items():
            for i,seq in sets.items():
                for n in (30,60):
                    rows.append([*t,p,i,n,*geom[i],base,score(seq[:n])-base])
        return rows

def predict(df):
    for (half,p),te in df.groupby(['half','pool']):
        tr=df[(df.half!=half)&(df.pool!=p)]
        for label,cols in [('mass_only',META+['mass']),('geometry',META+GEO)]:
            model=ExtraTreesRegressor(n_estimators=120,min_samples_leaf=8,random_state=881)
            model.fit(tr[cols],tr.gain)
            df.loc[te.index,label]=model.predict(te[cols])
        df.loc[te.index,'common']=te.set_index(META).index.map(tr.groupby(META).gain.mean())
    return df

def allocate(a):
    # At equal total count, maximize the sum of predicted isolated gains.
    options=np.array([v for v in product(range(3),repeat=len(a)) if sum(v)==len(a)])
    values=np.column_stack([np.zeros(len(a)),a])
    return 30*options[values[np.arange(len(a)),options].sum(1).argmax()]

def evaluate(arg):
    t,frame=arg
    with threadpool_limits(limits=1):
        geom,pools,score,svm=setup(t)
        rows=[]
        for p,sets in pools.items():
            if len(sets)<2: continue
            q=frame[frame.pool==p]
            ix=sorted(sets)
            plans={'equal':np.full(len(ix),30)}
            for col in ('mass_only','geometry'):
                a=q.pivot(index='region',columns='dose',values=col).loc[ix,[30,60]]
                plans[col]=allocate(a.to_numpy())
            count=len(ix)//2
            sparse=np.full(len(ix),30)
            order=np.argsort([geom[i][1] for i in ix])
            sparse[order[:count]]=60
            sparse[order[-count:]]=0
            plans['sparse']=sparse
            cache={}
            for name,v in plans.items():
                sub=np.concatenate([sets[i][:n] for i,n in zip(ix,v)])
                assert len(np.unique(sub))==len(sub)==30*len(ix)
                if tuple(v) not in cache: cache[tuple(v)]=(score(sub),svm(sub))
                rows.append([*t,p,name,len(ix),','.join(map(str,ix)),','.join(map(str,v)),*cache[tuple(v)]])
        return rows

if __name__=='__main__':
    with Pool(4) as w:
        df=pd.DataFrame(sum(w.map(curves,TASKS),[]),columns=KEY+['region','dose']+GEO+['base','gain'])
        df=predict(df)
        df.to_csv(OUT/'curves.csv',index=False)
        print('curves',len(df),flush=True)
        args=[(t,q) for t,q in df.groupby(KEY[:3])]
        out=pd.DataFrame(sum(w.map(evaluate,args),[]),columns=KEY+['rule','eligible','regions','plan','ridge','svm'])
        out.to_csv(OUT/'plans.csv',index=False)
        print(out.groupby(['size','rule'])[['ridge','svm']].mean())
