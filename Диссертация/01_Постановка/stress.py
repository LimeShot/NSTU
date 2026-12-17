from neural_compare import setup,data,np,HERE,LinearSVC,f1_score,Pool
import pandas as pd
OUT=HERE/'Проверка'
names=['sparse_low','sparse_high','dense_low','dense_high']
def geo(X,y,ids,pool,k,selfmatch=False):
    sim=X[pool]@X[ids].T
    if selfmatch: np.fill_diagonal(sim,-np.inf)
    near=np.argsort(-sim,axis=1)[:,:k]
    strength=np.take_along_axis(sim,near[:,-1:],1).ravel()
    probs=np.stack([(y[ids][near]==c).mean(1) for c in range(3)],axis=1)
    mix=1-(probs**2).sum(1)
    return strength,mix,probs[np.arange(len(pool)),y[pool]]
def masks(d,m):
    a=d<np.median(d)
    b=m<=np.median(m)
    return dict(zip(names+[ 'random','sparse'],[a&b,a&~b,~a&b,~a&~b,np.ones(len(d),bool),a]))
def pick(order,mask,y,n,skip=()):
    avail=order[mask[order]]
    if len(skip): avail=avail[~np.isin(avail,skip)]
    sub=np.concatenate([avail[y[avail]==i][:n] for i in range(3)])
    assert len(sub)==3*n
    return sub
def run(f):
    _,ids,val,y,s,X=next(t for t in setup() if t[0]==f)
    _,_,g,_=data()
    inner=np.flatnonzero((s==0)&~np.isin(g,g[np.r_[ids,val]]))
    assert len(inner)>1000 and not set(g[inner])&set(g[val])
    check=np.r_[inner,val]
    cache={}
    def score(sub):
        key=tuple(sorted(sub))
        if key not in cache:
            train=np.r_[ids,np.array(key,dtype=int)]
            pred=LinearSVC(dual=True,C=1,random_state=42,max_iter=3000).fit(X[train],y[train]).predict(X[check])
            cache[key]=np.array([100*f1_score(y[ix],pr,average='macro') for ix,pr in zip([inner,val],np.split(pred,[len(inner)]))])
        return cache[key]
    base=score([])
    results=[]
    for p in range(1,5):
        pool=np.flatnonzero(s==p)
        z=y[pool]
        for k in (10,20):
            d,m,support=geo(X,y,ids,pool,k)
            sets=masks(d,m)
            for rep in range(3):
                order=np.random.default_rng(5011+100*f+rep+10*p).permutation(len(pool))
                for n in (0,150,300):
                    first=pick(order,sets['sparse_low'],z,n//3)
                    start=score(pool[first])
                    for name,mask in sets.items():
                        sub=pick(order,mask,z,50,first)
                        xs=X[pool[sub]]
                        div=1-np.mean([np.linalg.norm(group.mean(0))**2 for group in np.split(xs,3)])
                        assert len(np.unique(np.r_[first,sub]))==n+150
                        end=score(pool[np.r_[first,sub]])
                        results.append((f,p,k,rep,n,name,d[sub].mean(),m[sub].mean(),div,support[sub].mean(),len(inner),*base,*start,*(end-start)))
        print(f,p,len(results),flush=True)
    pd.DataFrame(results,columns='fold pool k rep n name density mix div support inner_size base_in base start_in start gain_in gain'.split()).to_csv(OUT/f'steps{f}.csv',index=False)
if __name__=='__main__':
    with Pool(5) as workers: workers.map(run,range(5))
