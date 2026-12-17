"""Exploratory CABSAR check. Reads only train and four archived pools. No network."""
import os
from pathlib import Path
import sys

os.environ.update(HF_HUB_OFFLINE="1", DISABLE_SAFETENSORS_CONVERSION="1",
                  TOKENIZERS_PARALLELISM="false", OPENBLAS_NUM_THREADS="1")
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import normalize
from neural_pilot import CACHE, MODEL, REV, data
from stress import geo, masks

ARMS = ("base", "random", "sparse", "sparse_high")
STEPS = 60
BATCH = 30


def samples(y, groups, source):
    real = np.flatnonzero(source == 0)
    unique = ~pd.Series(groups).duplicated(keep=False).to_numpy()
    emb = np.load(CACHE / "emb.npy", mmap_mode="r")
    assert len(emb) == len(y) and np.isfinite(emb).all()
    folds = StratifiedGroupKFold(5, shuffle=True, random_state=961411)
    for fold, (tr, va) in enumerate(folds.split(real, y[real], groups[real])):
        rng = np.random.default_rng(706180 + fold)
        train, val = real[tr], real[va]
        base = np.concatenate([rng.permutation(train[y[train] == c])[:50] for c in range(3)])
        assert not set(groups[base]) & set(groups[val])
        x = normalize(emb - emb[base].mean(0))
        chosen = {name: [] for name in ARMS[1:]}
        fallback = dict.fromkeys(ARMS, 0)
        for p in range(1, 5):
            pool = np.flatnonzero(unique & (source == p))
            d, m, _ = geo(x, y, base, pool, 10)
            mask = masks(d, m)
            for c in range(3):
                n = 37 + int((p - 1 + c + fold) % 4 < 2)
                order = rng.permutation(np.flatnonzero(y[pool] == c))
                for name in chosen:
                    ok = mask[name][order]
                    sub = np.r_[order[ok], order[~ok]][:n]
                    fallback[name] += int((~mask[name][sub]).sum())
                    chosen[name].append(pool[sub])
        arms = {"base": np.tile(base, 4)}
        for name, pieces in chosen.items():
            syn = np.concatenate(pieces)
            assert len(np.unique(groups[syn])) == 450
            assert np.all(np.bincount(y[syn]) == 150)
            assert not set(groups[syn]) & set(groups[real])
            arms[name] = np.r_[base, syn]
        # Match the label sequence across all arms before shuffling.
        arms = {k: v[np.argsort(y[v], kind="stable")] for k, v in arms.items()}
        assert all(np.array_equal(y[v], y[arms["base"]]) for v in arms.values())
        yield fold, val, arms, fallback


def run():
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    from transformers.utils import logging
    logging.set_verbosity_error()
    print(torch.cuda.get_device_name(), flush=True)
    texts, y, groups, source = data()
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV, local_files_only=True)
    tokens = tok(texts, padding="max_length", max_length=128, truncation=True, return_tensors="pt")
    lengths = tokens.attention_mask.sum(1).numpy()
    assert np.array_equal(lengths, np.load(CACHE / "length.npy"))
    inputs = tokens.input_ids.cuda()
    mask = tokens.attention_mask.cuda()
    labels = torch.tensor(y, device="cuda")

    def batch(idx):
        length = int(max(lengths[idx]))
        ids = torch.tensor(idx, device="cuda")
        return dict(input_ids=inputs[ids, :length], attention_mask=mask[ids, :length])

    def train(idx, val, seed):
        torch.manual_seed(seed)
        net = AutoModelForSequenceClassification.from_pretrained(
            MODEL, revision=REV, local_files_only=True, num_labels=3,
            pad_token_id=tok.pad_token_id).cuda().train()
        opt = torch.optim.AdamW(net.parameters(), lr=2e-5, weight_decay=.01, fused=True)
        rng = np.random.default_rng(seed)
        order = np.concatenate([rng.permutation(idx) for _ in range(3)]).reshape(STEPS, BATCH)
        for step, rows in enumerate(order):
            opt.param_groups[0]["lr"] = 2e-5 * min((step + 1) / 6, (STEPS - step) / (STEPS - 6))
            opt.zero_grad(set_to_none=True)
            with torch.autocast("cuda", dtype=torch.bfloat16):
                loss = net(**batch(rows), labels=labels[torch.tensor(rows, device="cuda")]).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0, error_if_nonfinite=True)
            opt.step()
        net.eval()
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
            logits = torch.cat([net(**batch(val[j:j+BATCH])).logits for j in range(0, len(val), BATCH)])
            assert torch.isfinite(logits).all()
            return logits.argmax(1).cpu().numpy()

    rows = []
    predictions = {}
    for fold, val, arms, fallback in samples(y, groups, source):
        predictions[f"ids_{fold}"] = val
        predictions[f"true_{fold}"] = y[val]
        predictions[f"group_{fold}"] = pd.factorize(groups[val])[0]
        for rep in range(2):
            seed = 71900 + 10 * fold + rep
            for name, idx in arms.items():
                pred = train(idx, val, seed)
                predictions[f"pred_{fold}_{rep}_{name}"] = pred
                score = 100 * f1_score(y[val], pred, average="macro")
                rows.append(dict(fold=fold, rep=rep, seed=seed, arm=name,
                                 fallback=fallback[name], macro_f1=score))
                print(fold, rep, name, fallback[name], round(score, 3), flush=True)
        pd.DataFrame(rows).to_csv(OUT / "finetune.csv", index=False)
        np.savez_compressed(OUT / "predictions.npz", **predictions)


if __name__ == "__main__":
    run()
