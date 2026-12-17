from forecast_model import *
def budget(f):
    df=load()
    a=rank(df[df.fold==f])
    models={p:train(a[a.pool!=p]) for p in range(1,5)}
    results=[]
    for size in SIZES:
        ids,inner,val,y,s,X=task(f,size)
        D=design(X)
        root=Fast(D,y,ids,val)
        base=metric(y[val],(D[val]@root.w).argmax(1))
        def svm(z):
            tr=np.r_[ids,np.array(z,dtype=int)]
            clf=LinearSVC(dual=True,C=1,max_iter=3000,random_state=42).fit(X[tr],y[tr])
            return metric(y[val],clf.predict(X[val]))
        check=size in [150,600,1500]
        svm0=svm([]) if check else np.nan
        for p in range(1,5):
            pool=np.flatnonzero(s==p)
            sets,desc0,_=plan(X,y,ids,pool)
            fixed=a[(a.pool!=p)&(a['size']==size)].groupby('arm').gain_i.mean().idxmax()
            history=[]
            for n in (0,150,300):
                options=pd.DataFrame([[size,n,150*history.count(arm),*desc0[arm]] for arm in names],columns=real)
                history.append(names[models[p].predict(options).argmax()])
            policies=dict(adaptive=history,random=['random']*3,sparse=['sparse']*3,constant=[fixed]*3,low=['sparse_low']*3)
            for rep in range(3):
                order=np.random.default_rng(411600+100*f+10*p+rep).permutation(len(pool))
                cache={}
                for rule,seq in policies.items():
                    chosen=np.array([],dtype=int)
                    fallback=0
                    for arm in seq:
                        avail=order[~np.isin(order,chosen)]
                        preferred=avail[sets[arm][avail]]
                        spare=avail[~sets[arm][avail]]
                        for c in range(3):
                            take=preferred[y[pool[preferred]]==c][:50]
                            fallback+=50-len(take)
                            chosen=np.r_[chosen,take,spare[y[pool[spare]]==c][:50-len(take)]]
                    z=pool[chosen]
                    assert len(set(z))==450 and all(np.bincount(y[z])==150)
                    key=tuple(sorted(z))
                    if key not in cache:
                        gain=metric(y[val],(D[val]@root.extend(z)).argmax(1))-base
                        score=svm(z)-svm0 if check else np.nan
                        cache[key]=(gain,score)
                    results.append((size,f,p,rep,rule,'/'.join(seq),base,svm0,fallback,*cache[key]))
        print(f,size,flush=True)
    return results
if __name__=='__main__':
    with Pool(5) as w: rows=w.map(budget,range(5))
    a=pd.DataFrame(sum(rows,[]),columns='size fold pool rep rule schedule base svm0 fallback gain svm_gain'.split())
    a.to_csv(ROOT/'budget.csv',index=False)
    for name in ['gain','svm_gain']:
        d=a.dropna(subset=[name]).pivot(index=['size','fold','pool','rep'],columns='rule',values=name)
        print(name,d.groupby(level='size').mean().round(3))
        for size,q in d.groupby(level='size'):
            print(size,(q.adaptive-q.random).groupby(level='fold').mean().round(3).tolist())
    print(a[a.rule=='adaptive'].drop_duplicates(['size','fold','pool']).schedule.value_counts())
