"""Paired last-block experiment using cached, deterministic lower layers."""
from neural_compare import setup,choices,HEADER,HERE,CACHE,np,csv,f1_score
from neural_pilot import MODEL,REV
import torch
from torch import nn
from transformers import AutoModel
from copy import deepcopy

def select(task):
    y=task[3]
    batches={}
    for (f,p,k,r,name,n,mode),sub in choices(task):
        if r or n!=150 or mode!='single' or name not in ('random','sparse','sparse_low','sparse_high'):
            continue
        if name=='random' and k==20: continue
        batches.setdefault((k,name),[]).append(np.concatenate([sub[y[sub]==c][:25] for c in range(3)]))
    for key,parts in batches.items():
        if len(parts)==4:
            ids=np.concatenate(parts)
            assert len(np.unique(ids))==300 and np.all(np.bincount(y[ids])==100)
            yield key,ids

def main(repeat=False):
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
            for i in range(0,len(order),32):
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
    filename="neural_repeats.csv" if repeat else "neural_tune.csv"
    with (HERE/filename).open('w',newline='') as fp:
        w=csv.writer(fp)
        w.writerow(HEADER)
        for task in setup():
            f,ids,val,y,s,X=task
            batches=list(select(task))
            for rep in ((1,2) if repeat else (0,)):
                seed=42+f+100*rep
                base=score(ids,val,y,seed)
                print(f,rep,'base',base,flush=True)
                for (k,name),sub in batches:
                    if repeat and name not in ('random','sparse_low'): continue
                    result=score(np.r_[ids,sub],val,y,seed)
                    w.writerow([f,'all',k,rep,name,300,'single',base,result,result-base])
                    fp.flush()
                    print(f,k,name,result,flush=True)

if __name__=='__main__':
    import sys
    main('--repeat' in sys.argv)
