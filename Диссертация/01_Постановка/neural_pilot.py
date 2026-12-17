"""Frozen ruRoberta-large features and optional last-block fine-tuning."""
import os
os.environ['DISABLE_SAFETENSORS_CONVERSION']='1'
os.environ['OMP_NUM_THREADS']='2'
os.environ['OPENBLAS_NUM_THREADS']='1'
import json
from pathlib import Path
import numpy as np
from audit_selection import DATA, LABELS

HERE=Path(__file__).resolve().parent
MODEL='ai-forever/ruRoberta-large'
REV='5192d064ca6ac67c14c40e017ce41612e010f05f'
CACHE=Path('/tmp/cabsar_ruroberta_pilot')
def data():
    pools=[DATA/'train_no_test_overlap.jsonl',*sorted(DATA.glob('synthetic*aspect*.json'))]
    inputs,labels,groups,source=[],[],[],[]
    known=set()
    for i,p in enumerate(pools):
        for line in p.read_text().splitlines():
            obj=json.loads(line)
            t=' '.join((obj.get('text') or obj['context']['text']).split())
            if i and t.lower() in known: continue
            if not i: known.add(t.lower())
            inputs.append(f"Текст: {t}\nАспект: {obj['aspect']['text']}")
            groups.append(t.lower())
            source.append(i)
            y=obj['label']
            labels.append(LABELS.index(y) if isinstance(y,str) else y)
    return inputs,np.array(labels),np.array(groups),np.array(source)

def extract():
    import torch
    from transformers import AutoModel,AutoTokenizer
    CACHE.mkdir(exist_ok=True,mode=0o700)
    print(torch.cuda.get_device_name(),flush=True)
    tok=AutoTokenizer.from_pretrained(MODEL,revision=REV)
    model=AutoModel.from_pretrained(MODEL,revision=REV,add_pooling_layer=False).eval().to('cuda',dtype=torch.bfloat16)
    print(model.config._commit_hash,flush=True)
    inputs,y,g,s=data()
    seq=tok(inputs,truncation=True,max_length=128)['input_ids']
    length=np.array(list(map(len,seq)))
    np.save(CACHE/'length.npy',length)
    emb=np.zeros((len(seq),1024),np.float32)
    offset=np.r_[0,length.cumsum()]
    states=np.lib.format.open_memmap(CACHE/'hidden.npy',mode='w+',dtype='float16',shape=(int(offset[-1]),1024))
    def save_input(layer,args):
        hidden.append(args[0])
    model.encoder.layer[-1].register_forward_pre_hook(save_input)
    order=length.argsort()
    with torch.no_grad():
        for i in range(0,len(order),64):
            ids=order[i:i+64]
            batch=tok.pad({'input_ids':[seq[j] for j in ids]},return_tensors='pt').to('cuda')
            hidden=[]
            output=model(**batch).last_hidden_state.float()
            mask=batch.attention_mask.bool()
            emb[ids]=((output*mask.unsqueeze(-1)).sum(1)/mask.sum(1,keepdim=True)).cpu().numpy()
            values=hidden[0][mask].half().cpu().numpy()
            start=0
            for j in ids:
                states[offset[j]:offset[j+1]]=values[start:start+length[j]]
                start+=length[j]
            if i%3200==0: print(i,len(seq),flush=True)
    states.flush()
    np.save(CACHE/'emb.npy',emb)
    print('done',len(seq),flush=True)
if __name__=='__main__':
    extract()
