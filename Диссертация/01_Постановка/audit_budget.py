"""Plan a blind, one-round audit. Uses no test data. Writes fresh templates only."""
import csv
import json
from itertools import combinations
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors
from audit_selection import DATA, read, features, LABELS

HERE = Path(__file__).resolve().parent

def main():
    path = DATA / 'synthetic_aspect_attr_v3_batch_5.json'
    with path.open(encoding='utf8') as f:
        raw = [json.loads(line) for line in f]
    pool = list(read(path))
    train = list(read(DATA / 'train_no_test_overlap.jsonl'))
    rng = np.random.default_rng(42)
    real = []
    for y in LABELS:
        rows = [r for r in train if r[-1] == y]
        real.extend(rows[i] for i in rng.choice(len(rows), 500, replace=False))
    vec = TfidfVectorizer(analyzer='char_wb', ngram_range=(3,5))
    r = vec.fit_transform([features(x,1) for x in real])
    s = vec.transform([features(x,1) for x in pool])
    labels = np.array([x[-1] for x in real])
    y = np.array([x[-1] for x in pool])
    conflict = np.array([x['overall_sentiment'] != x['label'] for x in raw])
    model = LogisticRegression(C=1, max_iter=500)
    model.fit(r,labels)
    p = model.predict_proba(s)
    loss = -np.log(p[np.arange(len(y)), np.searchsorted(model.classes_,y)])
    idx = NearestNeighbors(metric='cosine',n_neighbors=20).fit(r).kneighbors(s,return_distance=False)
    freq = np.column_stack([(labels[idx]==c).mean(axis=1) for c in LABELS])
    scores = {'random':rng.random(len(y)), 'loss':loss, 'entropy':-(p*np.log(p)).sum(axis=1),
              'mix':1-(freq**2).sum(axis=1),'conflict_loss':np.where(conflict,loss,-np.inf)}
    tie = rng.random(len(y))
    ranks = {}
    for key,score in scores.items():
        rank = np.zeros(len(y),dtype=int)
        for c in LABELS:
            ids = np.flatnonzero((y==c)&np.isfinite(score))
            order = ids[np.lexsort((tie[ids],-score[ids]))]
            rank[order] = np.arange(1,len(ids)+1)
        ranks[key]=rank
    for quota in [10,20,40]:
        sets = {key:set(np.flatnonzero((v>0)&(v<=quota))) for key,v in ranks.items()}
        union = sorted(set.union(*sets.values()))
        print('B',quota*3,'union',len(union),'double',2*len(union))
        if quota in (10,20):
            suffix = '_30' if quota==10 else ''
            for key,ids in sets.items():
                print(key,'conflicts',sum(conflict[list(ids)]))
            for a,b in combinations(sets,2):
                print(a,b,'shared',len(sets[a]&sets[b]))
            order = (rng if quota==20 else np.random.default_rng(30)).permutation(union)
            with (HERE/f'budget_key{suffix}.csv').open('w',encoding='utf-8-sig',newline='') as f:
                out = csv.writer(f)
                out.writerow(['id','line_1based','label','overall',*ranks])
                for j,i in enumerate(order,1):
                    out.writerow([j,i+1,y[i],raw[i]['overall_sentiment'],*[rank[i] for rank in ranks.values()]])
            with (HERE/f'budget_blind_template{suffix}.csv').open('w',encoding='utf-8-sig',newline='') as f:
                out = csv.writer(f)
                out.writerow(['id','текст','цель','оценка_цели','общий_тон','комментарий'])
                for j,i in enumerate(order,1):
                    out.writerow([j,raw[i]['text'],raw[i]['aspect']['text'],'','',''])
if __name__ == '__main__':
    main()
