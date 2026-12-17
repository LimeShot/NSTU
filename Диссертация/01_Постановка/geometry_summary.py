from pathlib import Path
import pandas as pd
df=pd.read_csv(Path(__file__).parent/'Прогноз/geometry_curves.csv')
assert len(df)==1800
for size,q in df.groupby('size'):
    print(size)
    print(q.query('n==450').groupby('arm')[['density','mix','support','ridge','svm']].mean().round(4))
    a=q.pivot(index=['split','pool','arm'],columns='n',values='ridge')
    b=a.diff(axis=1)
    b[150]=a[150]
    print(b.groupby('arm').mean().round(3))
    for model in ['ridge','svm']:
        r=q.query('n==450').pivot(index=['split','pool'],columns='arm',values=model)
        d=r.dense_high-r.dense_low
        s=r.sparse_high-r.sparse_low
        for key,x in [('dense',d),('sparse',s),('interaction',d-s),('density',(r.sparse_high+r.sparse_low-r.dense_high-r.dense_low)/2),('dense_low-random',r.dense_low-r.random),('sparse_high-random',r.sparse_high-r.random)]:
            v=x.groupby('split').mean()
            print(model,key,round(x.mean(),3),sum(v>0),x.groupby('pool').mean().round(2).tolist(),v.groupby(v.index//5).mean().round(2).tolist())
