from stress import *
inputs,y,g,s=data()
new=pd.read_json(OUT/'generated.jsonl',lines=True)
rng=np.random.default_rng(591)
blind=[]
for arm,part in new.groupby('arm'):
    for c in range(3):
        for j in rng.choice(part.index[part.label==c],2,replace=False):
            row=new.loc[j]
            blind.append((arm,j,c,row.aspect,row.text))
for p in range(1,5):
    for c in range(3):
        for j in rng.choice(np.flatnonzero((s==p)&(y==c)),2,replace=False):
            t,a=inputs[j].split('\nАспект: ')
            blind.append((str(p),j,c,a,t[7:]))
rng.shuffle(blind)
blind=pd.DataFrame(blind,columns=['source','id','label','aspect','text'])
if __name__=='__main__':
    for i,r in blind.iterrows(): print(i,r.aspect,'|',r.text)
# Exploratory model judgement from text and aspect. ? ambiguous, x target missing/unreliable.
judgments='2 2 2 ? 2 0 2 0 2 2 1 1 ? 1 0 0 ? 0 1 ? 0 1 ? x ? x 0 0 1 0 2 1 1 ? 1 2 1 0 ? 1 ? 1 2 2 ? 0 1 0'.split()
assert len(judgments)==len(blind)
blind['assessment']=judgments
blind['status']=['unclear' if t in ['?','x'] else ('same' if int(t)==c else 'different') for t,c in zip(judgments,blind.label)]
blind.drop(columns=['text','aspect']).to_csv(OUT/'audit.csv',index=False)
if __name__=='__main__':
    print(pd.crosstab(blind.source.str.isnumeric(),blind.status))
    print(blind[blind.status=='different'].drop(columns=['text','aspect']))
