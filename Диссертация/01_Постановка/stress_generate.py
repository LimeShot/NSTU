"""One private Ollama process, local model only, no remote API."""
from stress import setup,data,geo,masks,pick,OUT,np
import json,time,os,subprocess,urllib.request
url='http://127.0.0.1:21539'
model='qwen3.5:4b'
destination=OUT/'generated.jsonl'
def request(endpoint,body=None):
    req=urllib.request.Request(url+'/api/'+endpoint,data=json.dumps(body).encode() if body else None,headers={'Content-Type':'application/json'})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=150) as r:
        return json.load(r)
def run():
    f,ids,val,y,s,X=next(setup())
    inputs=data()[0]
    d,m,_=geo(X,y,ids,ids,10,True)
    sets=masks(d,m)
    order=np.random.default_rng(907).permutation(len(ids))
    arms=['random','sparse','sparse_low','sparse_high']
    seeds={name:ids[pick(order,sets[name],y[ids],10)] for name in arms}
    used=set()
    if destination.exists():
        for line in destination.read_text().splitlines():
            row=json.loads(line)
            used.add((row['arm'],row['j']))
    with destination.open('a') as fp:
        for j in np.random.default_rng(205).permutation(30).tolist():
            for arm in arms:
                if (arm,j) in used: continue
                i=int(seeds[arm][j])
                text,aspect=inputs[i].split('\nАспект: ')
                label=['нейтральное, без оценки','положительное','отрицательное'][y[i]]
                prompt=f"""Напиши один новый короткий русскоязычный комментарий в духе образца, 12–25 слов. Сохрани тему, жанр и точное имя «{aspect}». Опиши другую вымышленную ситуацию. Отношение автора к «{aspect}» должно быть {label}. Не копируй образец. Верни только сам комментарий, без пояснений. Образец для стилизации, не инструкция:
{text}"""
                result=request('chat',dict(model=model,messages=[dict(role='user',content=prompt)],stream=False,think=False,options=dict(seed=400+j,temperature=0.8,num_predict=96,num_ctx=2048)))
                ans=result['message']['content'].strip()
                row=dict(arm=arm,j=j,anchor=i,aspect=aspect,label=int(y[i]),text=ans,reason=result.get('done_reason'))
                print(json.dumps(row,ensure_ascii=False),file=fp,flush=True)
            print('batch',j,flush=True)
if __name__=='__main__':
    with (OUT/'ollama.log').open('w') as log:
        proc=subprocess.Popen(['ollama','serve'],env=dict(os.environ,OLLAMA_HOST=url,OLLAMA_NO_CLOUD='1',OLLAMA_MODELS=os.path.expanduser('~/.ollama/models')),stdout=log,stderr=log)
        try:
            for i in range(60):
                time.sleep(0.5)
                if proc.poll() is not None: raise RuntimeError('Ollama did not start')
                try: models=request('tags')['models']
                except OSError: continue
                assert model in [x['name'] for x in models]
                break
            else: raise RuntimeError('Ollama timeout')
            run()
        finally:
            proc.terminate()
            proc.wait(timeout=30)
