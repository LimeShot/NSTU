"""Produce a ranked, unlabeled audit list for an arbitrary pool of text–target pairs."""
from design_news import key, normalize
from diagnose import fit_score, ranking, TfidfVectorizer
from sklearn.preprocessing import normalize as unit
from pathlib import Path
import argparse
import csv
import numpy as np


def read_pairs(path,seen):
    pairs = []
    with path.open(encoding="utf-8-sig",newline="") as fd:
        for i,row in enumerate(csv.DictReader(fd,delimiter="\t"),1):
            text, target = normalize(row["text"]),normalize(row["target"])
            k = key(text)
            if not k or not target or k in seen:
                raise ValueError(f"{path}, row {i}: duplicate sentence, blank text or blank target")
            seen.add(k)
            pairs.append((text,target))
    if not pairs:
        raise ValueError(f"{path}: no examples")
    return pairs


def rank(human,synthetic,pool,mode):
    pairs = human+synthetic+pool
    n = len(human)+len(synthetic)
    if mode=="char":
        cv = TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5),sublinear_tf=True,min_df=3,max_features=50000)
        a = cv.fit_transform([s for s,_ in pairs[:n]])
        b = cv.transform([s for s,_ in pairs[n:]])
    else:
        import retrain
        engine = retrain.engine
        rows = [dict(text=t,target=z,origin=0,y=-100) for t,z in pairs]
        net = engine.network(3)
        x = engine.forward(net,engine.Inputs(rows),"aspect",np.arange(len(rows)),embedding=True)
        x = x.astype("float16").astype(float)
        center = x[:n].mean(axis=0)
        a,b = unit(x[:n]-center),unit(x[n:]-center)
    return fit_score(a,b,len(human))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("real","synthetic","pool","output"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--mode",choices=("vector","char"),default="vector")
    opt = parser.parse_args()
    if opt.output.exists():
        raise FileExistsError(opt.output)
    seen = set()
    h,s,t = (read_pairs(p,seen) for p in (opt.real,opt.synthetic,opt.pool))
    if len(t)<4:
        parser.error("Use a pool of at least four unique texts")
    score = rank(h,s,t,opt.mode)
    with opt.output.open("x",encoding="utf-8",newline="") as fd:
        writer = csv.writer(fd,delimiter="\t")
        writer.writerow(["row","rank","selected","score"])
        for i,j in enumerate(np.argsort(ranking(score)),1):
            writer.writerow([j+1,i,int(i<=len(t)//4),f"{score[j]:.9f}"])


if __name__=="__main__":
    main()
