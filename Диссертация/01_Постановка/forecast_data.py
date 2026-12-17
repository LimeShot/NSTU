from stress import *
from neural_pilot import CACHE
from sklearn.preprocessing import normalize
from scipy.linalg import cho_factor,cho_solve
from sklearn.cluster import KMeans
from sklearn.model_selection import StratifiedGroupKFold
from scipy.special import softmax
ROOT=HERE/'Прогноз'
SIZES=[150,300,600,1500,3000]
ARMS=names+['random','sparse']
def task(f,size):
    _,y,g,s=data()
    real=np.flatnonzero(s==0)
    train,val=list(StratifiedGroupKFold(5,shuffle=True,random_state=123).split(real,y[real],g[real]))[f]
    rng=np.random.default_rng(90731+f)
    quotas=[size//3]*3 if size!=3000 else [1250,1100,650]
    ids=np.concatenate([rng.permutation(train[y[train]==c])[:n] for c,n in enumerate(quotas)])
    inner=train[~np.isin(g[train],g[ids])]
    assert len(ids)==size and not set(g[inner])&set(g[ids]) and not set(g[train])&set(g[val])
    E=np.load(CACHE/'emb.npy')
    X=normalize(E-E[ids].mean(0))
    return ids,inner,val,y,s,X
def metric(y,p):
    c=np.bincount(y*3+p,minlength=9).reshape(3,3)
    return 200*np.mean(c.diagonal()/(c.sum(0)+c.sum(1)))
class Fast:
    # Exact multi-output ridge regression with class one-hot targets and an unpenalized intercept.
    def __init__(self,X,y,train,check):
        self.X=X
        self.y=y
        self.check=check
        self.T=np.eye(3)[y]
        A=X[train].astype(float)
        H=A.T@A
        H.flat[::len(H)+1]+=1
        H[-1,-1]-=1
        self.inv=cho_solve(cho_factor(H),np.eye(len(H)))
        self.w=self.inv@(A.T@self.T[train])
    def extend(self,ids):
        A=self.X[ids].astype(float)
        temp=self.inv@A.T
        update=cho_solve(cho_factor(np.eye(len(A))+A@temp),self.T[ids]-A@self.w)
        return self.w+temp@update
def design(X): return np.column_stack([X,np.ones(len(X),np.float32)])
def features(X,y,ref,points,k,own=False):
    sim=X[points]@X[ref].T
    if own: np.fill_diagonal(sim,-np.inf)
    near=np.argpartition(-sim,k-1,axis=1)[:,:k]
    d=np.take_along_axis(sim,near,axis=1).min(1)
    prs=np.array([(y[ref][near]==c).mean(1) for c in range(3)]).T
    support=prs[np.arange(len(points)),y[points]]
    return d,1-(prs**2).sum(1),support
def desc(X,y,ix,d,m,sup):
    means=np.stack([X[ix[y[ix]==c]].mean(0) for c in range(3) if np.any(y[ix]==c)])
    return [d.mean(),d.std(),m.mean(),m.std(),sup.mean(),1-(means**2).sum(1).mean()]
def plan(X,y,ids,pool):
    d,m,sup=features(X,y,ids,pool,10)
    r,t,u=features(X,y,ids,ids,10,True)
    R=masks(r,t)
    base={}
    for name,b in R.items():
        base[name]=desc(X,y,ids[b],r[b],t[b],u[b])+[b.mean()]
    return masks(d,m),base,(d,m,sup)
def batch_features(X,y,ids,idx,geom,sub,orig):
    d,m,sup=geom
    z=idx[sub]
    out=desc(X,y,z,d[sub],m[sub],sup[sub])
    sims=X[z]@X[ids].T
    match=y[z,None]==y[ids]
    a=np.where(match,sims,-2).max(1)
    b=np.where(~match,sims,-2).max(1)
    cov=np.where(match,sims,0).max(0).mean()
    return out+[a.mean(),b.mean(),(a-b).std(),cov,np.mean(a>b),np.linalg.norm(X[z].mean(0)),np.mean((X[z]@orig)**2)]
cols='density d_sd mix m_sd support div'.split()
header='fold size pool rep n arm n_inner base start_i start gain_i gain'.split()+['r_'+c for c in cols+['mass']]+cols+' near other margin_sd cover win shift logit2'.split()
def run(pair):
    f,size=pair
    ids,inner,val,y,s,X=task(f,size)
    check=np.r_[inner,val]
    D=design(X)
    def score(w):
        p=(D[check]@w).argmax(1)
        return np.array([metric(y[inner],p[:len(inner)]),metric(y[val],p[len(inner):])])
    root=Fast(D,y,ids,check)
    base=score(root.w)
    rows=[]
    for p in range(1,5):
        pool=np.flatnonzero(s==p)
        z=y[pool]
        sets,info,geom=plan(X,y,ids,pool)
        for rep in range(3):
            # Common history per fold, pool and size. Vary only the next portion.
            prior_order=np.random.default_rng(9330+f*10+p).permutation(len(pool))
            order=np.random.default_rng(90000+100*f+10*p+rep).permutation(len(pool))
            for n in (0,150,300):
                first=pick(prior_order,sets['sparse_low'],z,n//3)
                current=root if n==0 else Fast(D,y,np.r_[ids,pool[first]],check)
                start=score(current.w)
                for name,mask in sets.items():
                    sub=pick(order,mask,z,50,first)
                    assert not np.intersect1d(first,sub).size
                    w=current.extend(pool[sub])
                    if f==0 and p==1 and rep==0 and name=='sparse_low':
                        direct=Fast(D,y,np.r_[ids,pool[first],pool[sub]],check)
                        assert np.allclose(w,direct.w,atol=1e-8)
                    gain=score(w)-start
                    feat=batch_features(X,y,ids,pool,geom,sub,root.w[:-1])
                    rows.append([f,size,p,rep,n,name,len(inner),base[1],*start,*gain,*info[name],*feat])
    pd.DataFrame(rows,columns=header).to_csv(ROOT/f'portions_{size}_{f}.csv',index=False)
    print(f,size,base,flush=True)
if __name__=='__main__':
    with Pool(5) as w: w.map(run,[(f,size) for size in SIZES for f in range(5)],chunksize=1)
