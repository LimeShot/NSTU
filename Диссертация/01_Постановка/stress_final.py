"""Paired uncertainty conditional on fixed fitted models. Resample whole texts inside folds."""
from stress import *
arms=['base','random','sparse','sparse_low']
_,y,g,s=data()
a=pd.read_csv(OUT/'full.csv').pivot(index='fold',columns='arm',values='f1')[arms]
assert a.shape==(5,4) and not a.isna().any().any()
print(a.round(3))
print(a.mean())
rng=np.random.default_rng(116)
seen=set()
sim=[]
for f in range(5):
    rows=[np.load(OUT/f'full_{f}_{arm}.npz') for arm in arms]
    idx=rows[0]['idx']
    assert all(np.array_equal(r['idx'],idx) and np.array_equal(r['y'],y[idx]) for r in rows)
    assert not set(g[idx])&seen
    seen.update(g[idx])
    groups,code=np.unique(g[idx],return_inverse=True)
    G=len(groups)
    cm=np.zeros((G,len(arms),9))
    for j,r in enumerate(rows):
        np.add.at(cm[:,j,:],(code,3*y[idx]+r['pred']),1)
    w=rng.multinomial(G,np.ones(G)/G,size=3000)
    c=(w@cm.reshape(G,-1)).reshape(-1,len(arms),3,3)
    sim.append((200*c.diagonal(axis1=2,axis2=3)/(c.sum(2)+c.sum(3))).mean(2))
assert len(seen)==len(set(g[s==0]))
b=np.mean(sim,axis=0)
for i,arm in enumerate(arms[:-1]):
    diff=a.sparse_low-a[arm]
    print('low vs',arm,'delta',diff.mean(),'wins',sum(diff>0),'conditional interval',np.quantile(b[:,3]-b[:,i],[.025,.975]),'leave-one-fold means',((diff.sum()-diff)/4).round(3).tolist())
print('DeepSeek')
z=pd.read_csv(OUT/'deepseek_eval.csv')
print(z.groupby('arm')[['name_ok','sparse10','low10','high10']].sum())
print(z.groupby(['fold','arm'])[['sparse10','low10','high10','gain']].mean().round(3))
d=pd.read_csv(OUT/'forecast.csv')
for k in (10,20):
    q=d[d.k==k]
    r=q.groupby(['fold','pool','rep','n'])[['geo','gain']].rank()
    print('rank corr',k,r.corr().iloc[0,1])
