"""Use repeated DeepSeek seeds to distinguish the anchor from the surrounding prompt."""
from hashlib import sha256
from itertools import combinations
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))
from Оценка_гипотез.anchors import load_outputs, vectors, CACHE, setup
from threadpoolctl import threadpool_limits
from sklearn.preprocessing import normalize
import numpy as np
import pandas as pd


def compute():
    df = load_outputs()
    path = CACHE / "dec14_anchors_720.npz"
    sig = sha256(df.to_csv(index=False).encode()).hexdigest()
    if not path.exists():
        np.savez(path, values=vectors(df), signature=sig)
    cache = np.load(path)
    assert str(cache["signature"]) == sig
    vec = cache["values"]
    raw = np.load(CACHE / "emb.npy", mmap_mode="r")
    keys = ["model", "fold", "arm", "batch"]
    df["pos"] = df.groupby(keys).cumcount()
    rows = []
    for f, ids, _, y, _, x in setup():
        if f == 3:
            break
        part = df[df.fold == f]
        assert set(part.anchor) <= set(ids)
        z = normalize(vec - raw[ids].mean(0))
        own = x[df.anchor]
        prompts = {}
        for _, b in part.groupby(keys):
            assert len(b) == 5 and b.label.nunique() == 1
            for i in b.index:
                prompts[i] = b.index[b.index != i].to_numpy()
        for (model, anchor), b in part.groupby(["model", "anchor"]):
            if len(b) < 2:
                continue
            values = []
            for i, j in combinations(b.index, 2):
                aa, bb = prompts[i], prompts[j]
                # Average own vs swapped cosine contrast across the two contexts.
                def effect(v):
                    return .5 * (z[i] - z[j]) @ (v[aa].mean(0) - v[bb].mean(0))
                values.append([effect(own), effect(z), df.pos[i] == df.pos[j]])
            incoming, outgoing, fixed = np.mean(values, axis=0)
            rows.append(dict(model=model, fold=f, anchor=anchor, contexts=len(b),
                             neighbor_input=incoming, neighbor_output=outgoing, same_slot=fixed))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    if "--summary" in sys.argv:
        table = pd.read_csv(OUT / "archive.csv")
    else:
        with threadpool_limits(limits=1):
            table = compute()
        table.to_csv(OUT / "archive.csv", index=False)
    for model, t in table.groupby("model"):
        print(model, len(t), "anchors")
        for col in ["neighbor_input", "neighbor_output"]:
            print(col, "mean", round(t[col].mean(), 5), "positive", int((t[col] > 0).sum()),
                  "by fold", t.groupby("fold")[col].mean().round(5).tolist())
