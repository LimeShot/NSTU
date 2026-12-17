"""Audit stored indices using original rows; never use real sentiment in the selector."""
from collections import Counter, defaultdict
from itertools import combinations
import csv
import json
from statistics import mean
from choose import HERE, LABELS, POOL, norm, capacity, load, allocate
import numpy as np


def main():
    raw = [json.loads(s) for s in POOL.read_text().splitlines()]
    real = [json.loads(s) for s in (POOL.parent/"train_no_test_overlap.jsonl").read_text().splitlines()]
    real_names = Counter((norm(x["aspect"]["text"]),x["aspect"]["ner"]) for x in real)
    real_texts = {norm(x["context"]["text"]) for x in real}
    index = defaultdict(list)
    with (HERE/"indices.csv").open() as f:
        for item in csv.DictReader(f):
            index[int(item["seed"]),item["method"]].append(int(item["row_id"]))
    with (HERE/"audit.csv").open() as f:
        audit = {(int(x["seed"]),x["method"]):x for x in csv.DictReader(f)}
    assert set(index)==set(audit)
    overlaps = []
    for seed, method in sorted(index):
        ids = index[seed,method]
        lines = [raw[i] for i in ids]
        names = [(norm(x["aspect"]["text"]),x["aspect"]["ner"]) for x in lines]
        texts = {norm(x["text"]) for x in lines}
        assert len(texts)==len(ids)==450 and not (texts & real_texts)
        assert all(norm(x["text"]).count(n[0])==1 for n,x in zip(names,lines))
        assert all(x["label"]==x["aspect_sentiment"] for x in lines)
        table = Counter((n,x["overall_sentiment"],x["label"]) for n,x in zip(names,lines))
        assert Counter((x["overall_sentiment"],x["label"]) for x in lines)=={
            (b,y):50 for b in LABELS for y in LABELS}
        groups = set((n,b) for n,b,y in table)
        hits = sum(max(table[n,b,y] for y in LABELS) for n,b in groups)
        assert abs(hits/450-float(audit[seed,method]["lookup_both"]))<1e-10
        if method=="joint":
            assert hits==150 and all(len({table[n,b,y] for y in LABELS})==1 for n,b in groups)
            assert len(set(names))==78 and max(Counter(names).values())==12
            def values(which):
                for i in index[seed,which]:
                    x=raw[i]
                    yield ((norm(x["aspect"]["text"]),x["aspect"]["ner"]),x["overall_sentiment"],
                           x["label"],x["platform"],x["subtopic"])
            for fields in [*combinations(range(3),2),(3,),(4,)]:
                def profile(which):
                    return Counter(tuple(row[j] for j in fields) for row in values(which))
                assert profile("joint")==profile("pairwise")
        overlaps.append(dict(seed=seed,method=method,matching_distinct_names=len(set(names)&set(real_names)),
                             real_rows_with_name=sum(real_names[n] for n in set(names)),real_size=len(real)))
    with (HERE/"overlap.csv").open("w",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=overlaps[0].keys())
        writer.writeheader()
        writer.writerows(overlaps)
    cap=capacity(load(POOL)[1])
    rng=np.random.default_rng(42)
    for n in (9,90,450,621):
        assert 3*sum(allocate(cap,n,rng).values())==n
    for n in (0,451,630):
        try:
            allocate(cap,n,rng)
        except ValueError:
            continue
        raise AssertionError(n)
    print("Verified",len(index),"subsets and quota limits.")
    for method in ("joint","pairwise","global"):
        print(method,mean(a["real_rows_with_name"] for a in overlaps if a["method"]==method),
              "of",len(real),"real rows with a matching name and type (training split only)")


if __name__=="__main__":
    main()
