from stress import *
a=pd.read_csv(OUT/'gpu.csv')
assert len(a)==80
b=a.pivot(index=['fold','rep'],columns='name',values='f1')
b['base']=a.groupby(['fold','rep']).base.first()
print('GPU',b.mean().round(3))
def diff(d):
    print(d.name,round(d.mean(),3),round(d.median(),3),int((d>0).sum()),len(d),d.groupby(level='fold').mean().round(3).tolist())
for col in b:
    diff((b[col]-b.sparse_low).rename(col+' minus low'))
for col in b:
    if col.startswith('extra'):
        diff((b[col]-b.extra_sparse_low).rename(col+' minus continued'))
a=pd.read_csv(OUT/'matched.csv')
print('matched',a.n.min(),a.n.max(),a.change.mean())
print(a.groupby(['k','name'])[['density','mix','support','f1']].mean())
for k in (10,20):
    b=a[a.k==k].pivot(index=['fold','pool','rep'],columns='name',values='f1')
    diff((b.low-b.high).rename('matched low-high'))
    df=pd.read_csv(OUT/'decisions.csv')
    b=df[df.k==k].set_index(['fold','pool','rep','n'])
    print('mean',b[['sparse_low','random','sparse','geo','constant']].mean())
    print('initial 300 low',b.sparse_low.unstack().iloc[:,:2].sum(axis=1).mean())
    for col in ['random','sparse','sparse_high','dense_low','dense_high','geo']:
        diff((b[col]-b.sparse_low).xs(300,level='n').rename(col+' third minus continued'))
inputs,y,g,s=data()
print('real/synth overlap',len(set(g[s==0])&set(g[s>0])),'old duplicates',sum(s>0)-len(set(g[s>0])))
for p in range(5):
    rows=np.flatnonzero(s==p)
    print(p,'unique',len(set(g[rows])),'missing aspect',sum(inputs[i].split('\nАспект: ')[1].lower() not in g[i] for i in rows))
new=pd.read_json(OUT/'generated.jsonl',lines=True)
print('new',new.groupby('arm').text.nunique())
print('repeated anchors',new.groupby('arm').anchor.nunique(),new.anchor.nunique())
