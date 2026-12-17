"""Batch the already-generated answers for CPU encoding. No API calls."""
import json
import os
import sys
import time
from hashlib import sha256

os.environ.update(HF_HUB_OFFLINE="1", DISABLE_SAFETENSORS_CONVERSION="1",
                  TOKENIZERS_PARALLELISM="false")
from generate import jobs, filename, DIR, METHODS, OUT, np
from neural_pilot import MODEL, REV
import pandas as pd


def block(tuples, records):
    rows = []
    for t in tuples:
        doc = records[filename(t).name] if records else json.loads(filename(t).read_text())
        assert all(t[x] == doc[x] for x in ("block", "method", "anchor", "label", "row", "seed"))
        items = json.loads(doc["answer"])["items"]
        assert len(items) == 5
        for i, (idx, obj) in enumerate(zip(doc["anchor"], items)):
            rows.append(dict(block=doc["block"], method=doc["method"], row=doc["row"],
                             anchor=idx, pos=i, label=doc["label"], digest=doc["digest"],
                             text=obj["text"].strip(), target=obj["aspect"].strip()))
    return pd.DataFrame(rows)


def encoder():
    import torch
    from transformers import AutoModel, AutoTokenizer
    torch.set_num_threads(4)
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV, local_files_only=True)
    net = AutoModel.from_pretrained(MODEL, revision=REV, local_files_only=True, add_pooling_layer=False).eval()
    def apply(rows, text_only=False):
        if text_only:
            texts = rows.text.tolist()
        else:
            texts = [f"Текст: {r.text}\nАспект: {r.target}" for r in rows.itertuples()]
        out = []
        with torch.inference_mode():
            for i in range(0, len(texts), 16):
                batch = tok(texts[i:i+16], truncation=True, max_length=128,
                            padding=True, return_tensors="pt")
                h = net(**batch).last_hidden_state
                mask = batch.attention_mask[:, :, None]
                out.append(((h * mask).sum(1) / mask.sum(1)).numpy())
        return np.concatenate(out)
    return apply


def read(wait=False, repeat=False, fresh=False, transfer=False):
    deadline = time.monotonic() + 720
    tasks = jobs(repeat=repeat, fresh=fresh, transfer=transfer)
    prefix = "transfer" if transfer else ("fresh" if fresh else ("repeat" if repeat else "vectors"))
    backup = OUT / "local" / ("first.jsonl" if prefix == "vectors" else f"{prefix}.jsonl")
    records = {}
    if backup.exists():
        records = {filename(o).name: o for o in map(json.loads, backup.read_text().splitlines())}
        assert len(records) == len(tasks)
    DIR.mkdir(exist_ok=True, parents=True, mode=0o700)
    vectors, frames = [], []
    encode = None
    count = 3 if (fresh or transfer) else 9
    for b in range(count):
        items = [t for t in tasks if t["block"] == b]
        while not records and not all(filename(t).exists() and filename(t).stat().st_size > 0 for t in items):
            if not wait or time.monotonic() >= deadline:
                raise RuntimeError(f"Missing answers in block {b}")
            time.sleep(3)
        frame = block(items, records)
        assert len(frame) == (150 if transfer else (100 if fresh else (25 if repeat else 75)))
        sig = sha256(frame.to_csv(index=False).encode()).hexdigest()
        path = DIR / f"{prefix}_{b}.npz"
        if not path.exists():
            if encode is None:
                encode = encoder()
            np.savez(path, values=encode(frame), signature=sig)
            print("Encoded", b+1, "of", count, "blocks", flush=True)
        with np.load(path) as a:
            assert str(a["signature"]) == sig
            vectors.append(a["values"])
        frames.append(frame)
    frame = pd.concat(frames, ignore_index=True)
    assert frame.digest.nunique() == 1
    assert frame.groupby("anchor").pos.nunique().eq(1).all()
    methods = 2 if (fresh or transfer) else (1 if repeat else len(METHODS))
    assert frame.groupby("anchor").method.nunique().eq(methods).all()
    if not records:
        backup.parent.mkdir(exist_ok=True, mode=0o700)
        result = "".join(filename(t).read_text().strip() + "\n" for t in tasks)
        tmp = backup.with_suffix(".tmp")
        tmp.write_text(result)
        tmp.replace(backup)
    return frame, np.concatenate(vectors)


def remote_answers(wait=False):
    """Offline. Keep the two API calls for each identical prompt paired."""
    from deepseek import tasks, load, path, MODEL
    inputs = tasks()
    deadline = time.monotonic() + 720
    while not all(path(t).exists() and path(t).stat().st_size for t in inputs):
        if not wait or time.monotonic() >= deadline:
            raise RuntimeError("Missing API answers")
        time.sleep(2)
    rows = []
    stats = []
    for t in inputs:
        doc = load(t)
        stats.append(dict(block=doc["block"], row=doc["row"], method=doc["method"],
                          request=doc["prompt_sha256"], model=doc["model"], provider=doc["provider"],
                          cost=doc["usage"]["cost"], tokens_in=doc["usage"]["prompt_tokens"],
                          tokens_out=doc["usage"]["completion_tokens"], finish=doc["reason"]))
        for i, (idx, obj) in enumerate(zip(doc["anchor"], json.loads(doc["answer"])["items"])):
            rows.append(dict(block=doc["block"], method=doc["method"], row=doc["row"],
                             anchor=idx, pos=i, label=doc["label"], digest=MODEL,
                             text=obj["text"].strip(), target=obj["aspect"].strip()))
    frame = pd.DataFrame(rows)
    info = pd.DataFrame(stats)
    assert info.groupby("request").method.nunique().eq(2).all() and len(info) == 90
    info.to_csv(OUT / "deepseek_usage.csv", index=False)
    assert len(frame) == 450 and frame.groupby("anchor").pos.nunique().eq(1).all()
    sig = sha256(frame.to_csv(index=False).encode()).hexdigest()
    DIR.mkdir(exist_ok=True, parents=True, mode=0o700)
    saved = DIR / "deepseek_vectors.npz"
    if not saved.exists():
        np.savez(saved, values=encoder()(frame), signature=sig)
    with np.load(saved) as vectors:
        assert sig == str(vectors["signature"])
        return frame, vectors["values"]


if __name__ == "__main__":
    if "--deepseek" in sys.argv:
        df, z = remote_answers(wait="--wait" in sys.argv)
    else:
        df, z = read(wait="--wait" in sys.argv, repeat="--repeat" in sys.argv,
                     fresh="--fresh" in sys.argv, transfer="--transfer" in sys.argv)
    print("Final", z.shape, df.digest.iloc[0])
