from forecast_data import *
from sklearn.ensemble import ExtraTreesRegressor, RandomForestRegressor,ExtraTreesClassifier
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from itertools import combinations
def load():
    a=pd.concat([pd.read_csv(ROOT/f'portions_{sz}_{f}.csv') for sz in SIZES for f in range(5)],ignore_index=True)
    assert len(a)==5400 and a.notna().all().all()
    a['local']=np.where(a.arm=='sparse_low',a.n,0)
    return a
keys=['fold','size','pool','n','rep']
real=['size','n','local']+['r_'+c for c in cols+['mass']]
allcols=real+header[19:]
def trees():
    return ExtraTreesRegressor(n_estimators=80,min_samples_leaf=6,random_state=178,n_jobs=1)
def train(tr):
    return trees().fit(tr[real],tr['rank_i'])
def rank(a):
    a=a[a.arm.isin(names)].copy()
    a['rank_i']=a.groupby(keys).gain_i.rank()
    a['rank_o']=a.groupby(keys).gain.rank()
    return a
def fit(f):
    df=load()
    a=rank(df[df.fold==f])
    preds=[]
    for p in range(1,5):
        tr=a[a.pool!=p]
        te=a[a.pool==p].copy()
        te['pre']=train(tr).predict(te[real])
        te['post']=trees().fit(tr[allcols],tr.rank_i).predict(te[allcols])
        te['forest']=RandomForestRegressor(n_estimators=80,min_samples_leaf=6,random_state=178).fit(tr[allcols],tr.gain_i).predict(te[allcols])
        te['ridge']=make_pipeline(StandardScaler(),Ridge(alpha=15)).fit(tr[allcols],tr.gain_i).predict(te[allcols])
        te['sign']=ExtraTreesClassifier(n_estimators=80,min_samples_leaf=6,random_state=178).fit(tr[allcols],tr.gain_i>0).predict_proba(te[allcols])[:,1]
        te['volume']=te.set_index(['size','n']).index.map(tr.groupby(['size','n']).gain_i.mean())
        te['fixed']=te['size'].map(tr.groupby(['size','arm']).gain_i.mean().unstack().idxmax(axis=1))
        preds.append(te)
    return pd.concat(preds)
def report(df,a):
    print('portions, actual external gain')
    b=df.pivot(index=keys,columns='arm',values='gain')
    for method in ['pre','post','ridge','forest','sign']:
        ix=a.groupby(keys)[method].idxmax()
        choice=a.loc[ix].set_index(keys)
        b[method]=choice.gain
        b[method+'_arm']=choice.arm
        print(method,'rank corr',round(a.groupby(keys)[method].rank().corr(a.rank_o),3),'winner',round((choice.rank_o==4).mean(),3))
    b['constant']=a[a.arm==a.fixed].set_index(keys).gain
    b['max']=a.groupby(keys).gain.max()
    b.to_csv(ROOT/'choices.csv')
    print(b.groupby(level='size')[['random','sparse','constant','pre','post','forest','ridge','sign','max']].mean().round(3))
    for label,q in [('all',a),('1500',a[a['size']==1500])]:
        print(label,'MAE zero',q.gain.abs().mean(),'MAE',q[['volume','ridge','forest']].sub(q.gain,axis=0).abs().mean().round(3).to_dict())
        print('sign accuracy',((q.sign>.5)==(q.gain>0)).mean(),'always positive',(q.gain>0).mean(),'inner-outer correlation',q.gain_i.corr(q.gain))
        print('prior winners on inner data', (q.loc[q.groupby(keys).gain_i.idxmax()].rank_o==4).mean())
    for size,part in a.groupby('size'):
        wide=part.pivot(index=['fold','pool','n','arm'],columns='rep',values='gain')
        ctr=wide-wide.groupby(level=[0,1,2]).transform('mean')
        best=part.loc[part.groupby(keys).gain.idxmax()].pivot(index=['fold','pool','n'],columns='rep',values='arm')
        us=list(combinations(range(3),2))
        print('repro',size,'centered corr, same winner, sign',np.round(np.mean([[ctr[i].corr(ctr[j]),(best[i]==best[j]).mean(),((wide[i]>0)==(wide[j]>0)).mean()] for i,j in us],axis=0),3))
if __name__=='__main__':
    with Pool(5) as w: a=pd.concat(w.map(fit,range(5)),ignore_index=True)
    a.to_csv(ROOT/'predictions.csv',index=False)
    report(load(),a)
