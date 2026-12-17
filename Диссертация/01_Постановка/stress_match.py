"""Pair candidates by class and nearest density rank in the sparse half."""
from stress import *
def run(f):
    _,ids,val,y,s,X=next(t for t in setup() if t[0]==f)
    out=[]
    _,_,g,_=data()
    for p in range(1,5):
        pool=np.flatnonzero(s==p)
        z=y[pool]
        prev=None
        for k in (10,20):
            d,m,support=geo(X,y,ids,pool,k)
            sets=masks(d,m)
            bins=np.stack([sets[name] for name in names]).argmax(0)
            change=np.nan if prev is None else np.mean(prev!=bins)
            prev=bins
            rng=np.random.default_rng(763+p+f*10)
            pairs=[]
            for c in range(3):
                a=np.flatnonzero(sets['sparse_low']&(z==c))
                b=np.flatnonzero(sets['sparse_high']&(z==c))
                # Match as many as possible with cosine similarity difference <=0.005.
                a=a[np.argsort(d[a])]
                b=b[np.argsort(d[b])]
                i=j=0
                paired=[]
                while i<len(a) and j<len(b):
                    gap=d[a[i]]-d[b[j]]
                    if abs(gap)<=.005:
                        paired.append((a[i],b[j]))
                        i+=1
                        j+=1
                    elif gap<0: i+=1
                    else: j+=1
                pairs.append(np.array(paired))
            cap=min(map(len,pairs))
            for r in range(3):
                chosen=np.concatenate([q[rng.choice(len(q),min(cap,100),replace=False)] for q in pairs])
                for name,sub in zip(['low','high'],chosen.T):
                    train=np.r_[ids,pool[sub]]
                    model=LinearSVC(dual=True,C=1,random_state=42,max_iter=3000).fit(X[train],y[train])
                    pred=model.predict(X[val])
                    out.append([f,p,k,r,change,cap,name,len(sub),d[sub].mean(),m[sub].mean(),support[sub].mean(),100*f1_score(y[val],pred,average='macro')])
    return out
if __name__=='__main__':
    with Pool(3) as workers: rows=workers.map(run,range(5))
    pd.DataFrame(sum(rows,[]),columns='fold pool k rep change cap name n density mix support f1'.split()).to_csv(OUT/'matched.csv',index=False)
