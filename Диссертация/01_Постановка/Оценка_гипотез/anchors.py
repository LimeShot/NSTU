"""Are a prompt's five outputs in the regions of their respective examples?"""
import os
from pathlib import Path
import sys
import json

os.environ.update(HF_HUB_OFFLINE="1", DISABLE_SAFETENSORS_CONVERSION="1",
                  TOKENIZERS_PARALLELISM="false")
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import normalize
from neural_pilot import CACHE, REV, MODEL
from neural_compare import setup


def load_outputs():
    rows = []
    for model, folder in (("v4", "Проверка/deepseek"), ("v41", "Поиск/v41"),
                          ("v41_1017", "Поиск/v41_1017")):
        for path in sorted((OUT.parent / folder).glob("*.json")):
            doc = json.loads(path.read_text())
            items = json.loads(doc["answer"])["items"]
            assert len(items) == len(doc["anchors"]) == 5
            for idx, item in zip(doc["anchors"], items):
                rows.append(dict(model=model, fold=doc["fold"], arm=doc["arm"],
                                 batch=doc["j"], label=doc["label"], anchor=idx,
                                 text=item["text"].strip(), target=item["aspect"].strip()))
    assert len(rows) == 720
    return pd.DataFrame(rows)


def vectors(df):
    import torch
    from transformers import AutoTokenizer, AutoModel

    torch.set_num_threads(4)
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REV, local_files_only=True)
    model = AutoModel.from_pretrained(MODEL, revision=REV, local_files_only=True,
                                      add_pooling_layer=False).eval()
    texts = [f"Текст: {r.text}\nАспект: {r.target}" for r in df.itertuples()]
    out = []
    with torch.inference_mode():
        for i in range(0, len(texts), 16):
            batch = tokenizer(texts[i:i+16], truncation=True, max_length=128,
                              padding=True, return_tensors="pt")
            h = model(**batch).last_hidden_state
            mask = batch.attention_mask[:, :, None]
            out.append(((h * mask).sum(1) / mask.sum(1)).numpy())
    return np.concatenate(out)


def measure():
    df = load_outputs()
    v = vectors(df)
    raw = np.load(CACHE / "emb.npy", mmap_mode="r")
    for f, ids, _, y, _, x in setup():
        if f == 3:
            break
        part = df[df.fold == f]
        assert set(part.anchor) <= set(ids) and all(y[part.anchor] == part.label)
        z = normalize(v[part.index] - raw[ids].mean(0))
        similarity = z @ x[ids].T
        df.loc[part.index, "density"] = np.partition(similarity, -10, axis=1)[:, -10]
        for k in (6, 12):
            model = KMeans(n_clusters=k, n_init=5, random_state=213).fit(x[ids])
            centers = normalize(model.cluster_centers_)
            df.loc[part.index, f"a{k}"] = (x[part.anchor] @ centers.T).argmax(1)
            df.loc[part.index, f"z{k}"] = (z @ centers.T).argmax(1)
    # Sanity check against the original GPU embeddings (rounded differently).
    old = pd.read_csv(OUT.parent / "Проверка" / "deepseek_eval.csv")
    compared = df[df.model == "v4"].merge(old, on=["fold", "arm", "label", "batch", "anchor"],
                                          validate="one_to_one")
    assert len(compared) == 360
    print("density correlation FP32 vs original BF16", compared.density.corr(compared.density10))
    out = []
    for key, t in df.groupby(["model", "fold", "arm", "batch"]):
        assert len(t) == 5 and t.label.nunique() == 1
        row = dict(zip(["model", "fold", "arm", "batch"], key))
        for k in (6, 12):
            matches = t[f"a{k}"].to_numpy()[:, None] == t[f"z{k}"].to_numpy()[None, :]
            row[f"match{k}"] = np.diag(matches).mean()
            # Expected fraction under all 5! permutations, including identity.
            row[f"chance{k}"] = matches.mean()
        out.append(row)
    return pd.DataFrame(out)


if __name__ == "__main__":
    table = measure()
    table.to_csv(OUT / "anchors.csv", index=False)
    print(table.groupby("model")[["match6", "chance6", "match12", "chance12"]].mean().round(3))
    print(table.groupby(["model", "fold"])[["match6", "chance6"]].mean().round(3))
