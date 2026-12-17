"""Frozen CPU encoder for a paired CABSAR pilot. All inputs are local."""
import os
os.environ.update(HF_HUB_OFFLINE="1", TOKENIZERS_PARALLELISM="false",
                  OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="3")
import json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import sys
import time
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from neural_pilot import CACHE, DATA, MODEL, REV, data

N = 75
POOL = DATA / "synthetic_aspect_attr_v2_batch_5.json"


def blocks(texts, y, groups, src):
    rows = [json.loads(line) for line in POOL.read_text().splitlines()]
    pool = np.flatnonzero(src == 1)
    assert len(rows) == len(pool)
    strata = defaultdict(lambda: [[], [], []])
    for i, row in zip(pool, rows):
        fragment = " ".join(row["text"].split())
        a = row["aspect"]["text"]
        assert texts[i] == f"Текст: {fragment}\nАспект: {a}"
        if fragment.count(a) == 1 and fragment.lower().count(a.lower()) == 1:
            key = row["subtopic"], row["platform"], row["aspect"]["ner"]
            strata[key][y[i]].append(i)
    rng = np.random.default_rng(814031)
    available = []
    for key in sorted(strata):
        cols = [rng.permutation(col) for col in strata[key]]
        for k in range(0, min(map(len, cols)) - 1, 2):
            block = np.stack([col[k:k+2] for col in cols], axis=1)
            names = [texts[r].rsplit("\nАспект: ", 1)[1].lower() for r in block.ravel()]
            if len(set(groups[block.ravel()])) != 6:
                continue
            if all(sum(groups[r].count(a) for r in block.ravel()) == 1 for a in names):
                available.append(block)
    assert len(available) >= 2*N
    chosen = rng.permutation(available)[:2*N]
    for b in chosen:
        assert np.array_equal(y[b], [[0, 1, 2], [0, 1, 2]])
    return chosen, rng.choice([-1, 1], size=len(chosen))


def combine(texts, groups, src, ids, turns):
    # Rows follow original fragment order in both conditions.
    result = []
    actual = set(groups[src == 0])
    for block, step in zip(ids, turns):
        for shift in (0, step):
            batch = {}
            for left, right in zip(block[0], np.roll(block[1], shift)):
                a, b = [texts[r].rsplit("\nАспект: ", 1)[1] for r in (left, right)]
                parts = [texts[r].rsplit("\nАспект: ", 1)[0].removeprefix("Текст: ")
                         for r in (left, right)]
                sentence = " ".join(parts)
                assert sentence.lower() not in actual
                for r, target in ((left, a), (right, b)):
                    assert sentence.lower().count(target.lower()) == 1
                    batch[r] = f"Текст: {sentence}\nАспект: {target}"
            result.extend(batch[r] for r in block.ravel())
    assert len(set(result)) == len(result)
    return result


def spans(tok, examples):
    encoded = tok(examples, truncation=True, max_length=128, return_offsets_mapping=True)
    locs = []
    for txt, offsets in zip(examples, encoded["offset_mapping"]):
        context, target = txt.rsplit("\nАспект: ", 1)
        start = context.find(target, len("Текст: "))
        stop = start + len(target)
        if start == -1 or offsets[-2][1] < len(txt.rstrip()):
            locs.append([])
            continue
        locs.append([k for k, (l, r) in enumerate(offsets) if l < stop and r > start])
    return encoded["input_ids"], locs


def input_data(series, reverse=False):
    texts, y, groups, src = data()
    ids, turns = blocks(texts, y, groups, src)
    part = slice(series*N, (series+1)*N)
    ids, turns = ids[part], turns[part]
    if reverse:
        turns = -turns
    joined = combine(texts, groups, src, ids, turns)
    key = sha256((REV + json.dumps(joined)).encode() + ids.tobytes()).hexdigest()
    filename = CACHE / f"joined23_{key[:16]}.npz"
    return texts, y, groups, src, ids, turns, joined, filename


def encode(series, reverse=False):
    import torch
    from transformers import AutoModel, AutoTokenizer
    from transformers.utils import logging
    logging.set_verbosity_error()
    torch.set_num_threads(3)
    texts, _, _, src, ids, turns, joined, path = input_data(series, reverse=reverse)
    print("Series", series, path, flush=True)
    if path.exists():
        return
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV, local_files_only=True)
    checks = np.r_[np.flatnonzero(src == 0)[:12], ids.ravel()[:12]]
    seq, pos = spans(tok, joined + [texts[i] for i in checks])
    assert all(pos)
    lengths = np.array(list(map(len, seq)))
    print("Inputs", len(joined), "max tokens", lengths.max(), flush=True)
    net = AutoModel.from_pretrained(MODEL, revision=REV, local_files_only=True,
                                    add_pooling_layer=False, dtype=torch.bfloat16).eval()
    assert len(net.encoder.layer) == 24
    net.encoder.layer = net.encoder.layer[:-1]
    result = np.empty((len(seq), 2, 1024), np.float32)
    order = lengths.argsort()
    start = time.monotonic()
    with torch.inference_mode():
        for i in range(0, len(seq), 12):
            idx = order[i:i+12]
            batch = tok.pad({"input_ids": [seq[j] for j in idx]}, return_tensors="pt")
            h = net(**batch).last_hidden_state.float().numpy()
            for j, r in enumerate(idx):
                result[r, 0] = h[j, :lengths[r]].mean(0)
                result[r, 1] = h[j, pos[r]].mean(0)
            if i % 120 == 0:
                print(i+len(idx), round(time.monotonic()-start, 1), "s", flush=True)
    assert np.isfinite(result).all()
    CACHE.mkdir(mode=0o700, exist_ok=True)
    with path.with_suffix(".tmp").open("wb") as file:
        np.savez(file, features=result[:len(joined)].reshape(N, 2, 6, 2, 1024),
                 check_idx=checks, check_features=result[len(joined):], ids=ids, turns=turns)
    path.with_suffix(".tmp").replace(path)
    print("Saved", path, flush=True)


if __name__ == "__main__":
    for series_arg in sys.argv[1:] or ["0"]:
        assert series_arg in ("0", "1")
        encode(int(series_arg))
