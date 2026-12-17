from pathlib import Path
import pandas as pd
for path in sorted(Path(__file__).parent.glob('pilot_k*.csv')):
    if 'switch' in path.stem:
        continue
    df=pd.read_csv(path)
    print(path.name,len(df),df.groupby('fold').base.first().mean())
    a=df.pivot(index=['fold','pool','rep','n'],columns='strategy',values='gain')
    print(a.groupby('n').mean().round(3).to_string())
    b=a.xs(450,level='n')
    print(b.groupby('pool').mean().round(2).to_string())
    print(b.groupby('fold').mean().round(2).to_string())
    for col in ['sparse','dense_high','dense_low','sparse_high','sparse_low']:
        d=b[col]-b.random
        print(col,'vs random',d.mean().round(3), (d>0).sum(),d.count())
    contrasts=pd.DataFrame({'mixed':(a.dense_high+a.sparse_high-a.dense_low-a.sparse_low)/2,
                            'density':(a.dense_high+a.dense_low-a.sparse_high-a.sparse_low)/2})
    print(contrasts.groupby(['pool','n']).mean().round(3))
    for ref in ('random','sparse','sparse_high'):
        delta=(a.sparse_low-a[ref]).unstack('n')
        print('sparse_low minus',ref)
        print(delta.agg(['mean','std','count']).round(3))
        print('fold means',delta.groupby('fold').mean().round(3).to_numpy().T)
    print('sparse_low gains per 150 by fold')
    curve=a.sparse_low.unstack('n').groupby('fold').mean()
    print(curve.diff(axis=1).fillna(curve).round(3))

for path in sorted(Path(__file__).parent.glob('pilot_k*_switch.csv')):
    ref=pd.read_csv(str(path).replace('_switch',''))
    ix=['fold','pool','rep']
    prev=ref[ref.strategy=='sparse_low'].pivot(index=ix,columns='n',values='gain')
    post=pd.read_csv(path).pivot(index=ix,columns='strategy',values='gain')
    assert (prev[300]-post.sparse_low).abs().max()<1e-8
    print(path.name,'second batch')
    print(post.sub(prev[150],axis=0).mean().round(3))
    print(post.sub(post.sparse_low,axis=0).groupby('fold').mean().round(3).to_string())
