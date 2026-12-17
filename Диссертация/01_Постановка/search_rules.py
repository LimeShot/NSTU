"""Exploratory selection on ONLY 1,500 real training pairs. Pool 4 checks the screen winner."""
from neural_compare import setup,data,np,HERE,LinearSVC,f1_score,Pool,StratifiedGroupKFold
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import normalize
import pandas as pd
ROOT=HERE/'Поиск'
def scores(task,g):
    f,ids,val,y,s,X=task
    syn=np.flatnonzero(s>0)
    error=np.zeros(len(y))
    grad=np.zeros(len(y))
    prob=np.zeros(len(y))
    for tr,va in StratifiedGroupKFold(3,shuffle=True,random_state=811).split(ids,y[ids],g[ids]):
        fit,check=ids[tr],ids[va]
        assert not set(g[fit])&set(g[check])
        lr=LogisticRegression(C=10,max_iter=400).fit(X[fit],y[fit])
        def residual(index):
            return lr.predict_proba(X[index])-np.eye(3)[y[index]]
        r=residual(check)
        error[check]=-r[np.arange(len(check)),y[check]]
        G=r.T@X[check]/len(check)
        h=residual(syn)
        prob[syn]+=-h[np.arange(len(syn)),y[syn]]/3
        grad[syn]+=((X[syn]@G.T)*h).sum(1)/3
    return error,1-prob,grad

def greedy(A,n,weights=None):
    covered=np.zeros(A.shape[0])
    picks=[]
    for i in range(n):
        gain=np.maximum(A-covered[:,None],0)
        if weights is not None: gain*=weights[:,None]
        j=gain.sum(0).argmax() if not picks else None
        if picks:
            total=gain.sum(0)
            total[picks]=-np.inf
            j=total.argmax()
        picks.append(j)
        covered=np.maximum(covered,A[:,j])
    return picks

def covariance(R,S,n):
    # Approximate class covariance about real class centroid, greedy squared Frobenius residual.
    R,S=R-R.mean(0),S-R.mean(0)
    q=((R@S.T)**2).mean(0)
    penalty=np.zeros(len(S))
    diag=(S**2).sum(1)**2
    selected=[]
    for i in range(n):
        v=2*(i+1)*q-2*penalty-diag
        v[selected]=-np.inf
        j=v.argmax()
        selected.append(j)
        penalty+=(S@S[j])**2
    return selected

def run(f):
    task=next(t for t in setup() if t[0]==f)
    _,ids,val,y,s,X=task
    g=data()[2]
    error,prob,grad=scores(task,g)
    rows=[]
    def evaluate(sub,weight=1.):
        train=np.r_[ids,np.array(sub,dtype=int)]
        assert not set(g[train])&set(g[val])
        model=LinearSVC(dual=True,C=1,random_state=42,max_iter=3000)
        model.fit(X[train],y[train],sample_weight=np.r_[np.ones(len(ids)),np.full(len(sub),weight)])
        return 100*f1_score(y[val],model.predict(X[val]),average='macro')
    base=evaluate([])
    for p in (1,2,3,4):
        chosen={}
        for c in range(3):
            real=ids[y[ids]==c]
            sub=np.flatnonzero((s==p)&(y==c))
            A=X[real]@X[sub].T
            order=np.random.default_rng(7329+100*f+p*5+c).permutation(len(sub))
            def add(name,index):
                chosen.setdefault(name,[]).extend(sub[index])
            add('random',order[:100])
            add('sparse',np.argsort(np.partition(X[ids]@X[sub].T,-10,axis=0)[-10])[:100])
            add('near',np.argsort(-A.max(0))[:100])
            add('center',np.argsort(-A.mean(0))[:100])
            add('confidence',np.argsort(-prob[sub])[:100])
            add('boundary',np.argsort(np.abs(prob[sub]-.5))[:100])
            add('gradient',np.argsort(-grad[sub])[:100])
            add('coverage',greedy(A,100))
            add('error_cover',greedy(A,100,error[real]))
            add('covariance',covariance(X[real],X[sub],100))
            accepted=np.argsort(-prob[sub])[:750]
            add('filtered_error',accepted[greedy(A[:,accepted],100,error[real])])
        for method,sub in chosen.items():
            assert len(set(sub))==300 and np.all(np.bincount(y[sub])==100)
            result=evaluate(sub)
            rows.append((f,p,method,base,result,result-base))
        result=evaluate(chosen['random'],.5)
        rows.append((f,p,'random_half',base,result,result-base))
    return rows
if __name__=='__main__':
    with Pool(5) as w: results=w.map(run,range(5))
    df=pd.DataFrame(sum(results,[]),columns='fold pool method base f1 gain'.split())
    df.to_csv(ROOT/'screen.csv',index=False)
    b=df.pivot(index=['pool','fold'],columns='method',values='gain')
    delta=b.sub(b.random,axis=0)
    winner=delta.loc[1:3].mean().drop('random').idxmax()
    print('winner on 1-3',winner)
    print(b.groupby(level=0).mean().T.round(3))
    print('winner vs random',delta[winner].unstack().round(3))
