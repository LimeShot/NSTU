"""Check whether regional effects repeat across different prompt pools."""
from region_dose import OUT,KEY,pd
from itertools import combinations
df=pd.read_csv(OUT/'curves.csv')
k=['half','draw','region']
for sz,q in df.groupby('size'):
    r=q.pivot(index=k+['pool'],columns='dose',values='gain')
    r['second']=r[60]-r[30]
    for col in [30,'second',60]:
        values=[]
        for i,j in combinations(range(1,5),2):
            x=r[col].unstack('pool')[[i,j]].dropna()
            x=x[x[i].groupby(level=k[:2]).transform('size')>=2]
            z=x-x.groupby(level=k[:2]).transform('mean')
            values.append(round(z[i].corr(z[j]),3))
        print(sz,col,values)
