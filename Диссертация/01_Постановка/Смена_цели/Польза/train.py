"""Completely offline full fine-tuning. Saves outputs, never weights or raw texts."""
import argparse
from hashlib import sha256
from pathlib import Path
import time
from design import prepare, SEEDS, ARMS, RUNS, MODEL, REV
import numpy as np
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer
from transformers.utils import logging

BATCH, STEPS = 30, 60
logging.set_verbosity_error()
torch.set_num_threads(3)


def save(path, **values):
    temp = path.with_suffix(".tmp.npz")
    np.savez_compressed(temp, **values)
    temp.replace(path)


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12)


def projection(delta, w, yl, yr):
    # For equal classes the normal is undefined, stored as zero and not analysed.
    return (unit(w[yr]-w[yl])*delta).sum(1)


def trainer(inputs, labels, variants, meta):
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV, local_files_only=True)
    pack = tok(inputs, padding="max_length", max_length=128, truncation=False, return_tensors="pt")
    lengths = pack.attention_mask.sum(1).numpy()
    assert lengths.max() <= 128 and pack.input_ids.shape == (len(inputs), 128)
    print("Max tokens", lengths.max(), "device", torch.cuda.get_device_name(), flush=True)
    ids, mask = pack.input_ids.cuda(), pack.attention_mask.cuda()
    targets = torch.tensor(labels, device="cuda")
    val, pairs, y = [meta[k] for k in ("ids","pairs","y")]
    left, right = pairs.T
    paired = np.full(len(val), -1)
    paired[pairs.ravel()] = np.arange(pairs.size)
    order = np.argsort(lengths[val], kind="stable")

    def batch(rows, width):
        idx = torch.as_tensor(rows, device="cuda")
        return dict(input_ids=ids[idx, :width], attention_mask=mask[idx, :width])

    @torch.inference_mode()
    def evaluate(net):
        net.eval()
        logits = np.empty((len(val), 3), np.float32)
        h = np.full((3, pairs.size, 1024), np.nan, np.float32)
        def record(layer, args):
            activations.append(args[0][:, 0] if args[0].ndim == 3 else args[0])
        # Input to layer 13 = output of layer 12, input to head = output of layer 24.
        hooks = [module.register_forward_pre_hook(record) for module in
                 (net.roberta.encoder.layer[12], net.classifier, net.classifier.out_proj)]
        try:
            with torch.autocast("cuda", dtype=torch.bfloat16):
                for i in range(0, len(val), 64):
                    loc = order[i:i+64]
                    rows = val[loc]
                    activations = []
                    out = net(**batch(rows, int(lengths[rows].max())))
                    logits[loc] = out.logits.float().cpu().numpy()
                    keep = np.flatnonzero(paired[loc] >= 0)
                    assert len(activations) == 3
                    if keep.size:
                        h[:, paired[loc[keep]]] = torch.stack(activations)[:, keep].float().cpu().numpy()
        finally:
            for handle in hooks:
                handle.remove()
        assert np.isfinite(logits).all() and np.isfinite(h).all()
        w = net.classifier.out_proj.weight.detach().float().cpu().numpy()
        dist = []
        for x in h[:2]:
            a, b = unit(x).reshape(len(pairs), 2, -1).transpose(1, 0, 2)
            dist.append(np.linalg.norm(b-a, axis=1))
        z = h[2].reshape(len(pairs), 2, -1)
        delta = z[:, 1]-z[:, 0]
        proj = projection(delta, w, y[left], y[right])
        # Check row mapping and sign against the actual (autocast) logit differences.
        layer = net.classifier.out_proj
        with torch.autocast("cuda", dtype=torch.bfloat16):
            ref = layer(torch.from_numpy(h[2]).cuda()).float().cpu().numpy()
        assert np.allclose(ref, logits[pairs.ravel()], atol=.03, rtol=.01)
        return dict(logits=logits, dist12=dist[0], dist24=dist[1], proj=proj), (delta, w)

    def fit(rep, j, before, ref):
        seed = SEEDS[rep]
        torch.manual_seed(seed)
        net = AutoModelForSequenceClassification.from_pretrained(
            MODEL, revision=REV, local_files_only=True, num_labels=3,
            pad_token_id=tok.pad_token_id).cuda()
        assert len(net.roberta.encoder.layer) == 24 and all(p.requires_grad for p in net.parameters())
        head = sha256(b"".join(p.detach().cpu().numpy().tobytes() for p in net.classifier.parameters())).hexdigest()
        if before is not None:
            stats, _ = evaluate(net)
            save(before, **{k:stats[k] for k in ("dist12","dist24")}, design=meta["signature"])
        net.train()
        train = variants[rep, j]
        widths = lengths[variants[rep]].max(0)
        rng = np.random.default_rng(seed)
        batches = np.concatenate([rng.permutation(len(train)) for _ in range(3)]).reshape(STEPS, BATCH)
        opt = torch.optim.AdamW(net.parameters(), lr=2e-5, weight_decay=.01, fused=True)
        torch.manual_seed(seed+50000)
        losses = []
        for step, positions in enumerate(batches):
            rows = train[positions]
            opt.param_groups[0]["lr"] = 2e-5 * min((step+1)/6, (STEPS-step)/(STEPS-6))
            opt.zero_grad(set_to_none=True)
            with torch.autocast("cuda", dtype=torch.bfloat16):
                out = net(**batch(rows, int(widths[positions].max())),
                          labels=targets[torch.as_tensor(rows, device="cuda")])
            losses.append(out.loss.detach())
            out.loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1., error_if_nonfinite=True)
            opt.step()
        del opt, out
        stats, (dz, w) = evaluate(net)
        stats.update(loss=torch.stack(losses).float().cpu().numpy(), head=head)
        if ref is None:
            assert j == 0
            ref = (dz, w)
        stats["proj_fixed_w"] = projection(dz, ref[1], y[left], y[right])
        stats["proj_fixed_z"] = projection(ref[0], w, y[left], y[right])
        return stats, ref
    return fit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    inputs, labels, variants, meta = prepare()
    sig = sha256(Path(__file__).read_bytes()+meta["signature"].encode()).hexdigest()
    print("Design", meta["signature"], "fits", len(SEEDS)*len(ARMS), flush=True)
    if args.check:
        tok = AutoTokenizer.from_pretrained(MODEL, revision=REV, local_files_only=True)
        lengths = np.array(list(map(len, tok(inputs)["input_ids"])))
        assert lengths.max()<=128
        print("Inputs", len(inputs), "max tokens", lengths.max(), "CUDA available",torch.cuda.is_available())
        return
    RUNS.mkdir(exist_ok=True)
    fit = trainer(inputs, labels, variants, meta)
    save(RUNS/"design.npz", **meta, experiment=sig, arms=ARMS, seeds=SEEDS)
    print("Libraries", torch.__version__, torch.version.cuda, flush=True)
    for rep, seed in enumerate(SEEDS):
        paths = [RUNS/f"{rep}_{a}.npz" for a in ARMS]
        missing = [i for i, p in enumerate(paths) if not p.exists()]
        ref, head = None, None
        for j, path in enumerate(paths):
            if path.exists():
                with np.load(path) as old:
                    assert old["experiment"].item() == sig
                    if head is None:
                        head = old["head"].item()
                    assert old["head"].item() == head
                if j or not missing:
                    continue
            start = time.monotonic()
            print("Fitting", rep, ARMS[j], flush=True)
            before = RUNS/"before.npz" if rep == 0 and j == 0 else None
            stats, ref = fit(rep, j, before, ref)
            if head is None:
                head = stats["head"]
            assert head == stats["head"]
            elapsed = time.monotonic()-start
            if not path.exists():
                save(path, **stats, seed=seed, rep=rep, arm=ARMS[j], steps=STEPS, seconds=elapsed,
                     experiment=sig)
            else:
                with np.load(path) as old:
                    assert np.allclose(old["logits"], stats["logits"])
            print("Done", rep*len(ARMS)+j+1, "/", len(SEEDS)*len(ARMS), round(elapsed, 2), "s", flush=True)


if __name__ == "__main__":
    main()
