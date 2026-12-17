"""Paired pilot at fixed agreement, CABSAR train only. See План_сочетаний.md."""
from compose import input_data, encode, HERE, N
from check_mix import layouts
from compare import group_data, original_vectors, bases, VIEWS
from collections import defaultdict
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score
from sklearn.preprocessing import normalize
from sklearn.svm import LinearSVC
from threadpoolctl import threadpool_limits

ARMS = ("uniform", "0+", "0-", "+-")
SHIFTS = range(0, N, 15)


def lookup(series, original):
    """Cover all nine joins per block. Keys are (target id, other id)."""
    vectors = {}
    for reverse in (False, True):
        texts, y, groups, src, ids, turns, prompts, path = input_data(series, reverse)
        if not path.exists():
            encode(series, reverse)
        with np.load(path) as cache:
            assert np.array_equal(ids, cache["ids"]) and np.array_equal(turns, cache["turns"])
            feats = cache["features"]
            a, b = cache["check_features"], original[cache["check_idx"]]
            cos = (a*b).sum(-1) / (np.linalg.norm(a, axis=-1)*np.linalg.norm(b, axis=-1))
            assert cos.min() > .99
        for k, block in enumerate(ids):
            for op in ([1] if reverse else [0, 1]):
                by_id = dict(zip(block.ravel(), feats[k, op]))
                source = dict(zip(block.ravel(), prompts[12*k+6*op:12*k+6*op+6]))
                for l, r in zip(block[0], np.roll(block[1], turns[k]*op)):
                    expected = " ".join(groups[[l,r]])
                    for u, v in [(l,r), (r,l)]:
                        body, name = source[u].rsplit("\nАспект: ", 1)
                        assert body.removeprefix("Текст: ").lower() == expected
                        assert texts[u].endswith("\nАспект: "+name)
                        assert (u,v) not in vectors
                        vectors[u,v] = by_id[u]
    assert len(vectors) == 18*N
    return ids, vectors


def variants(ids, vectors, y):
    counts = defaultdict(list)
    for shift in SHIFTS:
        for arm, pairs in layouts(np.roll(ids, shift, axis=0)):
            pairs = np.roll(pairs, -shift, axis=0)
            assert np.array_equal(np.sort(ids, axis=2), np.sort(pairs, axis=2))
            left, right = pairs.transpose(1,0,2).reshape(2, -1)
            tab = np.zeros((3,3), int)
            np.add.at(tab, (y[left],y[right]), 1)
            assert np.all(tab.sum(0)==75) and np.all(tab.sum(1)==75)
            assert tab.trace()==75 and np.array_equal(tab, tab.T)
            target = np.array([25,25,25]) if arm=="uniform" else np.array([15]*3) + 30*(np.arange(3)==ARMS.index(arm)-1)
            assert np.array_equal(tab[np.triu_indices(3, 1)], target)
            counts[arm].append((ids[:,1] == pairs[:,1]).argmax(1))
            mate = {**dict(zip(left, right)), **dict(zip(right, left))}
            x = np.stack([vectors[i,mate[i]] for i in ids.ravel()])
            yield shift, arm, x
    for arm in ARMS[1:]:
        assert all(sorted(np.bincount(col)) == [1,1,3] for col in np.array(counts[arm]).T)


