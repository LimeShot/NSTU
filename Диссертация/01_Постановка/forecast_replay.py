"""Retrospective check on previous OpenRouter batches with the original real splits."""
from forecast_model import *
def replay():
    raw=pd.concat([pd.read_csv(OUT/f'steps{f}.csv') for f in range(3)])
    # Only use internal labels for the decision. Compare with all four prompt strategies.
    tools=['random','sparse','sparse_low','sparse_high']
    a=raw[(raw.n==0)&(raw.k==10)&raw.name.isin(tools)]
    table=a.groupby(['fold','name']).gain_in.mean().unstack()
    winner=table.idxmax(axis=1)
    target=table[['sparse_low','sparse_high']].idxmax(axis=1)
    print(table,winner,target)
    v=pd.read_csv(HERE/'Поиск/versions_f1.csv')
    old=pd.read_csv(OUT/'deepseek_eval.csv').groupby(['fold','arm'],as_index=False).gain.mean()
    old['model']='v4_30'
    b=pd.concat([v[v.arm!='all'],old]).pivot(index=['fold','model'],columns='arm',values='gain')
    b['pick']=[row[winner[f]] for (f,m),row in b.iterrows()]
    b['target']=[row[target[f]] for (f,m),row in b.iterrows()]
    print(b.groupby(level='model').mean().round(3))
    b.to_csv(ROOT/'replay.csv')
if __name__=='__main__': replay()
