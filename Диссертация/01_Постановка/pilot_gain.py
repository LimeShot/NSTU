"""Run from repo root with Paper/.venv/bin/python. No official test data."""
import os
for var in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[var]='1'
import csv
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from scipy.sparse import vstack
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import f1_score
from sklearn.svm import LinearSVC
from sklearn.neighbors import NearestNeighbors
from audit_selection import read, DATA, LABELS, TfidfVectorizer, features

K=int(os.getenv('PILOT_K','20'))
MODE=int(os.getenv('PILOT_MODE','2'))
SUFFIX='' if MODE==2 else '_append'
SWITCH=os.getenv('PILOT_SWITCH')=='1'
if SWITCH:
    SUFFIX+='_switch'

def run(task):
    fold, train, val = task
    rows=list(read(DATA/'train_no_test_overlap.jsonl'))
    y=np.array([LABELS.index(x[-1]) for x in rows])
    rng=np.random.default_rng(42+fold)
    ids=np.concatenate([rng.choice(train[y[train]==c],500,replace=False) for c in range(3)])
    vec=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),min_df=2,dtype=np.float32)
    def texts(items):
        return [features(x,MODE) for x in items]
    X=vec.fit_transform(texts(rows[i] for i in ids))
    V=vec.transform(texts(rows[i] for i in val))
    def score(A,b):
        model=LinearSVC(C=1,dual=True,random_state=42).fit(A,b)
        return 100*f1_score(y[val],model.predict(V),average='macro')
    base=score(X,y[ids])
    known={x[0] for x in rows}
    nn=NearestNeighbors(metric='cosine',n_neighbors=K).fit(X)
    out=[]
    for path in sorted(DATA.glob('synthetic*aspect*.json')):
        pool=[x for x in read(path) if x[0] not in known]
        S=vec.transform(texts(pool))
        z=np.array([LABELS.index(x[-1]) for x in pool])
        d,idx=nn.kneighbors(S)
        mix=1-sum(((y[ids][idx]==c).mean(axis=1))**2 for c in range(3))
        dense=d[:,-1]<=np.median(d[:,-1])
        mixed=mix>np.median(mix)
        masks={'random':np.ones(len(z),bool),'sparse':~dense}
        for a,b in [('dense',dense),('sparse',~dense)]:
            for name,m in [('low',~mixed),('high',mixed)]:
                masks[a+'_'+name]=b&m
        for rep in range(2):
            order=np.random.default_rng(100*fold+rep+10*(2-MODE)).permutation(len(z))
            if SWITCH:
                first=np.concatenate([order[(masks['sparse_low'] & (z==c))[order]][:50] for c in range(3)])
                assert len(first)==150
                order=order[~np.isin(order,first)]
            for name,mask in masks.items():
                groups=[order[(mask & (z==c))[order]] for c in range(3)]
                for n in ((50,) if SWITCH else (50,100,150)):
                    if min(map(len,groups))<n:
                        continue
                    sub=np.concatenate([g[:n] for g in groups])
                    if SWITCH:
                        sub=np.r_[first,sub]
                    result=score(vstack([X,S[sub]]),np.r_[y[ids],z[sub]])
                    out.append([fold,path.stem,rep,name,len(sub),base,result,result-base])
        print(fold,path.stem,len(out),flush=True)
    return out

if __name__=='__main__':
    rows=list(read(DATA/'train_no_test_overlap.jsonl'))
    split=StratifiedGroupKFold(5,shuffle=True,random_state=123)
    tasks=[(i,t,v) for i,(t,v) in enumerate(split.split(rows,[x[-1] for x in rows],[x[0] for x in rows]))]
    with Pool(5) as workers:
        results=workers.map(run,tasks)
    with Path(__file__).with_name(f'pilot_k{K}{SUFFIX}.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow('fold pool rep strategy n base f1 gain'.split())
        for part in results:
            writer.writerows(part)
