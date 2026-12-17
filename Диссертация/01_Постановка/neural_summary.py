"""Descriptive paired differences in macro-F1 percentage points."""
from pathlib import Path
import pandas as pd

def summarize(a):
    print('gain',a.mean().round(3).to_dict())
    for ref in ('random','sparse','sparse_high'):
        d=(a.sparse_low-a[ref]).dropna()
        fold=d.groupby(level='fold').mean()
        print('low vs',ref,'pairs',len(d),'mean',round(d.mean(),3),'folds',fold.round(3).tolist())

for name in ['neural_svm','neural_tune']:
    path=Path(__file__).with_name(name+'.csv')
    if not path.exists(): continue
    df=pd.read_csv(path)
    print(name,len(df),'base',df.groupby('fold').base.first().mean())
    ix=['fold','pool','rep']
    for k in (10,20):
        sub=df[df.k==k]
        single=sub[sub['mode']=='single']
        if name=='neural_svm':
            print(k,single.pivot_table(index='n',columns='strategy',values='gain').round(3).to_string())
            print(single.groupby(['n','strategy']).size().unstack().to_string())
        a=single[single.n==300].pivot(index=ix,columns='strategy',values='gain')
        if name=='neural_tune':
            a['random']=df[df.strategy=='random'].set_index(ix).gain
        print(k,'300')
        summarize(a)
        if name=='neural_svm':
            prev=single[(single.n==150)&(single.strategy=='sparse_low')].set_index(ix).gain
            b=sub[sub['mode']=='switch'].pivot(index=ix,columns='strategy',values='gain')
            assert (b.sparse_low-a.sparse_low).abs().max()<1e-8
            print(k,'second 150')
            summarize(b.sub(prev,axis=0))

repeat=Path(__file__).with_name('neural_repeats.csv')
if repeat.exists():
    df=pd.concat([pd.read_csv(repeat.with_name('neural_tune.csv')),pd.read_csv(repeat)])
    idx=['fold','rep']
    base=df.groupby(idx).base.first()
    rand=df[df.strategy=='random'].set_index(idx).f1
    print('base and random',base.mean(),rand.mean())
    for k in (10,20):
        target=df[(df.strategy=='sparse_low')&(df.k==k)].set_index(idx).f1
        d=target-rand
        print(k,'f1',target.mean(),'gain',d.mean(),'median',d.median(),'wins',sum(d>0),'of',len(d))
        print(d.unstack().round(3))
        print('means by fold',d.groupby(level='fold').mean().round(3).tolist())
        print('means by seed group',d.groupby(level='rep').mean().round(3).tolist())
