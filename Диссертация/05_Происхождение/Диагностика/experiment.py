"""Prepare immutable predictions, then run paired offline full fine-tunes."""
from design_news import (HERE, OLD, OUT, DRAWS, FILES, SEED, digest_data, digest,
                         rows_and_split, conditions)
from diagnose import predict
import json
import numpy as np
import retrain
from retrain import engine, torch


def lock(path,body):
    if path.exists():
        assert path.read_text()==body, "Frozen experiment changed: "+str(path)
    else:
        with path.open("x") as f:
            f.write(body)


def main():
    assert engine.DEVICE=="cuda"
    data = rows_and_split()
    rows,test,h,s,_ = data
    inputs = engine.Inputs(rows)
    OUT.mkdir(exist_ok=True)
    retrain.OUT = OUT
    code = [HERE/name for name in ("experiment.py","План.md","design_news.py","diagnose.py")]
    code += [OLD/name for name in ("retrain.py","cohort.py","fresh.py")]
    code += [OLD.parent/"Модель"/name for name in ("train.py","design.py")]
    meta = dict(data=digest_data(rows), files=FILES, torch=str(torch.__version__), model=engine.MODEL,
                revision=engine.REV, gpu=torch.cuda.get_device_name(0), numpy=np.__version__,
                transformers=engine.transformers.__version__, code={p.name:digest(p) for p in code})
    lock(OUT/"before.json",json.dumps(meta,indent=2,ensure_ascii=False)+"\n")
    cache = HERE/"vectors.npy"
    if not cache.exists():
        assert not list(OUT.glob("*.npz"))
        net = engine.network(3)
        vec = engine.forward(net,inputs,"aspect",np.arange(len(rows)),embedding=True)
        del net
        assert np.isfinite(vec).all()
        with cache.with_suffix(".tmp").open("wb") as fd:
            np.save(fd,vec.astype("float16"))
        cache.with_suffix(".tmp").replace(cache)
    pre = predict(data,np.load(cache))
    lock(HERE/"before.csv",pre.to_csv(index=False,float_format="%.10f"))
    meta.update(vectors=digest(cache),ranking=digest(HERE/"before.csv"))
    exp = digest_data(meta)
    lock(OUT/"frozen.json",json.dumps(meta,indent=2,ensure_ascii=False)+"\n")
    print(meta["gpu"],len(test),"pre-scored. Experiment:",exp,flush=True)
    for d in DRAWS:
        arms = conditions(data,d)
        rng = np.random.default_rng(SEED+71*d+12)
        schedule = np.stack([rng.permutation(900) for _ in range(3)]).reshape(-1,30)
        sizes = np.stack([inputs.inputs["aspect"][2][a[schedule]] for a in arms.values()])
        widths = (sizes.max(axis=(0,2))+7)//8*8
        for arm in arms:
            retrain.fit(inputs,arms,test,d,arm,exp,schedule,widths)
    print("Complete.",flush=True)


if __name__=="__main__":
    main()
