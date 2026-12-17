"""An extra comparison without in-context examples, using the existing real split."""
from cohort import HERE, SEED, BS, EPOCHS, QFILES, digest, key, samples, split
from collections import Counter
import unicodedata
import json
import hashlib
import numpy as np
import fresh

OUT = HERE / "extra"


def complete_rows():
    rows = samples()
    used = {key(r["text"]) for r in rows}
    duplicates, bad = 0, 0
    for t in fresh.prompts():
        doc = fresh.load(t)
        for obj in fresh.parse(doc):
            text, target = [" ".join(unicodedata.normalize("NFKC",obj[k]).split()) for k in ("text","aspect")]
            tok = key(text)
            if tok in used:
                duplicates += 1
            elif not tok or not target or target not in text:
                bad += 1
            else:
                used.add(tok)
                rows.append(dict(text=text,target=target,origin=4,y=t["y"],fold=-1,
                                 ix=len(rows),match=None,ok=True))
    counts = Counter(r["y"] for r in rows if r["origin"]==4)
    assert min(counts[c] for c in range(3)) >= 225
    print("New texts by class", dict(counts), "duplicates",duplicates,"unmatched",bad,flush=True)
    return rows


def extra_split(rows,f):
    arms,test,ref = split(rows,f)
    def ix(y):
        return np.array([i for i,r in enumerate(rows) if r["origin"]==4 and r["y"]==y])
    ref[4] = ix(0)
    rng = np.random.default_rng(SEED+5113+f)
    for name,y,pos in (("fresh_N",2,675),("fresh_P",1,450)):
        arms[name] = arms["repeat"].copy()
        arms[name][pos:pos+225] = rng.permutation(ix(y))[:225]
        assert not np.intersect1d(arms[name],np.r_[test,ref[4]]).size
    return arms,test,ref


def extra_meta():
    return dict(base_info=digest(HERE/"runs/info.json"),code={p.name:digest(p) for p in (HERE/"addition.py",HERE/"fresh.py")},
                replies={fresh.path(t).name:digest(fresh.path(t)) for t in fresh.prompts()})


def run():
    import retrain
    engine = retrain.engine
    assert engine.DEVICE == "cuda"
    rows = complete_rows()
    meta = extra_meta()
    exp = hashlib.sha256(json.dumps(meta,sort_keys=True).encode()).hexdigest()
    OUT.mkdir(exist_ok=True)
    info = OUT / "info.json"
    if info.exists():
        assert json.loads(info.read_text()) == meta
    else:
        info.write_text(json.dumps(meta,indent=2)+"\n")
    retrain.OUT = OUT
    inp = engine.Inputs(rows)
    idx = np.flatnonzero((inp.origin==4)&(inp.y==0))
    path = OUT / "fresh_neutral.npz"
    if not path.exists():
        net = engine.network(3)
        vec = engine.forward(net,inp,"aspect",idx,embedding=True)
        del net
        assert np.isfinite(vec).all()
        np.savez_compressed(path,ids=idx,x=vec.astype("float16"),exp=exp)
    for f in range(4):
        arms, test, _ = extra_split(rows,f)
        rng = np.random.default_rng(SEED+71*f+12)
        schedule = np.stack([rng.permutation(900) for _ in range(EPOCHS)]).reshape(-1, BS)
        length = inp.inputs["aspect"][2]
        maxlen = np.max(np.stack([length[arms[a][schedule]] for a in ("fresh_N","fresh_P")]),axis=(0,2))
        with np.load(HERE/"runs"/f"{f}_repeat.npz") as prev:
            widths = np.maximum(prev["widths"],(maxlen+7)//8*8)
            print("Batches requiring more padding",int((widths!=prev["widths"]).sum()),flush=True)
        for arm in ("fresh_N","fresh_P"):
            retrain.fit(inp,arms,test,f,arm,exp,schedule,widths)


if __name__ == "__main__":
    run()
