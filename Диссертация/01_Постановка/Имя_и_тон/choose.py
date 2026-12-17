"""Subset selection on existing synthetic data. No model, real labels or network required."""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
import csv
import json
from pathlib import Path

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import lil_matrix

HERE = Path(__file__).resolve().parent
POOL = HERE.parents[2]/"Paper/data/synthetic_aspect_attr_v3_batch_5.json"
LABELS = ("neutral", "positive", "negative")
PAIR_KEYS = list(combinations(range(3), 2))


def norm(s):
    return " ".join(s.casefold().split())


def load(path):
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    keys, seen = {}, set()
    for i, row in enumerate(rows):
        name = norm(row["aspect"]["text"])
        text = norm(row["text"])
        y, tone = row["label"], row["overall_sentiment"]
        if not name or text.count(name)!=1 or text in seen or y not in LABELS or tone not in LABELS:
            continue
        if row.get("aspect_sentiment",y)!=y:
            continue
        seen.add(text)
        keys[i] = ((name, row["aspect"]["ner"]), tone, y, row["subtopic"], row["platform"])
    return rows, keys


def solve(cost, upper, requirements):
    mat = lil_matrix((len(requirements), len(cost)),dtype=float)
    lo, hi = [], []
    for r, (terms, low, high) in enumerate(requirements):
        for j,c in terms.items():
            mat[r,j] = c
        lo.append(low)
        hi.append(high)
    res = milp(cost, integrality=1, bounds=Bounds(0,upper),
               constraints=LinearConstraint(mat.tocsc(),lo,hi), options={"mip_rel_gap":0.0})
    if not res.success:
        raise ValueError(res.message)
    x = np.rint(res.x).astype(int)
    assert np.allclose(x,res.x) and (x>=0).all() and (x<=upper).all()
    counts = mat.tocsr() @ x
    assert (counts>=lo).all() and (counts<=hi).all()
    return x


def capacity(keys):
    group = defaultdict(Counter)
    for name,b,y,*_ in keys.values():
        group[name,b][y] += 1
    return {k:min(c[y] for y in LABELS) for k,c in group.items() if len(c)==3}


