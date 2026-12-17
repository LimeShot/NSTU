"""Full RuRoBERTa fine-tuning from cached DeepSeek answers. No network or test data."""
import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import sys
import time

os.environ.update(HF_HUB_OFFLINE="1", DISABLE_SAFETENSORS_CONVERSION="1",
                  TOKENIZERS_PARALLELISM="false", HF_HUB_DISABLE_PROGRESS_BARS="1")
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))
from generate import data, setup, CACHE
from deepseek import tasks, load
from neural_pilot import MODEL, REV
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score
from threadpoolctl import threadpool_limits

SEEDS = {225: (1, 2, 3, 4, 42), 1500: (1, 2, 3)}
ARMS = ("base", "repeat", "random", "first", "direct")
BATCH, EPOCHS = 32, 4


def prepare():
    texts, y, groups, src = data()
    _, ids, val, _, _, _ = next(setup())
    train_real = np.flatnonzero(src == 0)
    assert np.array_equal(train_real, np.arange(len(train_real)))
    additional = np.flatnonzero((src == 0) & ~np.isin(groups, groups[np.r_[ids, val]]))
    for name, check in (("decision", val), ("additional", additional)):
        with np.load(OUT.parent/f"{name}_predictions.npz") as z:
            assert np.array_equal(check, z["ids"]) and np.array_equal(y[check], z["y"])
    assert len(val) == 969 and len(additional) == 2099
    valid = np.r_[val, additional]
    assert not set(groups[ids]) & set(groups[valid])
    assert not set(groups[val]) & set(groups[additional])
    df = pd.read_csv(OUT.parent/"deepseek_items.csv")
    choices = pd.read_csv(OUT.parent/"deepseek.csv").set_index(["label", "row"])
    responses = []
    for t in tasks():
        doc = load(t)
        for i, (anchor, item) in enumerate(zip(doc["anchor"], json.loads(doc["answer"])["items"])):
            responses.append((doc["method"], doc["row"], i, anchor, doc["label"],
                              item["text"].strip(), item["aspect"].strip()))
    assert len(responses) == len(df) == 450
    idx = np.array([s[3] for s in responses])
    anchors = np.unique(idx)
    assert len(anchors) == 225 and set(anchors) <= set(ids)
    assert df[["method","row","pos","anchor","label"]].values.tolist() == [list(s[:5]) for s in responses]
    assert np.array_equal(y[idx], df.label)
    assert not set(" ".join(s[5].lower().split()) for s in responses) & set(groups[valid])
    offset = len(train_real)
    inputs = texts[:offset] + [f"Текст: {s[5]}\nАспект: {s[6]}" for s in responses]
    labels = np.r_[y[:offset], y[idx]]
    left, right = [], []
    for key, q in df.groupby(["label", "row"]):
        a, b = [q[q.method == name].sort_values("pos").index.to_numpy()
                for name in ("deepseek0", "deepseek1")]
        assert len(a) == len(b) == 5 and np.array_equal(idx[a], idx[b])
        if df.own[a[0]] < df.own[b[0]]:
            a, b = b, a
        assert df.method[a[0]] == choices.loc[key, "chosen"]
        left.append(a[1:])
        right.append(b[1:])
    a, b = np.array(left), np.array(right)
    assert a.shape == b.shape == (45, 4)
    # Match the original linear experiment, skipping its ten draws for the top third.
    rng = np.random.default_rng(413658)
    for _ in range(10):
        rng.integers(2, size=(15, 1))
    picks = []
    for _ in range(10):
        p = rng.integers(2, size=(45, 1)).astype(bool)
        picks.extend([np.where(p, a, b), np.where(p, b, a)])
    order = np.argsort(idx[a.ravel()])
    def rows(m):
        return m.ravel()[order]+offset
    origins = idx[a.ravel()][order]
    assert len(np.unique(origins)) == 180 and np.all(np.bincount(y[origins]) == 60)
    own = df.own.to_numpy()
    direct = rows(np.where(own[a] >= own[b], a, b))
    base = {225: anchors, 1500: ids}
    extra = {"repeat": origins, "first": rows(a), "direct": direct}
    variants = {}
    for size, seeds in SEEDS.items():
        for j, seed in enumerate(seeds):
            additions = dict(extra, random=rows(picks[j]))
            arms = {"base": base[size]}
            for name, items in additions.items():
                assert np.array_equal(labels[items], y[origins])
                if name != "repeat":
                    assert np.array_equal(idx[items-offset], origins)
                arms[name] = np.r_[base[size], items]
            variants[size, seed] = arms
    meta = dict(ids=valid, y=labels[valid], group=np.unique(groups[valid], return_inverse=True)[1],
                split=np.repeat([0, 1], [len(val), len(additional)]))
    return inputs, labels, variants, meta


