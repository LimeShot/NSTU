"""Paired full-network fine-tuning, offline. The previous experiment remains untouched."""
from selection import ARMS, BASE, REPS, ROOT, Dataset, key
from hashlib import sha256
import gc
import json
import time
import numpy as np
import train as engine
import torch

OUT = ROOT / "runs"


def protocol(data):
    return dict(features=data.exp, torch=str(torch.__version__), transformers=engine.transformers.__version__,
                numpy=np.__version__, gpu=torch.cuda.get_device_name(0),
                code={p.name: sha256(p.read_bytes()).hexdigest() for p in
                      (ROOT / "finetune.py", ROOT / "selection.py", BASE / "train.py", BASE / "design.py")})


def fit(inp, train_ids, test_ids, fold, rep, arm, exp):
    dest = OUT / f"{rep}_{fold}_{arm}.npz"
    if dest.exists():
        with np.load(dest) as saved:
            assert saved["exp"] == exp and np.array_equal(saved["train"], train_ids)
            assert np.array_equal(saved["ids"], test_ids)
        return
    gc.collect()
    started = time.monotonic()
    seed = key(fold, rep) + 6000
    torch.manual_seed(seed)
    net = engine.network(3)
    head = engine.fingerprint(net)
    opt = torch.optim.AdamW(net.parameters(), lr=engine.LR, weight_decay=.01, fused=True)
    bs, lr = engine.BS, engine.LR
    rng = np.random.default_rng(seed)
    order = np.stack([rng.permutation(len(train_ids)) for _ in range(engine.EPOCHS)]).reshape(-1, bs)
    steps = len(order)
    assert steps == (60 if arm == "real" else 80)
    assert not np.intersect1d(train_ids, test_ids).size
    ids, mask, _ = inp.inputs["aspect"]
    labels = torch.tensor(inp.y, device=engine.DEVICE)
    batches = torch.as_tensor(train_ids[order], device=engine.DEVICE)
    net.train()
    torch.manual_seed(seed + 1000)
    losses = []
    for it, idx in enumerate(batches):
        opt.zero_grad(set_to_none=True)
        # Pad to the same width so paired runs also have the same dropout shapes.
        with engine.autocast():
            logits = net(input_ids=ids[idx], attention_mask=mask[idx]).logits
            loss = torch.nn.functional.cross_entropy(logits.float(), labels[idx])
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.)
        opt.param_groups[0]["lr"] = lr * min((it + 1) / 8, (steps - it) / (steps - 8.))
        opt.step()
        losses.append(loss.detach())
    del opt
    net.zero_grad(set_to_none=True)
    losses = torch.stack(losses).float().cpu().numpy()
    z = engine.forward(net, inp, "aspect", test_ids)
    assert np.isfinite(losses).all() and np.isfinite(z).all()
    with dest.with_suffix(".tmp").open("wb") as fd:
        np.savez_compressed(fd, train=train_ids, ids=test_ids, logits=z, head=head,
                            seed=seed, fold=fold, rep=rep, arm=arm, loss=losses,
                            order=sha256(order.tobytes()).hexdigest(), exp=exp)
    dest.with_suffix(".tmp").replace(dest)
    print(f"rep={rep} fold={fold} {arm} loss {losses[:8].mean():.3f} -> {losses[-8:].mean():.3f} "
          f"{time.monotonic() - started:.1f}s", flush=True)


def main():
    assert engine.DEVICE == "cuda", "Run on the local CUDA device."
    data = Dataset()
    meta = protocol(data)
    exp = sha256(json.dumps(meta, sort_keys=True).encode()).hexdigest()
    OUT.mkdir(exist_ok=True)
    info = OUT / "info.json"
    if info.exists():
        assert json.loads(info.read_text()) == meta
    else:
        info.write_text(json.dumps(meta, indent=2) + "\n")
    print(meta["gpu"], exp, flush=True)
    inp = engine.Inputs(data.rows)
    for rep in range(REPS):
        for fold in range(4):
            arms, _ = data.sample(fold, rep)
            test = data.tests(fold)
            for arm in ARMS:
                fit(inp, arms[arm], test, fold, rep, arm, exp)
    print("All paired runs complete.", flush=True)


if __name__ == "__main__":
    main()
