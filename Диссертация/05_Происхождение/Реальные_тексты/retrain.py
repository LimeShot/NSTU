"""New paired full fine-tunes. Reuse local model weights only."""
from cohort import HERE, BASE, SEED, BS, EPOCHS, QFILES, ARMS, digest, design, samples, split
import train as engine
from probes import check
import torch
import numpy as np
import json
import hashlib
import time
import gc

OUT = HERE / "runs"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fit(inp, arms, test, f, arm, exp, schedule, widths):
    path = OUT / f"{f}_{arm}.npz"
    if path.exists():
        with np.load(path) as old:
            assert old["exp"] == exp and np.array_equal(old["train"], arms[arm])
        return
    gc.collect()
    now = time.monotonic()
    seed = SEED + f*71 + 12
    torch.manual_seed(seed)
    net = engine.network(3)
    head = engine.fingerprint(net)
    opt = torch.optim.AdamW(net.parameters(), lr=engine.LR, weight_decay=.01, fused=True)
    ids, mask, _ = inp.inputs["aspect"]
    labels = torch.tensor(inp.y, device="cuda")
    batches = torch.as_tensor(arms[arm][schedule], device="cuda")
    net.train()
    torch.manual_seed(seed+6000)
    losses = []
    steps = len(batches)
    assert steps == 90
    for it, (index, width) in enumerate(zip(batches, widths)):
        opt.zero_grad(set_to_none=True)
        with engine.autocast():
            z = net(input_ids=ids[index,:width],attention_mask=mask[index,:width]).logits
            loss = torch.nn.functional.cross_entropy(z.float(), labels[index])
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
        opt.param_groups[0]["lr"] = engine.LR*min((it+1)/8,(steps-it)/(steps-8.))
        opt.step()
        losses.append(loss.detach())
    del opt
    net.zero_grad(set_to_none=True)
    losses = torch.stack(losses).float().cpu().numpy()
    z = engine.forward(net,inp,"aspect",test)
    assert np.isfinite(losses).all() and np.isfinite(z).all()
    with path.with_suffix(".tmp").open("wb") as fd:
        np.savez_compressed(fd, train=arms[arm], ids=test, logits=z, seed=seed, fold=f,
                            head=head, order=sha(schedule.tobytes()), widths=widths, exp=exp, arm=arm, loss=losses)
    path.with_suffix(".tmp").replace(path)
    print(f,arm,f"{losses[:10].mean():.3f} -> {losses[-10:].mean():.3f} in {time.monotonic()-now:.1f}s",flush=True)


def main():
    assert engine.DEVICE == "cuda"
    ident = check()
    rows = samples()
    meta = dict(features=ident, torch=str(torch.__version__), transformers=engine.transformers.__version__,
                numpy=np.__version__, gpu=torch.cuda.get_device_name(0), seed=SEED, n=len(rows),
                code={p.name:digest(p) for p in (HERE/"cohort.py", HERE/"retrain.py", *QFILES)})
    exp = sha(json.dumps(meta,sort_keys=True).encode())
    OUT.mkdir(exist_ok=True)
    info = OUT / "info.json"
    if info.exists():
        assert json.loads(info.read_text()) == meta
    else:
        info.write_text(json.dumps(meta,indent=2)+"\n")
    print(meta["gpu"],exp,flush=True)
    inp = engine.Inputs(rows)
    q = np.flatnonzero(inp.origin == 3)
    assert q.min() == len(np.load(BASE / "cache" / (ident+".npy"), mmap_mode="r"))
    path = OUT / "qwen_neutral.npz"
    if not path.exists():
        idx = q[inp.y[q]==0]
        net = engine.network(3)
        vec = engine.forward(net,inp,"aspect",idx,embedding=True)
        del net
        assert np.isfinite(vec).all()
        np.savez_compressed(path,ids=idx,x=vec.astype("float16"),exp=exp)
    for f in range(design.FOLDS):
        arms, test, _ = split(rows, f)
        rng = np.random.default_rng(SEED+71*f+12)
        schedule = np.stack([rng.permutation(900) for _ in range(EPOCHS)]).reshape(-1, BS)
        length = inp.inputs["aspect"][2]
        maxlen = np.max(np.stack([length[a[schedule]] for a in arms.values()]),axis=(0,2))
        widths = (maxlen+7)//8*8
        for arm in ARMS:
            fit(inp,arms,test,f,arm,exp,schedule,widths)
    print("All 20 paired runs complete.",flush=True)


if __name__=="__main__":
    main()
