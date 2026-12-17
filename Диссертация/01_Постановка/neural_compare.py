from neural_pilot import CACHE, HERE, data, np
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import f1_score
from sklearn.svm import LinearSVC
from sklearn.preprocessing import normalize
from multiprocessing import Pool
import csv

def setup():
    _,y,g,s=data()
    real=np.flatnonzero(s==0)
    split=StratifiedGroupKFold(5,shuffle=True,random_state=123)
    X=np.load(CACHE/'emb.npy')
    assert len(X)==len(y) and np.isfinite(X).all()
    for f,(train,val) in enumerate(split.split(real,y[real],g[real])):
        rng=np.random.default_rng(42+f)
        ids=np.concatenate([rng.choice(train[y[train]==c],500,replace=False) for c in range(3)])
        assert not set(g[ids]).intersection(g[val])
        yield f,ids,val,y,s,normalize(X-X[ids].mean(0))

def choices(task):
    f,ids,val,y,s,X=task
    for p in range(1,5):
        pool=np.flatnonzero(s==p)
        sim=X[pool]@X[ids].T
        near=np.argsort(-sim,axis=1)[:,:20]
        for k in (10,20):
            strength=np.take_along_axis(sim,near[:,k-1:k],1).ravel()
            mix=1-sum(((y[ids][near[:,:k]]==c).mean(1))**2 for c in range(3))
            sparse=strength<np.median(strength)
            low=mix<=np.median(mix)
            masks=dict(random=np.ones(len(pool),bool),sparse=sparse,sparse_low=sparse&low,
                       sparse_high=sparse&~low,dense_low=~sparse&low,dense_high=~sparse&~low)
            for rep in range(2):
                order=np.random.default_rng(100*f+rep).permutation(len(pool))
                def pick(name,n,exclude=()):
                    available=order[masks[name][order]]
                    if len(exclude): available=available[~np.isin(pool[available],exclude)]
                    groups=[available[y[pool[available]]==c][:n] for c in range(3)]
                    if min(map(len,groups))==n:
                        return pool[np.concatenate(groups)]
                first=pick('sparse_low',50)
                for name in masks:
                    for n in (50,100,150):
                        sub=pick(name,n)
                        if sub is not None: yield (f,p,k,rep,name,3*n,'single'),sub
                    if first is not None:
                        second=pick(name,50,first)
                        if second is not None:
                            yield (f,p,k,rep,name,300,'switch'),np.r_[first,second]

HEADER='fold pool k rep strategy n mode base f1 gain'.split()
def run(fold):
    task=next(t for t in setup() if t[0]==fold)
    f,ids,val,y,s,X=task
    cache={}
    def score(sub):
        key=tuple(sorted(sub))
        if key not in cache:
            train=np.r_[ids,np.array(key,dtype=int)]
            pred=LinearSVC(dual=True,C=1,random_state=42,max_iter=3000).fit(X[train],y[train]).predict(X[val])
            cache[key]=100*f1_score(y[val],pred,average='macro')
        return cache[key]
    base=score([])
    rows=[]
    for key,sub in choices(task):
        result=score(sub)
        rows.append((*key,base,result,result-base))
    print(f,len(rows),base,flush=True)
    return rows

if __name__=='__main__':
    with Pool(5) as workers:
        results=workers.map(run,range(5))
    with (HERE/'neural_svm.csv').open('w',newline='') as fp:
        w=csv.writer(fp)
        w.writerow(HEADER)
        for part in results: w.writerows(part)