def allocate(cap, size, rng):
    """A slot holds a neutral, a positive and a negative example of one name and tone."""
    if size<=0 or size%9:
        raise ValueError("Equal quotas require a positive multiple of 9")
    slots = [(g,t) for g,limit in sorted(cap.items()) for t in range(limit)]
    by_name, by_tone = defaultdict(list), defaultdict(list)
    for j,((name,b),_) in enumerate(slots):
        by_name[name].append(j)
        by_tone[b].append(j)
    maximum = 9*min(len(by_tone[b]) for b in LABELS)
    if size>maximum:
        raise ValueError(f"Only {maximum} rows possible under all nine equal quotas")
    k = size//3
    # Lexicographic objectives: first retain names, then limit the worst repetition
    # count, then retain name-tone cells. Randomness only breaks remaining ties.
    last = len(slots)+len(by_name)
    costs = np.zeros(last+1)
    costs[:len(slots)] = [-int(t==0) for g,t in slots]
    costs[:len(slots)] -= rng.random(len(slots))/(2*k)
    costs[len(slots):last] = -(k+1)**2
    costs[last] = k+1
    constraints = [({j:1 for j in js},size//9,size//9) for js in by_tone.values()]
    for z,js in enumerate(by_name.values(),start=len(slots)):
        terms = {j:1 for j in js}
        constraints.extend([(terms | {z:-1},0,np.inf),(terms | {last:-1},-np.inf,0)])
    x = solve(costs, np.r_[np.ones(last),k], constraints)
    quota = Counter(g for (g,t),v in zip(slots,x) if v)
    assert sum(quota.values()) == k
    return quota


def margin(keys, ids, axes):
    return Counter(tuple(keys[i][j] for j in axes) for i in ids)


def top(keys, ids, score, axes, target):
    groups = defaultdict(list)
    for i in ids:
        groups[tuple(keys[i][j] for j in axes)].append(i)
    result = []
    for k,n in target.items():
        result.extend(sorted(groups[k],key=lambda i:-score[i])[:n])
    assert margin(keys,result,axes)==target
    return sorted(result)


def matched_control(keys, selected, score):
    # Same 2-way margins of (name, overall, target), also the same topic and platform totals.
    cells = margin(keys,selected,(0,1))
    candidates = [i for i,v in keys.items() if v[:2] in cells]
    req = []
    for axes in PAIR_KEYS + [(3,),(4,)]:
        target = margin(keys,selected,axes)
        groups = defaultdict(dict)
        for t,i in enumerate(candidates):
            groups[tuple(keys[i][a] for a in axes)][t] = 1
        req += [(terms,target[g],target[g]) for g,terms in groups.items()]
    x = solve(-score[candidates],np.ones(len(candidates)),req)
    return [i for i,keep in zip(candidates,x) if keep]


def subsets(keys, cap, size, seed):
    rng = np.random.default_rng(seed)
    quota = allocate(cap,size,rng)
    rank = rng.random(max(keys)+1)
    target = {(name,b,y):n for (name,b),n in quota.items() for y in LABELS}
    joint = top(keys,keys,rank,(0,1,2),target)
    paired = matched_control(keys,joint,rank)
    for axes in PAIR_KEYS + [(3,),(4,)]:
        assert margin(keys,joint,axes)==margin(keys,paired,axes)
    global_only = top(keys,keys,rank,(1,2),margin(keys,joint,(1,2)))
    return {"joint":joint, "pairwise":paired, "global":global_only}


def diagnostic(keys, ids, axes):
    # In-sample upper bound for a deterministic lookup, NOT a validation accuracy.
    counts = defaultdict(Counter)
    for i in ids:
        counts[tuple(keys[i][a] for a in axes)][keys[i][2]]+=1
    return sum(max(c.values()) for c in counts.values()) / len(ids)


def run(path, dest, size, n_seeds, export):
    rows,keys = load(path)
    cap = capacity(keys)
    print("raw/eligible",len(rows),len(keys),"complete cells",len(cap),"triplets",sum(cap.values()))
    print("capacity by overall tone",{b:sum(k for (_,tone),k in cap.items() if tone==b) for b in LABELS})
    dest.mkdir(parents=True,exist_ok=True)
    records, memberships = [], []
    for seed in range(n_seeds):
        sets = subsets(keys,cap,size,seed)
        for method,ids in sets.items():
            assert len(ids)==len(set(ids))==size
            assert margin(keys,ids,(1,2))=={(b,y):size//9 for b in LABELS for y in LABELS}
            names = margin(keys,ids,(0,))
            records.append(dict(seed=seed,method=method,rows=size,names=len(names),
                                max_name_count=max(names.values()),cells=len(margin(keys,ids,(0,1))),
                                topics=len(margin(keys,ids,(3,))),shared_joint=len(set(ids)&set(sets["joint"])),
                                lookup_name=diagnostic(keys,ids,(0,)),lookup_tone=diagnostic(keys,ids,(1,)),
                                lookup_both=diagnostic(keys,ids,(0,1))))
            memberships.extend(dict(seed=seed,method=method,row_id=i) for i in ids)
            if export and seed==0:
                out = dest/(method+".jsonl")
                if path.resolve()==out.resolve():
                    raise ValueError("Output would overwrite input")
                out.write_text("".join(json.dumps(rows[i],ensure_ascii=False)+"\n" for i in ids))
    for name, entries in [("audit.csv",records),("indices.csv",memberships)]:
        with (dest/name).open("w",newline="") as stream:
            w = csv.DictWriter(stream,fieldnames=entries[0].keys())
            w.writeheader()
            w.writerows(entries)
    for method in sets:
        group = [r for r in records if r["method"]==method]
        print(method,{k:round(float(np.mean([r[k] for r in group])),4) for k in group[0]
                      if k not in ("seed","method")})


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pool",type=Path,default=POOL)
    parser.add_argument("--dest",type=Path,default=HERE)
    parser.add_argument("--size",type=int,default=450)
    parser.add_argument("--seeds",type=int,default=10)
    parser.add_argument("--export",action="store_true",help="Also export the first three subsets as JSONL")
    args = parser.parse_args()
    if args.seeds<1:
        parser.error("--seeds must be positive")
    run(args.pool,args.dest,args.size,args.seeds,args.export)