def trainer(inputs, labels, meta):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    from transformers.utils import logging
    logging.set_verbosity_error()
    torch.set_num_threads(3)
    print("Device", torch.cuda.get_device_name(), flush=True)
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV, local_files_only=True)
    encoded = tok(inputs, padding="max_length", max_length=128, truncation=True, return_tensors="pt")
    lengths = encoded.attention_mask.sum(1).numpy()
    assert np.array_equal(lengths[:-450], np.load(CACHE/"length.npy")[:len(inputs)-450])
    ids, mask = encoded.input_ids.cuda(), encoded.attention_mask.cuda()
    target = torch.tensor(labels, device="cuda")
    valid = meta["ids"]
    by_length = np.argsort(lengths[valid], kind="stable")
    eval_batches = [by_length[i:i+64] for i in range(0, len(valid), 64)]

    def batch(rows, width):
        loc = torch.as_tensor(rows, device="cuda")
        return dict(input_ids=ids[loc, :width], attention_mask=mask[loc, :width])

    def fit(arms, name, seed):
        train = arms[name]
        # With augmentation, draw the same dropout masks by keeping batch shapes identical.
        widths = lengths[train] if name == "base" else np.maximum.reduce(
            [lengths[r] for key, r in arms.items() if key != "base"])
        rng = np.random.default_rng(seed)
        batches = [s[i:i+BATCH] for s in (rng.permutation(len(train)) for _ in range(EPOCHS))
                   for i in range(0, len(train), BATCH)]
        steps = len(batches)
        warmup = math.ceil(.06*steps)
        torch.manual_seed(seed)
        model = AutoModelForSequenceClassification.from_pretrained(
            MODEL, revision=REV, local_files_only=True, num_labels=3,
            pad_token_id=tok.pad_token_id).cuda().train()
        assert len(model.roberta.encoder.layer) == 24 and all(p.requires_grad for p in model.parameters())
        opt = torch.optim.AdamW([dict(params=[p for p in model.parameters() if p.ndim>1], weight_decay=.01),
                                 dict(params=[p for p in model.parameters() if p.ndim==1], weight_decay=0.)],
                                lr=2e-5, fused=True)
        for step, positions in enumerate(batches):
            lr = 2e-5 * min(step / warmup, (steps-step) / (steps-warmup))
            for group in opt.param_groups:
                group["lr"] = lr
            opt.zero_grad(set_to_none=True)
            rows = train[positions]
            with torch.autocast("cuda", dtype=torch.bfloat16):
                loss = model(**batch(rows, int(widths[positions].max())),
                             labels=target[torch.as_tensor(rows, device="cuda")]).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
            opt.step()
        del opt
        model.eval()
        pred = np.empty(len(valid), dtype=np.int8)
        with torch.inference_mode(), torch.autocast("cuda", dtype=torch.bfloat16):
            for loc in eval_batches:
                rows = valid[loc]
                logits = model(**batch(rows, int(lengths[rows].max()))).logits
                assert torch.isfinite(logits).all()
                pred[loc] = logits.argmax(1).cpu().numpy()
        return pred, steps
    return fit


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--size", type=int, choices=SEEDS)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        inputs, labels, variants, meta = prepare()
    print("Prepared", len(variants)*len(ARMS), "runs. Validation:", np.bincount(meta["split"]), flush=True)
    if args.check:
        return
    root = OUT/"runs"
    root.mkdir(exist_ok=True)
    fit = None
    digest = sha256((REV+json.dumps(inputs)+str((BATCH, EPOCHS))).encode() + labels.tobytes()
                    + meta["ids"].tobytes() + Path(__file__).read_bytes()).digest()
    for (size, seed), arms in variants.items():
        if args.size and size != args.size:
            continue
        signature = sha256(digest+b"".join(arms[k].tobytes() for k in ARMS)).hexdigest()
        for name in ARMS:
            path = root/f"{size}_{seed}_{name}.npz"
            if path.exists():
                with np.load(path) as saved:
                    assert saved["signature"].item() == signature
                continue
            if fit is None:
                fit = trainer(inputs, labels, meta)
            start = time.monotonic()
            pred, steps = fit(arms, name, seed)
            elapsed = time.monotonic()-start
            temp = path.with_suffix(".tmp.npz")
            np.savez_compressed(temp, **meta, pred=pred, size=size, arm=name, seed=seed, steps=steps,
                                seconds=elapsed, train=arms[name], signature=signature)
            temp.replace(path)
            scores = [100*f1_score(meta["y"][i], pred[i], average="macro") for i in (meta["split"] == 0, meta["split"] == 1)]
            print(size, seed, name, steps, np.round(scores, 3), round(elapsed, 1), "s", flush=True)


if __name__ == "__main__":
    main()
