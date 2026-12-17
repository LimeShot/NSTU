"""Small paired pilot, billed only with --send. Reuses V4 responses."""
import router_pilot as r
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import sys
ROOT=r.OUT.parent/'Поиск'
MODELS={'v4':r.MODEL,'v41':'deepseek/deepseek-v4.1-flash','v41_1017':'deepseek/deepseek-v4.1-flash-1017'}
def tasks():
    todo=[j for j in r.jobs() if j['fold']<3 and j['arm'] in r.ARMS[:4] and j['j']%10==0]
    assert len(todo)==36
    for j in todo:
        old=r.json.loads((r.OUT/'deepseek'/r.path(j).name).read_text())
        assert old['anchors']==j['anchors'] and r.valid(old)
    return todo
if __name__=='__main__':
    todo=tasks()
    if '--send' not in sys.argv:
        print(len(todo),'matched prompts per model')
        sys.exit()
    key=r.dotenv_values(r.DATA.parent/'synthetic_data/generating/.env',interpolate=False)['OPENROUTER_API_KEY']
    with r.httpx.Client(headers={'Authorization':'Bearer '+key},timeout=90) as client:
        prices={x['id']:x['pricing'] for x in client.get(r.URL+'models').raise_for_status().json()['data']}
        credit=client.get(r.URL+'credits').raise_for_status().json()['data']
        assert credit['total_credits']-credit['total_usage']>.25
        for tag,model in list(MODELS.items())[1:]:
            r.MODEL=model
            r.DIR=ROOT/tag
            r.DIR.mkdir(exist_ok=True)
            assert float(prices[model]['prompt'])<=1.6e-7 and float(prices[model]['completion'])<=6.1e-7
            pending=[j for j in todo if not r.path(j).exists()]
            with ThreadPoolExecutor(5) as executor:
                for i in range(0,len(pending),12):
                    res=list(executor.map(lambda j:r.send(client,j),pending[i:i+12]))
                    print(tag,i,Counter(k for k,c in res),sum(c for k,c in res),flush=True)
                    if sum(k=='ok' for k,c in res)<len(res)*.75: break