def evaluate():
    texts, y, groups, src, *_ = input_data(0)
    one, p, _ = group_data(texts, y, groups, src)
    original, ner = original_vectors(texts, src)
    p = np.take_along_axis(p, y[p].argsort(1), axis=1)
    l,r = p.T
    masks = [(y[l]==i)&(y[r]==j) for i,j in [(0,1),(0,2),(1,2)]]
    same = y[l]==y[r]
    assert [m.sum() for m in masks+[same]] == [98,68,11,267]
    features = {}
    for rep,tr,val in bases(one,y,src,groups):
        for v in range(2):
            c = original[tr,v].mean(0)
            features[rep,v] = tr,val,c,normalize(original[:len(ner),v]-c)
    rows, records, seen = [], defaultdict(list), set()
    for series in (0,1):
        ids, vectors = lookup(series, original)
        assert not seen.intersection(groups[ids.ravel()])
        seen.update(groups[ids.ravel()])
        for shift, arm, extra in variants(ids,vectors,y):
            for (rep,v),(tr,val,c,x) in features.items():
                xt = np.r_[x[tr],normalize(extra[:,v]-c)]
                yt = np.r_[y[tr],y[ids.ravel()]]
                assert np.array_equal(np.bincount(yt),[200]*3)
                clf = LinearSVC(C=1, dual=True, random_state=42, max_iter=3000).fit(xt,yt)
                assert clf.n_iter_ < 3000
                scores = clf.decision_function(x)
                pred = scores.argmax(1)
                exact = (pred[p]==y[p]).all(1)
                # Post hoc check for merely producing the right two classes in reverse.
                swapped = (pred[p]==y[p[:,::-1]]).all(1)
                assert not (exact & swapped & ~same).any()
                changed = pred[l]!=pred[r]
                w = clf.coef_
                normal = w[y[r]] - w[y[l]]
                dist = ((x[r].astype(float)-x[l])*normalize(normal)).sum(1)
                d = scores[r]-scores[l]
                check = d[np.arange(len(r)),y[r]] - d[np.arange(len(l)),y[l]]
                assert np.allclose(check,dist*np.linalg.norm(normal,axis=1))
                row = dict(series=series,shift=shift,rep=rep,view=VIEWS[v],arm=arm,
                           macro=100*f1_score(y[val],pred[val],average="macro"),
                           both=100*exact.mean(),same=100*exact[same].mean(),
                           different=100*exact[~same].mean(),false_diff=100*changed[same].mean())
                for m,code in zip(masks,["pos","neg","opp"]):
                    row["exact_"+code] = 100*exact[m].mean()
                    row["swapped_"+code] = 100*swapped[m].mean()
                    row["proj_"+code] = dist[m].mean()
                    for key,vals in [("exact",100.*exact[m]),("proj",dist[m]),
                                     ("swapped",100.*swapped[m]),
                                     ("net",100.*exact[m]-100.*swapped[m])]:
                        records[VIEWS[v],arm,key,code].append(vals)
                rows.append(row)
            print("Fitted",series,shift,arm,len(rows),flush=True)
    df = pd.DataFrame(rows)
    assert len(df)==640 and not df.isna().any().any()
    df.to_csv(HERE/"mix_scores.csv",index=False)
    print(df.groupby(["view","arm"],sort=False).mean(numeric_only=True).round(5).to_string())
    contrasts = []
    rng = np.random.default_rng(413793)
    ix = {code:rng.integers(n,size=(5000,n)) for code,n in [("pos",98),("neg",68)]}
    for view in VIEWS:
        for metric in ("exact","proj","swapped","net"):
            effects,boots = {},{}
            for code,a,b in [("pos","0+","0-"),("neg","0-","0+")]:
                delta = np.subtract(records[view,a,metric,code],records[view,b,metric,code])
                assert delta.shape==(80,ix[code].shape[1])
                effects[code] = delta.mean(1)
                boots[code] = delta.mean(0)[ix[code]].mean(1)
            effects["avg"]=(effects["pos"]+effects["neg"])/2
            boots["avg"]=(boots["pos"]+boots["neg"])/2
            for code,eff in effects.items():
                lo,hi=np.quantile(boots[code],[.025,.975])
                contrasts.append(dict(view=view,metric=metric,group=code,delta=eff.mean(),
                                      low=lo,high=hi,series0=eff[:40].mean(),series1=eff[40:].mean()))
    out=pd.DataFrame(contrasts)
    out.to_csv(HERE/"mix_contrasts.csv",index=False)
    print(out.round(6).to_string(index=False))


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        evaluate()
