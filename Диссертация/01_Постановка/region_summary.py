from pathlib import Path
import pandas as pd
import numpy as np
root=Path(__file__).parent/'Области'
df=pd.read_csv(root/'curves.csv')
plans=pd.read_csv(root/'plans.csv')
keys=['half','draw','size','pool']
for size,q in df.groupby('size'):
    print('size',size,'regions',len(q)//2)
    a=q.pivot(index=keys+['region'],columns='dose',values='gain')
    a[0]=0
    print('fixed',a.mean().round(3).to_dict(),'second',(a[60]-a[30]).mean())
    for col in ('common','mass_only','geometry'):
        b=q.pivot(index=keys+['region'],columns='dose',values=col)
        b[0]=0
        pred=b.idxmax(axis=1)
        result=a.to_numpy()[np.arange(len(a)),b.to_numpy().argmax(axis=1)]
        print(col,'MAE',round((q[col]-q.gain).abs().mean(),3),'choice',pred.value_counts().to_dict(),'gain',round(result.mean(),3))
        for x,y in [(a[30],b[30]),(a[60]-a[30],b[60]-b[30])]:
            def center(v):return v-v.groupby(level=keys).transform('mean')
            print('r',round(center(x).corr(center(y)),3))
    sub=plans[plans['size']==size]
    print('eligible',sub[sub.rule=='equal'].eligible.value_counts().to_dict())
    for model in ['ridge','svm']:
        table=sub.pivot(index=keys,columns='rule',values=model)
        for rule in ['mass_only','sparse','geometry']:
            delta=table[rule]-table.equal
            print(model,rule,round(delta.mean(),3),'by half',delta.groupby(level='half').mean().round(3).tolist(),'pool',delta.groupby(level='pool').mean().round(3).tolist(),'wins,ties',sum(delta>0),sum(delta==0))
