from search_rules import setup,ROOT,Pool,LinearSVC,f1_score,pd,np
def run(f):
    _,ids,val,y,s,X=next(t for t in setup() if t[0]==f)
    out=[]
    for p in (1,2,3,4):
        for r in range(12):
            rng=np.random.default_rng(86401+100*f+1000*p+r)
            sub=np.concatenate([rng.choice(np.flatnonzero((s==p)&(y==c)),100,replace=False) for c in range(3)])
            train=np.r_[ids,sub]
            model=LinearSVC(dual=True,C=1,random_state=42,max_iter=3000).fit(X[train],y[train])
            out.append((f,p,r,100*f1_score(y[val],model.predict(X[val]),average='macro')))
    return out
if __name__=='__main__':
    with Pool(5) as w: rows=w.map(run,range(5))
    controls=pd.DataFrame(sum(rows,[]),columns='fold pool rep f1'.split())
    controls.to_csv(ROOT/'random.csv',index=False)
    b=pd.read_csv(ROOT/'screen.csv')
    ix=['fold','pool']
    ref=controls.groupby(ix).f1.mean()
    d=b.pivot(index=ix,columns='method',values='f1').sub(ref,axis=0)
    print('random gain', (ref-b.groupby(ix).base.first()).mean())
    print(d.groupby(level='pool').mean().T.assign(mean=d.mean(),wins=(d>0).sum()).round(3))
    print(d.groupby(level='fold').mean()[['error_cover','coverage','covariance']])
