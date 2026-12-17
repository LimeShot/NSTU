"""Offline new runs. Only logits, metrics inputs and optional feature cache are written."""
import os
os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                  TOKENIZERS_PARALLELISM="false", HF_HUB_DISABLE_PROGRESS_BARS="1")
import argparse
import gc
import time
import json
from hashlib import sha256
from pathlib import Path
import numpy as np
import torch
from torch.nn.functional import cross_entropy
import transformers
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from design import HERE, SEED, REV, ARMS, FOLDS, make, read, weight, digest

MODEL = "ai-forever/ruRoberta-large"
OUT = HERE/"runs"
CACHE = HERE/"cache"
BS = 30
EPOCHS = 2
LENGTH = 96
LR = 2e-5
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
MODES = ("origin", *ARMS, "repeat")
torch.set_num_threads(3)
transformers.utils.logging.set_verbosity_error()


def autocast():
    return torch.autocast(device_type=DEVICE, dtype=torch.bfloat16, enabled=DEVICE=="cuda")


def network(n):
    return AutoModelForSequenceClassification.from_pretrained(
        MODEL, revision=REV, local_files_only=True, use_safetensors=False, num_labels=n,
        attn_implementation="sdpa").to(DEVICE)


class Inputs:
    def __init__(self,rows):
        tk = AutoTokenizer.from_pretrained(MODEL, revision=REV, local_files_only=True)
        text = [r["text"] for r in rows]
        tgt = [r["target"] for r in rows]
        self.inputs = {}
        for typ,pairs in (("text",None), ("aspect",tgt)):
            seq = tk(text, text_pair=pairs, padding="max_length", max_length=LENGTH,
                     truncation=True, return_tensors="pt", return_token_type_ids=False)
            lengths = seq["attention_mask"].sum(dim=1).numpy()
            self.inputs[typ]=(seq["input_ids"].to(DEVICE),seq["attention_mask"].to(DEVICE),lengths)
        self.y = np.array([r["y"] for r in rows])
        self.origin = np.array([r["origin"] for r in rows])

    def batch(self,mode,idx):
        ids,mask,lenvec=self.inputs[mode]
        length = ((int(lenvec[idx].max())+7)//8)*8
        k=torch.as_tensor(idx,device=DEVICE,dtype=torch.long)
        return {"input_ids":ids[k,:length],"attention_mask":mask[k,:length]}


@torch.no_grad()
def forward(net, data, mode, ids, embedding=False):
    net.eval()
    order = np.argsort(data.inputs[mode][2][ids],kind="stable")
    batches = []
    for k in range(0,len(ids),72):
        x = data.batch(mode,ids[order[k:k+72]])
        with autocast():
            if embedding:
                z=net.base_model(**x).last_hidden_state.float()
                mask=x["attention_mask"].unsqueeze(2)
                out = (z*mask).sum(1)/mask.sum(1)
            else:
                out=net(**x).logits
        batches.append(out.float().cpu().numpy())
    return np.concatenate(batches)[np.argsort(order)]


def fingerprint(net):
    return sha256(net.classifier.out_proj.weight.detach().float().cpu().numpy().tobytes()).hexdigest()


def fit(data,d,fold,arm,experiment):
    path = OUT/f"{fold}_{arm}.npz"
    if path.exists():
        with np.load(path) as old:
            assert old["experiment"] == experiment
        return
    started=time.monotonic()
    binary = arm=="origin"
    seed = SEED + fold * 31
    torch.manual_seed(seed)
    mode="text" if binary else "aspect"
    net=network(2 if binary else 3)
    head=fingerprint(net)
    opt=torch.optim.AdamW(net.parameters(),lr=LR,weight_decay=.01,fused=(DEVICE=="cuda"))
    ids=d["train"].copy()
    if arm=="repeat":
        ids[:,:,1]=ids[:,:,0]
    ids=ids.ravel()
    w=weight(arm if arm in ARMS else "equal",fold)
    target=(data.origin if binary else data.y)[ids]
    assert len(ids)==1200 and target.max()==(1 if binary else 2)
    assert np.allclose(np.bincount(target,weights=w), 1200/(int(target.max())+1))
    steps=EPOCHS*len(ids)//BS
    rng=np.random.default_rng(seed)
    loss_history=[]
    net.train()
    schedule=np.stack([rng.permutation(len(ids)) for _ in range(EPOCHS)])
    torch.manual_seed(seed+1000)
    for it,indices in enumerate(schedule.reshape(-1,BS)):
        x=data.batch(mode,ids[indices])
        labels=torch.tensor(target[indices],device=DEVICE)
        wt=torch.tensor(w[indices],device=DEVICE)
        opt.zero_grad(set_to_none=True)
        with autocast():
            pred=net(**x).logits
            loss = (wt*cross_entropy(pred.float(),labels,reduction="none")).mean()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
        opt.param_groups[0]["lr"]=LR*min((it+1)/8,(steps-it)/(steps-8.))
        opt.step()
        loss_history.append(loss.detach())
    del opt
    net.zero_grad(set_to_none=True)
    loss_history=torch.stack(loss_history).float().cpu().numpy()
    assert len(loss_history)==steps and np.isfinite(loss_history).all()
    scored=np.unique(np.concatenate([d[k].ravel() for k in ("matched","transfer","real")]))
    z=forward(net,data,mode,scored)
    assert np.isfinite(z).all() and not np.intersect1d(scored,ids).size
    temp=path.with_suffix(".tmp")
    with temp.open("wb") as fd:
        np.savez_compressed(fd,ids=scored,logits=z,loss=loss_history,head=head,seed=seed,
                            fold=fold,arm=arm,experiment=experiment,
                            order=sha256(schedule.tobytes()).hexdigest())
    temp.replace(path)
    print(f"fold={fold} {arm}: loss {loss_history[:10].mean():.3f} -> {loss_history[-10:].mean():.3f}, "
          f"{time.monotonic()-started:.1f}s",flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--features-only",action="store_true")
    parser.add_argument("--skip-features",action="store_true")
    args=parser.parse_args()
    print(DEVICE, torch.cuda.get_device_name(0) if DEVICE=="cuda" else "CPU",flush=True)
    OUT.mkdir(exist_ok=True)
    rows=read()
    designs=[make(rows,fold) for fold in range(FOLDS)]
    meta=dict(inputs=digest(),revision=REV,torch=str(torch.__version__),transformers=transformers.__version__,
              numpy=np.__version__,device=DEVICE,seed=SEED,bs=BS,epochs=EPOCHS,maxlen=LENGTH,lr=LR,
              num_rows=len(rows),code=[sha256((HERE/file).read_bytes()).hexdigest() for file in ("design.py","train.py")])
    exp=sha256(json.dumps(meta,sort_keys=True).encode()).hexdigest()
    info=OUT/"info.json"
    if info.exists() and (any(OUT.glob("*.npz")) or any(CACHE.glob("*.npy"))):
        assert json.loads(info.read_text())==meta, "Use a fresh output directory for a different protocol."
    else:
        info.write_text(json.dumps(meta,ensure_ascii=False,indent=2)+"\n")
    data=Inputs(rows)
    if not args.skip_features:
        CACHE.mkdir(exist_ok=True)
        cache=CACHE/f"{exp}.npy"
        if not cache.exists():
            started=time.monotonic()
            net=network(3)
            z=forward(net,data,"aspect",np.arange(len(rows)),embedding=True)
            assert np.isfinite(z).all()
            with cache.with_suffix(".tmp").open("wb") as fd:
                np.save(fd,z.astype("float16"))
            cache.with_suffix(".tmp").replace(cache)
            del net,z
            print(f"frozen features ready {time.monotonic()-started:.1f}s",flush=True)
    if args.features_only:
        return
    for fold,d in enumerate(designs):
        for arm in MODES:
            gc.collect()
            fit(data,d,fold,arm,exp)
    print("All runs completed.",flush=True)


if __name__=="__main__":
    main()
