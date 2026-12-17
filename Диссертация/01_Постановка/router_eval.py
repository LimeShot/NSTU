from router_pilot import DIR,ARMS,valid,jobs,np,json
from stress import setup,data,geo,OUT,pd,LinearSVC,f1_score
from neural_pilot import CACHE,MODEL,REV
import torch
from transformers import AutoModel,AutoTokenizer
from sklearn.preprocessing import normalize
import sys
tasks={(a['fold'],a['arm'],a['j']):a for a in jobs()}
rows=[]
cost=0
for path in sorted(DIR.glob('*.json')):
    obj=json.loads(path.read_text())
    f,a,j=obj['fold'],obj['arm'],obj['j']
    assert obj['anchors']==tasks[f,a,j]['anchors'] and valid(obj)
    cost+=obj['usage']['cost']
    for i,x in zip(obj['anchors'],json.loads(obj['answer'])['items']):
        rows.append((f,a,j,i,obj['label'],x['aspect'].strip(),x['text'].strip()))
df=pd.DataFrame(rows,columns='fold arm batch anchor label aspect text'.split())
print('n,cost',len(df),cost)
assert len(df)==360 and (df.groupby(['fold','arm','label']).size()==10).all()
if '--blind' in sys.argv:
    for i,r in df.groupby(['arm','label']).sample(n=2,random_state=717).sample(frac=1,random_state=33).iterrows():
        print(r.aspect,'|',r.text)
    sys.exit()
_,_,g,_=data()
df['name_ok']=[bool(a) and a.lower() in t.lower() for t,a in zip(df.text,df.aspect)]
known=set(g)
df['overlap']=[' '.join(t.lower().split()) in known for t in df.text]
print('exact copies',df.overlap.sum(),'duplicates',df.text.duplicated().sum())
assert not df.overlap.any()
tok=AutoTokenizer.from_pretrained(MODEL,revision=REV,local_files_only=True)
model=AutoModel.from_pretrained(MODEL,revision=REV,local_files_only=True,add_pooling_layer=False).eval().to('cuda',dtype=torch.bfloat16)
texts=['Текст: '+t+'\nАспект: '+a for t,a in zip(df.text,df.aspect)]
vec=[]
with torch.no_grad():
    for i in range(0,len(df),16):
        batch=tok(texts[i:i+16],truncation=True,max_length=128,padding=True,return_tensors='pt').to('cuda')
        h=model(**batch).last_hidden_state.float()
        mask=batch.attention_mask[:,:,None]
        vec.append(((h*mask).sum(1)/mask.sum(1)).cpu().numpy())
vec=np.concatenate(vec)
raw=np.load(CACHE/'emb.npy')
out=[]
for f,ids,val,y,s,X in setup():
    if f>2: break
    part=df[df.fold==f]
    assert set(part.anchor)<=set(ids) and all(y[part.anchor]==part.label)
    Z=normalize(vec-raw[ids].mean(0))
    def score(A,b):
        model=LinearSVC(dual=True,C=1,random_state=42,max_iter=3000).fit(A,b)
        return 100*f1_score(y[val],model.predict(X[val]),average='macro')
    base=score(X[ids],y[ids])
    for arm,q in part.groupby('arm'):
        gain=score(np.vstack([X[ids],Z[q.index]]),np.r_[y[ids],q.label])-base
        out.append((f,arm,base,gain))
        df.loc[q.index,'gain']=gain
    for k in (10,20):
        d,m,_=geo(X,y,ids,ids,k,True)
        sim=Z[part.index]@X[ids].T
        near=np.argsort(-sim,axis=1)[:,:k]
        strength=np.take_along_axis(sim,near[:,-1:],1).ravel()
        mix=1-sum(((y[ids][near]==c).mean(1))**2 for c in range(3))
        a=strength<np.median(d)
        b=mix<=np.median(m)
        for label,metric in [('sparse',a),('low',a&b),('high',a&~b),('mix',mix),('density',strength)]:
            df.loc[part.index,label+str(k)]=metric.astype(float)
df.drop(columns=['text','aspect']).to_csv(OUT/'deepseek_eval.csv',index=False)
print(df.groupby('arm').mean(numeric_only=True).T.round(3))
print(pd.DataFrame(out,columns=['fold','arm','base','gain']).pivot(index='fold',columns='arm',values='gain').round(3))
blind=df.groupby(['arm','label']).sample(n=2,random_state=717).sample(frac=1,random_state=33).copy()
blind['assessment']='2 ? 1 2 ? 1 0 0 2 2 ? 0 2 0 2 0 ? 0 ? ? 0 1 0 1'.split()
blind['status']=['unclear' if t=='?' else ('same' if int(t)==c else 'different') for t,c in zip(blind.assessment,blind.label)]
print(blind.status.value_counts())
blind[['fold','arm','anchor','label','assessment','status']].to_csv(OUT/'deepseek_audit.csv')
