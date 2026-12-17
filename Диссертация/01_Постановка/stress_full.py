"""Full-network sanity check. No validation-based stopping or checkpoint selection."""
import os
os.environ['HF_HUB_OFFLINE']='1'
from stress_gpu import variants,setup,OUT
from neural_pilot import data,MODEL,REV,np
from transformers import AutoModelForSequenceClassification,AutoTokenizer
from sklearn.metrics import f1_score
import csv,time,torch
steps=168
tok=AutoTokenizer.from_pretrained(MODEL,revision=REV)
texts,y,groups,s=data()
seq=tok(texts,max_length=128,truncation=True)['input_ids']
length=np.array(list(map(len,seq)))
tokens=torch.zeros((len(seq),128),dtype=torch.long)
for j,row in enumerate(seq): tokens[j,:len(row)]=torch.tensor(row)
tokens=tokens.cuda()
target=torch.tensor(y,device='cuda')
def batch(idx):
    t=tokens[torch.tensor(idx,device='cuda'),:int(length[idx].max())]
    return dict(input_ids=t,attention_mask=t.ne(tok.pad_token_id).long())
def train(ids,val,seed):
    torch.manual_seed(seed)
    net=AutoModelForSequenceClassification.from_pretrained(MODEL,revision=REV,num_labels=3,pad_token_id=tok.pad_token_id).cuda().train()
    opt=torch.optim.AdamW(net.parameters(),lr=2e-5,weight_decay=.01,fused=True)
    rng=np.random.default_rng(seed)
    for epoch in range(3):
        q=rng.permutation(ids)
        if len(q)<1792: q=np.r_[q,rng.permutation(ids)[:1792-len(q)]]
        chunks=q[:1792].reshape(-1,128)
        batches=np.concatenate([row[np.argsort(length[row])] for row in chunks]).reshape(-1,32)
        for t,idx in enumerate(rng.permutation(batches)):
            step=epoch*56+t
            opt.param_groups[0]['lr']=2e-5*min((step+1)/10,(steps-step)/(steps-10))
            opt.zero_grad(set_to_none=True)
            with torch.autocast('cuda',dtype=torch.bfloat16):
                loss=net(**batch(idx),labels=target[torch.tensor(idx,device='cuda')]).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
            opt.step()
    net.eval()
    with torch.no_grad(),torch.autocast('cuda',dtype=torch.bfloat16):
        logits=torch.cat([net(**batch(val[j:j+32])).logits for j in range(0,len(val),32)])
        assert torch.isfinite(logits).all()
        return logits.argmax(1).cpu().numpy()
with (OUT/'full.csv').open('w',newline='') as fp:
    w=csv.writer(fp)
    w.writerow(['fold','arm','f1','seconds'])
    for task in setup():
        f,ids,val,y,s,X=task
        sets=dict(variants(task,0))
        for arm in ['base','random','sparse_low','sparse']:
            start=time.time()
            pred=train(ids if arm=='base' else np.r_[ids,sets[arm]],val,871+f)
            result=100*f1_score(y[val],pred,average='macro')
            np.savez(OUT/f'full_{f}_{arm}.npz',idx=val,pred=pred,y=y[val])
            w.writerow([f,arm,result,time.time()-start])
            fp.flush()
            print(f,arm,result,time.time()-start,flush=True)
