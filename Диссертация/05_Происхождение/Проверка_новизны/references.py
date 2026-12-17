"""Read the earlier frozen comparison and prepare extra, label-blind detector inputs."""
import os
for k in ["OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"]:
    os.environ[k] = "1"
from pathlib import Path
import sys
import hashlib
import numpy as np

HERE = Path(__file__).resolve().parent
DIAG = HERE.parent/"Диагностика"
sys.path.insert(0,str(DIAG))
from design_news import rows_and_split, conditions, DRAWS, digest, digest_data, OLD
from outcomes import verify
import measure


def news():
    verify()
    data = rows_and_split()
    return data, np.load(DIAG/"vectors.npy").astype(float)


def social(data_news,vec_news):
    rows = measure.complete_rows()
    x,exp = measure.features(rows,True)
    # The same 862 synthetic pairs were included in the news experiment.
    lookup = {(r["text"],r["target"]):i for i,r in enumerate(data_news[0]) if r["origin"]==1}
    ids = np.array([i for i,r in enumerate(rows) if r["origin"]==4])
    src = [lookup[(rows[i]["text"],rows[i]["target"])] for i in ids]
    assert len(set(src))==len(ids)==len(lookup)
    missing = ids[~np.isfinite(x[ids,0])]
    for i in missing:
        x[i] = vec_news[lookup[(rows[i]["text"],rows[i]["target"])]]
    q = np.flatnonzero(~np.isfinite(x[:,0]))
    assert len(q)==572 and all(rows[i]["origin"]==3 and rows[i]["y"] for i in q)
    file = HERE/"qwen_extra.npz"
    key = digest_data([(rows[i]["text"],rows[i]["target"]) for i in q])
    if not file.exists():
        from retrain import engine
        masked = [dict(text=rows[i]["text"],target=rows[i]["target"],origin=3,y=-100) for i in q]
        print("Additional frozen vectors",len(q),engine.DEVICE,flush=True)
        v = engine.forward(engine.network(3),engine.Inputs(masked),"aspect",np.arange(len(q)),embedding=True)
        assert np.isfinite(v).all()
        with file.with_suffix(".tmp").open("wb") as fd:
            np.savez_compressed(fd,ids=q,x=v.astype("float16"),key=key)
        file.with_suffix(".tmp").replace(file)
    with np.load(file) as a:
        assert key==a["key"] and np.array_equal(a["ids"],q)
        x[q] = a["x"]
    assert np.isfinite(x).all()
    return rows,x,exp


if __name__=="__main__":
    r,x,e = social(*news())
    print(x.shape,digest(HERE/"qwen_extra.npz"))
