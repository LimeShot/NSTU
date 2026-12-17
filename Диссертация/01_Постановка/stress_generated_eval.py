from stress import *
from neural_pilot import CACHE,MODEL,REV
import torch
from transformers import AutoModel,AutoTokenizer
from sklearn.preprocessing import normalize

torch.set_num_threads(4)
df=pd.read_json(OUT/'generated.jsonl',lines=True)
assert len(df)==120 and not df.duplicated(['arm','j']).any()
f,ids,val,y,s,X=next(setup())
inputs,_,g,_=data()
assert set(df.anchor)<=set(ids)
tok=AutoTokenizer.from_pretrained(MODEL,revision=REV,local_files_only=True)
model=AutoModel.from_pretrained(MODEL,revision=REV,local_files_only=True,add_pooling_layer=False).eval().to('cuda',dtype=torch.bfloat16)
# Check precision drift against eight cached real examples.
new=['Текст: '+t+'\nАспект: '+a for t,a in zip(df.text,df.aspect)]
raw=np.load(CACHE/'emb.npy')
texts=new+[inputs[i] for i in ids[:8]]
vectors=[]
with torch.no_grad():
    for i in range(0,len(texts),8):
        batch=tok(texts[i:i+8],truncation=True,max_length=128,padding=True,return_tensors='pt').to('cuda')
        h=model(**batch).last_hidden_state.float()
        mask=batch.attention_mask[:,:,None]
        vectors.append(((h*mask).sum(1)/mask.sum(1)).cpu().numpy())
v=np.concatenate(vectors)
center=raw[ids].mean(0)
print('Repeated GPU centered cosine',np.sum(normalize(v[-8:]-center)*X[ids[:8]],1))
Z=normalize(v[:-8]-center)
np.save(OUT/'generated_emb.npy',Z)
df['name_ok']=[a.casefold() in t.casefold() for t,a in zip(df.text,df.aspect)]
df['copy']=[' '.join(t.lower().split()) in set(g) for t in df.text]
df['same_label']=df.label==y[df.anchor]
df['anchor_sim']=(Z*X[df.anchor]).sum(1)
print('duplicates',df.text.duplicated().sum(),'truncated',sum(df.reason!='stop'))
assert df.same_label.all()
def score(A,b):
    model=LinearSVC(dual=True,C=1,random_state=42,max_iter=3000).fit(A,b)
    return 100*f1_score(y[val],model.predict(X[val]),average='macro')
base=score(X[ids],y[ids])
print('baseline',base)
for arm,part in df.groupby('arm'):
    assert np.all(np.bincount(part.label)==10)
    print(arm,score(np.vstack([X[ids],Z[part.index]]),np.r_[y[ids],part.label])-base)
for k in (10,20):
    d,m,_=geo(X,y,ids,ids,k,True)
    similarity=Z@X[ids].T
    near=np.argsort(-similarity,axis=1)[:,:k]
    strength=np.take_along_axis(similarity,near[:,-1:],1).ravel()
    mix=1-sum(((y[ids][near]==c).mean(1))**2 for c in range(3))
    a=strength<np.median(d)
    b=mix<=np.median(m)
    df['sparse'+str(k)]=a
    df['low'+str(k)]=a&b
    df['high'+str(k)]=a&~b
    df['mix'+str(k)]=mix
print(df.groupby('arm').mean(numeric_only=True).T.round(3))
df.drop(columns=['text','aspect']).to_csv(OUT/'generation.csv',index=False)
