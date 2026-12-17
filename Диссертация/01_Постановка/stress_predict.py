"""Outer validation and synthetic pool are both excluded from fitting the regressor."""
from stress import *
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline

def feats(frame,cols):
    n=frame.n.to_numpy()[:,None]/150
    x=frame[cols].to_numpy()
    return np.hstack([n,n*n,x,n*x])

df=pd.concat([pd.read_csv(OUT/f'steps{i}.csv') for i in range(5)],ignore_index=True)
assert len(df)==2160
a=df[df.name.isin(names)].copy()
rows=[]
for (f,k),part in a.groupby(['fold','k']):
    for p in range(1,5):
        tr=part[part.pool!=p]
        te=part[part.pool==p].copy()
        best=tr.groupby('name').gain_in.mean().idxmax()
        for key,cols in [('volume',[]),('density',['density']),('geo',['density','mix','div']),('labels',['density','mix','div','support'])]:
            model=make_pipeline(StandardScaler(),Ridge(alpha=10))
            model.fit(feats(tr,cols),tr.gain_in)
            te[key]=model.predict(feats(te,cols))
        te['constant']=best
        te['by_n']=te.n.map(tr.groupby('n').apply(lambda d:d.groupby('name').gain_in.mean().idxmax()))
        rows.append(te)
pred=pd.concat(rows)
pred.to_csv(OUT/'forecast.csv',index=False)
ix=['fold','pool','k','rep','n']
dec=[]
for key,group in pred.groupby(ix):
    a=group.set_index('name')
    rec=dict(zip(ix,key))
    for label in ('density','geo','labels'):
        chosen=a[label].idxmax()
        rec[label]=a.loc[chosen,'gain']
        rec[label+'_choice']=chosen
        rec[label+'_stop']=rec[label] if a[label].max()>0 else 0
    for label in ('constant','by_n'):
        rec[label]=a.loc[a[label].iloc[0],'gain']
    rec['oracle']=a.gain.max()
    dec.append(rec)
res=df.pivot(index=ix,columns='name',values='gain').join(pd.DataFrame(dec).set_index(ix)).reset_index()
res.to_csv(OUT/'decisions.csv',index=False)
for k in (10,20):
    b=res[res.k==k]
    z=pred[pred.k==k]
    print('k',k,'inner',df.inner_size.unique())
    print(b.groupby('n')[names+['random','sparse','density','geo','geo_stop','labels','constant','by_n','oracle']].mean().round(3).to_string())
    for method in ('volume','density','geo','labels'):
        print(method,'MAE',abs(z[method]-z.gain).mean().round(3),'corr',z[method].corr(z.gain).round(3))
    print('zero MAE',z.gain.abs().mean().round(3))
    print(b.groupby('fold')[['random','sparse','sparse_low','constant','geo']].mean().round(3))
    for col in ['random','sparse','constant','sparse_low']:
        d=b.geo-b[col]
        print('geo minus',col,round(d.mean(),3),d.groupby(b.fold).mean().round(3).tolist())
    print('choices',pd.crosstab(b.n,b.geo_choice))
