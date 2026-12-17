"""Reconstruct the dataset, recheck public tables and test isolation from control labels."""
import argparse
from collections import defaultdict
from hashlib import sha256
import re
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score
from analysis import HERE, ARMS, MIX, N, RUNS, dataset, load_runs, metrics, select
from design import prepare
from budget import alternatives


def check_design(m):
    texts, labels, variants, meta = prepare()
    for k,v in meta.items():
        assert np.array_equal(v,m[k]), k
    sig = sha256((HERE/"train.py").read_bytes()+meta["signature"].encode()).hexdigest()
    assert sig == m["experiment"]
    def body(i):
        return texts[i].rsplit("\nАспект: ",1)[0].removeprefix("Текст: ")
    def compact(i):
        return re.sub(r"[\W_]+", "", body(i).lower().replace("ё","е"))
    sets = [{compact(i) for i in v} for v in (m["ids"][m["split"]==0], m["ids"][m["split"]==1],
                                                m["bases"].ravel(), range(4847,len(texts)))]
    for i, sub in enumerate(sets):
        assert all(not sub & prev for prev in sets[:i]), i
    print("No overlaps between validation, control, real bases, synthetic data after compacting")
    for rep, block in enumerate(variants):
        solo = block[ARMS.index("single"),150:]
        for j, train in enumerate(block):
            assert (train[:150] == m["bases"][rep]).all()
            assert np.array_equal(np.bincount(labels[train]),[200]*3)
            if j>=6:
                continue
            by_text = defaultdict(list)
            for position,(idx,item) in enumerate(zip(train[150:],solo,strict=True)):
                target = texts[idx].rsplit("\nАспект: ",1)[1]
                assert texts[item].endswith("\nАспект: "+target)
                assert body(idx).lower().count(target.lower())==1
                assert labels[idx] == labels[item]
                if position % 6 < 3:
                    assert body(idx).startswith(body(item)+" ")
                else:
                    assert body(idx).endswith(" "+body(item))
                by_text[body(idx)].append(labels[idx])
            assert len(by_text) == 225
            counts = np.zeros((3,3), int)
            for a,b in by_text.values():
                counts[a,b]+=1
            assert np.array_equal(counts, m["tables"][rep,j])
    print("All 36 paired training sets match their scheduled tables, labels and positions")
    # Independently enumerate texts with exactly two distinct labelled names.
    pairs = []
    for split in range(2):
        groups = defaultdict(list)
        for i in np.flatnonzero(m["split"]==split):
            groups[body(m["ids"][i]).lower()].append(i)
        ix = []
        for items in groups.values():
            names = {" ".join(texts[m["ids"][i]].rsplit("\nАспект: ",1)[1].lower().split()) for i in items}
            if len(items)==len(names)==2:
                ix.append(items)
        pairs.append(np.array(ix))
    assert {tuple(p) for p in np.vstack(pairs)}=={tuple(p) for p in m["pairs"]}
    return pairs


def check_scores(m,pairs,r):
    saved = pd.read_csv(HERE/"scores.csv").set_index(["split","rep","method"])
    chosen = pd.read_csv(HERE/"selection.csv")
    assert len(saved)==132 and len(chosen)==24
    pred = r["logits"].argmax(-1)
    y = m["y"]
    for k,split in enumerate(("val","control")):
        ix = m["split"]==k
        p = pairs[k]
        true = y[p]
        diff = true[:,0] != true[:,1]
        for rep in range(N):
            for name in (*ARMS,"chosen","weak","transfer"):
                row = saved.loc[(split,rep,name)]
                i = ARMS.index(row.arm)
                if name in ARMS:
                    assert row.arm==name
                else:
                    assert list(chosen[(chosen.rep==rep) & (chosen[name]==1)].arm)==[row.arm]
                model = pred[rep,i]
                correct = (model[p]==true).all(1)
                vals = dict(macro=f1_score(y[ix],model[ix],average="macro"),
                            both=correct.mean(),diff=correct[diff].mean(),same=correct[~diff].mean(),
                            false_diff=(np.ptp(model[p[~diff]],axis=1)!=0).mean(),
                            swap=(model[p[diff]]==true[diff,::-1]).all(1).mean())
                for key, value in vals.items():
                    assert abs(row[key]-100*value)<1e-10, (rep,name,key)
    for rep in range(N):
        arm = saved.loc["val"].loc[rep].loc[list(MIX)]
        ok = (arm.macro >= arm.macro.iloc[0]-.500000001) & (arm.false_diff <= arm.false_diff.iloc[0]+1.000000001)
        assert arm[ok]["diff"].idxmax()==saved.loc[("control",rep,"chosen"),"arm"]
    print("Verified 132 score rows with independent grouping and sklearn macro-F1")


def no_leak(m, r):
    # Even corrupting all control predictions and labels must leave the decisions identical.
    val = metrics(m,r,0)
    _, original = select(val)
    other = dict(m,y=m["y"].copy())
    fake = dict(r,logits=r["logits"].copy())
    other["y"][m["split"]==1] = 0
    fake["logits"][:,:,m["split"]==1] = -1.e3
    _, check = select(metrics(other,fake,0))
    assert all(np.array_equal(original[k],check[k]) for k in original)
    small = alternatives(m,r,original["chosen"])
    also = alternatives(other,fake,check["chosen"])
    assert all(np.array_equal(small[k],also[k]) for k in small)
    print("Changing control labels and predictions leaves all tuning choices unchanged")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--design", action="store_true")
    args = parser.parse_args()
    m = dataset()
    pairs = check_design(m)
    if not args.design:
        r = load_runs(m)
        check_scores(m,pairs,r)
        no_leak(m,r)
