"""Cross-check on matched pairs with masked targets and no punctuation."""
from run import (DATA, HERE, SOURCES, Y, SEED, rows, partition, np, paired, fit,
                 texts, save, roc_auc_score, balanced_accuracy_score)
from collections import Counter
import csv
import hashlib

def main():
    hashes = list(csv.DictReader((HERE / "inputs.csv").open()))
    assert len(hashes)==len(SOURCES)
    for row in hashes:
        assert hashlib.sha256((DATA / row["file"]).read_bytes()).hexdigest()==row["sha256"]
    scores=list(csv.DictReader((HERE / "folds.csv").open()))
    out=[]
    features=[]
    corpus = {p:rows(p) for p in SOURCES}
    tests = [("all","all")]+[("label",k) for k in Y]+[("source",s) for s in ("twitter","lj","lenta")]
    for fold,(t,e) in enumerate(partition(corpus)):
        rng=np.random.default_rng(SEED+100*fold+1)
        tr=paired(t,"matched",("real","v3"),rng)
        te=paired(e,"matched",("real","v3"),rng)
        for block,k in tests:
            train={o:[x for x in v if block=="all" or getattr(x,block)!=k] for o,v in tr.items()}
            test={o:[x for x in v if block=="all" or getattr(x,block)==k] for o,v in te.items()}
            # Exact matching under the model's actual tokenizer, independently of pairing code.
            for part in (train,test):
                counts=[Counter((x.label,x.ner,x.source,len(x.masked.split())) for x in items)
                        for items in part.values()]
                assert counts[0]==counts[1]
                for items in part.values():
                    assert all(x.masked.split().count("цельтекста")==1 for x in items)
            mx=fit(train,"masked")
            held=test["real"]+test["v3"]
            y=np.array([x.pool=="v3" for x in held])
            z=mx.decision_function(texts(held,"masked"))
            ba=balanced_accuracy_score(y,z>0)
            auc=roc_auc_score(y,z)
            if block=="all":
                ref=next(r for r in scores if int(r["fold"])==fold and r["mode"]=="matched" and
                         r["view"]=="masked" and r["group"]=="all" and r["pool"]=="v3")
                assert np.isclose(float(ref["balanced_accuracy"]),ba)
                assert np.isclose(float(ref["auc"]),auc)
                # Compare token document frequencies in the actual training subsets.
                vectorizer=mx[0].transformer_list[0][1]
                names=vectorizer.get_feature_names_out()
                w=mx[1].coef_[0,:len(names)]
                docs=[(vectorizer.transform(texts(v,"masked"))>0).mean(axis=0).A1 for v in train.values()]
                for origin,sign in [("real",-1),("v3",1)]:
                    for idx in np.argsort(-sign*w)[:15]:
                        features.append(dict(fold=fold,origin=origin,word=names[idx],weight=round(w[idx],4),
                            train_real_share=round(docs[0][idx],5),train_v3_share=round(docs[1][idx],5)))
            out.append(dict(fold=fold,holdout_type=block,holdout=k,train=2*len(train["real"]),test=len(y),
                            balanced_accuracy=round(ba,6),auc=round(auc,6)))
    save("checks.csv",out)
    save("words.csv",features)
    for block,k in tests:
        sub=[r for r in out if r["holdout"]==k]
        print(k,sum(r["test"] for r in sub),np.mean([r["balanced_accuracy"] for r in sub]),np.mean([r["auc"] for r in sub]))
    print(Counter(r["word"] for r in features).most_common(20))
if __name__=="__main__":
    main()
