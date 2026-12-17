import os
os.environ['HF_HUB_OFFLINE']='1'
from compare_versions import ROOT,MODELS,tasks,r
from stress import setup,data,geo,OUT,pd,LinearSVC,f1_score,np
from neural_pilot import CACHE,MODEL,REV
import torch
from transformers import AutoModel,AutoTokenizer
from sklearn.preprocessing import normalize
from collections import Counter
import json
rows=[]
todo=tasks()
for tag,model in MODELS.items():
    directory=OUT/'deepseek' if tag=='v4' else ROOT/tag
    for j in todo:
        obj=json.loads((directory/r.path(j).name).read_text())
        assert obj['anchors']==j['anchors'] and obj['model']==model and r.valid(obj)
        for i,x in zip(obj['anchors'],json.loads(obj['answer'])['items']):
            rows.append((tag,j['fold'],j['arm'],j['label'],i,x['aspect'].strip(),x['text'].strip(),obj['usage']['cost']/5))
df=pd.DataFrame(rows,columns='model fold arm label anchor aspect text cost'.split())
assert len(df)==540 and (df.groupby(['model','fold','arm','label']).size()==5).all()
_,_,g,_=data()
known=set(g)
df['name_ok']=[a.casefold() in t.casefold() for t,a in zip(df.text,df.aspect)]
df['overlap']=[' '.join(t.lower().split()) in known for t in df.text]
df['length']=df.text.str.split().str.len()
assert not df.overlap.any()
tok=AutoTokenizer.from_pretrained(MODEL,revision=REV)
net=AutoModel.from_pretrained(MODEL,revision=REV,add_pooling_layer=False).eval().to('cuda',dtype=torch.bfloat16)
texts=['Текст: '+t+'\nАспект: '+a for t,a in zip(df.text,df.aspect)]
vectors=[]
with torch.no_grad():
    for i in range(0,len(df),20):
        batch=tok(texts[i:i+20],truncation=True,max_length=128,padding=True,return_tensors='pt').to('cuda')
        h=net(**batch).last_hidden_state.float()
        mask=batch.attention_mask[:,:,None]
        vectors.append(((h*mask).sum(1)/mask.sum(1)).cpu().numpy())
vec=np.concatenate(vectors)
raw=np.load(CACHE/'emb.npy')
res=[]
for f,ids,val,y,s,X in setup():
    if f>2: break
    part=df[df.fold==f]
    assert set(part.anchor)<=set(ids) and all(y[part.anchor]==part.label)
    Z=normalize(vec-raw[ids].mean(0))
    def score(A,b):
        clf=LinearSVC(dual=True,C=1,random_state=42,max_iter=3000).fit(A,b)
        return 100*f1_score(y[val],clf.predict(X[val]),average='macro'),clf
    base,clf=score(X[ids],y[ids])
    df.loc[part.index,'agree']=(clf.predict(Z[part.index])==part.label).astype(int)
    for tag,q in part.groupby('model'):
        for arm,sub in [('all',q),*q.groupby('arm')]:
            result=score(np.vstack([X[ids],Z[sub.index]]),np.r_[y[ids],sub.label])[0]
            res.append((f,tag,arm,base,result,result-base))
    d,m,_=geo(X,y,ids,ids,10,True)
    sim=Z[part.index]@X[ids].T
    near=np.argsort(-sim,axis=1)[:,:10]
    strength=np.take_along_axis(sim,near[:,-1:],1).ravel()
    mix=1-sum(((y[ids][near]==c).mean(1))**2 for c in range(3))
    a=strength<np.median(d)
    b=mix<=np.median(m)
    for label,metric in [('sparse',a),('low',a&b),('high',a&~b)]:
        df.loc[part.index,label]=metric.astype(float)
df.drop(columns=['text','aspect']).to_csv(ROOT/'versions.csv',index=False)
results=pd.DataFrame(res,columns='fold model arm base f1 gain'.split())
results.to_csv(ROOT/'versions_f1.csv',index=False)
print(df.groupby('model').agg({'name_ok':'sum','text':'nunique','length':'mean','cost':'sum','agree':'mean'}))
print(df.groupby(['model','arm'])[['sparse','low','high']].sum())
print(results[results.arm=='all'].pivot(index='model',columns='fold',values='gain'))
print(results.groupby(['model','arm']).gain.mean().unstack())
