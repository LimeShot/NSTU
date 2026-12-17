"""Один фиксированный набор образцов из первого разбиения отчёта. Только локальные файлы."""
import os
os.environ.update(HF_HUB_OFFLINE="1", TOKENIZERS_PARALLELISM="false",
                  DISABLE_SAFETENSORS_CONVERSION="1", OPENBLAS_NUM_THREADS="2")
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import tempfile

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import normalize

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[3] / "Paper" / "data"
REV = "5192d064ca6ac67c14c40e017ce41612e010f05f"
MODEL = "ai-forever/ruRoberta-large"


def original():
    with (DATA / "train_no_test_overlap.jsonl").open(encoding="utf-8") as f:
        rows = [json.loads(s) for s in f if s.strip()]
    texts = [" ".join(r["context"]["text"].split()) for r in rows]
    labels = np.array([int(r["label"]) for r in rows])
    groups = np.array([s.lower() for s in texts])
    splitter = StratifiedGroupKFold(5, shuffle=True, random_state=123)
    tr, va = next(splitter.split(groups, labels, groups))
    rng = np.random.default_rng(42)
    ids = np.concatenate([rng.choice(tr[labels[tr] == c], 500, replace=False) for c in range(3)])
    assert len(va) == 969 and len(set(groups[ids])) == 1421
    assert not set(groups[ids]).intersection(groups[va])
    return rows, texts, labels, ids


def encode(inputs):
    import torch
    from transformers import AutoModel, AutoTokenizer
    key = hashlib.sha256((REV + json.dumps(inputs, ensure_ascii=False)).encode()).hexdigest()
    folder = Path(tempfile.gettempdir()) / ("nir_120_" + str(os.getuid()))
    folder.mkdir(mode=0o700, exist_ok=True)
    file = folder / (key + ".npy")
    if file.exists():
        return np.load(file, allow_pickle=False)
    torch.set_num_threads(6)
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV, local_files_only=True)
    network = AutoModel.from_pretrained(MODEL, revision=REV, add_pooling_layer=False,
                                         local_files_only=True, use_safetensors=False).eval()
    enc = tok(inputs, truncation=True, max_length=128, padding=True, return_tensors="pt")
    order = np.argsort(enc.attention_mask.sum(1).numpy(), kind="stable")
    mat = np.empty((len(inputs), 1024), dtype=np.float32)
    with torch.inference_mode():
        for i in range(0, len(order), 48):
            take = order[i:i+48]
            mask = enc.attention_mask[take]
            limit = int(mask.sum(1).max())
            mask = mask[:, :limit]
            h = network(input_ids=enc.input_ids[take, :limit], attention_mask=mask).last_hidden_state
            mat[take] = ((h * mask[:, :, None]).sum(1) / mask.sum(1)[:, None]).numpy()
            if i % 480 == 0:
                print(i, "из", len(inputs), flush=True)
    assert np.isfinite(mat).all()
    np.save(file, mat)
    return mat


def vectors():
    rows, texts, labels, ids = original()
    inputs = [f"Текст: {texts[i]}\nАспект: {rows[i]['aspect']['text']}" for i in ids]
    features = encode(inputs)
    center = features.mean(axis=0)
    ref = normalize(features - center)
    sim = ref @ ref.T
    np.fill_diagonal(sim, -np.inf)
    density = np.partition(sim, -10, axis=1)[:, -10]
    return ids, labels[ids], ref, center, density


def safe(text):
    return (8 <= len(text.split()) <= 30 and len(text) <= 235
            and not re.search(r"сексуа|насили|порно|изнасил|уби[тй]|расстрел|террорист|арест|приговор|преступ|домогат|подозрева[ею]|педофил|лишени[ея] свободы", text, re.I) and
            not re.search(r"@|#|https?|www\.|(?:\d\D{0,3}){5}|[\w-]+\.(ru|com|net|org|рф)\b",
                          text, re.I))


def main():
    rows, texts, labels, _ = original()
    ids, y, ref, center, s = vectors()
    med = float(np.median(s))
    rng = np.random.default_rng(15122026)
    selected, seen = [], set()
    for c in range(3):
        for sparse in (False, True):
            ok = [j for j in rng.permutation(len(ids))
                  if y[j] == c and (s[j] < med) == sparse and safe(texts[ids[j]])
                  and rows[ids[j]]["aspect"]["text"].lower() in texts[ids[j]].lower()]
            # Three media are represented in every cell. Each pair gets the same anchor.
            picked = []
            for source, count in (("lenta", 4), ("lj", 3), ("twitter", 3)):
                for _ in range(count):
                    j = next(j for j in ok if rows[ids[j]]["source"] == source
                             and texts[ids[j]].lower() not in seen)
                    seen.add(texts[ids[j]].lower())
                    a = int(ids[j])
                    picked.append(dict(anchor=a, label=c, source=source,
                                       ner=rows[a]["aspect"]["ner"], sparse=sparse, s10=float(s[j])))
            rng.shuffle(picked)
            selected.extend(picked)
    assert len(seen) == len(selected) == 60
    result = {"median": med, "sample": selected}
    f = HERE / "train_sample.json"
    if f.exists():
        assert json.loads(f.read_text()) == result
    else:
        f.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print("Образцы", len(selected), Counter(a["label"] for a in selected), med)


if __name__ == "__main__":
    main()
