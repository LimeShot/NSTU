"""Paired last-block experiment using cached, deterministic lower layers."""
from neural_compare import setup,choices,HEADER,HERE,CACHE,np,csv,f1_score
from neural_pilot import MODEL,REV
import torch
from torch import nn
from transformers import AutoModel
from copy import deepcopy

from stress import geo,masks,pick,OUT

def variants(task,r):
    f,ids,val,y,s,X=task
    selections={}
    for p in range(1,5):
        pool=np.flatnonzero(s==p)
        z=y[pool]
        d,m,_=geo(X,y,ids,pool,10)
        sets=masks(d,m)
        order=np.random.default_rng(9070+100*f+10*p+r).permutation(len(pool))
        initial=pick(order,sets['sparse_low'],z,25)
        for name in ['random','sparse','sparse_low','sparse_high']:
            first=pick(order,sets[name],z,25)
            selections.setdefault(name,[]).append(pool[first])
            extra=pick(order,sets[name],z,12+int(p<=2),initial)
            selections.setdefault('extra_'+name,[]).append(pool[extra])
    parts={name:np.concatenate(seq) for name,seq in selections.items()}
    for name,sub in parts.items():
        if name.startswith('extra_'): sub=np.r_[parts['sparse_low'],sub]
        assert len(np.unique(sub))==len(sub) and (np.bincount(y[sub])==len(sub)//3).all()
        yield name,sub

def main():
    device='cuda'
    print(torch.cuda.get_device_name(),flush=True)
    model=AutoModel.from_pretrained(MODEL,revision=REV,local_files_only=True,add_pooling_layer=False)
    initial=model.encoder.layer[-1]
    del model
    lengths=np.load(CACHE/'length.npy')
    offsets=torch.tensor(np.r_[0,lengths.cumsum()],device=device)
    hidden=torch.from_numpy(np.load(CACHE/'hidden.npy',mmap_mode='c')).to(device,dtype=torch.bfloat16)
    def score(train,val,y,seed):
        torch.manual_seed(seed)
        block=deepcopy(initial).to(device).train()
        head=nn.Sequential(nn.LayerNorm(1024),nn.Dropout(0.1),nn.Linear(1024,3)).to(device)
        opt=torch.optim.AdamW([dict(params=block.parameters(),lr=3e-5),dict(params=head.parameters(),lr=4e-4)],fused=True)
        rng=np.random.default_rng(seed)
        target=torch.tensor(y,device=device)
        def logits(sub):
            idx=torch.tensor(sub,device=device)
            pos=torch.arange(int(lengths[sub].max()),device=device)[None,:]
            mask=pos<(offsets[idx+1]-offsets[idx])[:,None]
            x=hidden[(offsets[idx,None]+pos).masked_fill(~mask,0)]
            attn=(~mask[:,None,None,:]).to(x.dtype)*-10000.
            with torch.autocast('cuda',dtype=torch.bfloat16):
                last=block(x,attention_mask=attn)
                pooled=(last.float()*mask[:,:,None]).sum(1)/mask.sum(1,keepdim=True)
                return head(pooled).float(),target[idx]
        for epoch in range(4):
            order=rng.permutation(train)
            if len(order)<1792: order=np.r_[order,rng.permutation(train)[:1792-len(order)]]
            for i in range(0,1792,32):
                opt.zero_grad(set_to_none=True)
                scores,labels=logits(order[i:i+32])
                loss=nn.functional.cross_entropy(scores,labels)
                loss.backward()
                nn.utils.clip_grad_norm_(list(block.parameters())+list(head.parameters()),1.)
                opt.step()
        block.eval()
        head.eval()
        with torch.no_grad():
            pred=torch.cat([logits(val[i:i+64])[0] for i in range(0,len(val),64)])
            assert torch.isfinite(pred).all()
            return 100*f1_score(y[val],pred.argmax(1).cpu().numpy(),average='macro')
    with (OUT/'gpu.csv').open('w',newline='') as fp:
        w=csv.writer(fp)
        w.writerow(['fold','rep','name','n','base','f1'])
        for task in setup():
            f,ids,val,y,s,X=task
            for r in range(2):
                seed=1211+100*f+r
                base=score(ids,val,y,seed)
                for name,sub in variants(task,r):
                    result=score(np.r_[ids,sub],val,y,seed)
                    w.writerow([f,r,name,len(sub),base,result])
                    fp.flush()
                print(f,r,base,flush=True)
if __name__=='__main__': main()
