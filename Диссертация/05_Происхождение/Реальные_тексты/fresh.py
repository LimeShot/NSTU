"""An extra generation control. Only hand-written templates leave the machine."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import hashlib

HERE = Path(__file__).resolve().parent
OUT = HERE / "fresh"
MODEL = "deepseek/deepseek-v4.1-flash-1017"
API = "https://openrouter.ai/api/v1/"
LIMIT = .06
RESERVE = .00135
TOPICS = ["спорт, матчи, спортивная журналистика", "театр, концерты, кино и фестивали",
          "городские события, транспорт, выставки", "книги, культура и издательства",
          "путешествия, туристические маршруты, гостиницы", "обучение, библиотеки, музеи",
          "техника, сайты, связь и сервисы", "магазины, доставка, кафе"]
STYLES = ["заметка местного новостного издания", "короткая живая реплика в соцсети",
          "запись в личном блоге от первого лица"]
LABELS = ["нейтральное, сообщи факт без похвалы и критики",
          "положительное, передай похвалу или одобрение конкретным наблюдением",
          "отрицательное, передай недовольство или критику конкретным наблюдением"]


def prompts():
    for k, topic in enumerate(TOPICS):
        for j, style in enumerate(STYLES):
            for y, label in enumerate(LABELS):
                prompt = (f"Создай 12 разных русскоязычных сообщений по 8–23 слова. Тема — {topic}. "
                          f"Жанр — {style}. В каждом сообщении укажи ровно одно вымышленное имя "
                          f"человека или название организации. Чередуй людей и организации. "
                          f"Отношение автора к этой сущности {label}. Оценка относится именно к ней. "
                          "Варьируй синтаксис и позицию имени. Не упоминай реальные контакты. "
                          'Верни только JSON вида {"items":[{"text":"текст сообщения","aspect":"имя"}]}. '
                          "В aspect скопируй точную непрерывную подстроку из text, сохрани падеж и регистр.")
                assert len(prompt.encode()) < 2200
                yield dict(id=f"{k}_{j}_{y}",topic=k,genre=j,y=y,prompt=prompt)


def path(task):
    return OUT / (task["id"]+".json")


def load(task):
    r = json.loads(path(task).read_text())
    assert r["request"] == task and r["model"] == MODEL
    return r


def parse(r):
    try:
        items = json.loads(r["answer"])["items"]
        return [v for v in items if all(isinstance(v[q],str) and v[q].strip() for q in ("text","aspect"))]
    except (ValueError, KeyError, TypeError):
        return []


def summary(jobs):
    saved = [load(t) for t in jobs if path(t).exists()]
    cost = sum(float(r["usage"]["cost"]) for r in saved)
    counts = [sum(len(parse(r)) for r in saved if r["request"]["y"]==c) for c in range(3)]
    print(len(saved), "requests,", counts, "messages, USD", round(cost,9), flush=True)
    return cost


def send(client, task):
    body = dict(model=MODEL,temperature=.8,max_tokens=1080,reasoning={"enabled":False},
                provider={"max_price":{"prompt":.15,"completion":.60}},
                response_format={"type":"json_object"},messages=[dict(role="user",content=task["prompt"])])
    resp = client.post(API+"chat/completions",json=body)
    resp.raise_for_status()
    obj = resp.json()
    record = dict(model=MODEL,actual=obj["model"],request=task,usage=obj["usage"],
                  provider=obj.get("provider"),answer=obj["choices"][0]["message"]["content"],
                  finish=obj["choices"][0]["finish_reason"])
    with path(task).open("x", encoding="utf-8") as f:
        json.dump(record,f,ensure_ascii=False)
    assert float(record["usage"]["cost"]) <= RESERVE
    return len(parse(record))


def main():
    all_jobs = list(prompts())
    cost = summary(all_jobs)
    todo = [t for t in all_jobs if not path(t).exists()]
    if not todo or "--send" not in sys.argv:
        return
    import httpx
    from dotenv import dotenv_values
    OUT.mkdir(exist_ok=True)
    key = dotenv_values(HERE.parents[2]/"Paper/synthetic_data/generating/.env",
                        interpolate=False)["OPENROUTER_API_KEY"]
    with httpx.Client(headers={"Authorization":"Bearer "+key},timeout=90,follow_redirects=False) as client:
        catalog = client.get(API+"models").raise_for_status().json()["data"]
        prices = next(m["pricing"] for m in catalog if m["id"]==MODEL)
        assert float(prices["prompt"]) <= 1.5e-7 and float(prices["completion"]) <= 6e-7
        assert all(float(prices.get(k) or 0) <= 0 for k in ("request","internal_reasoning"))
        with ThreadPoolExecutor(5) as pool:
            while todo:
                size = min(5 if cost else 1, len(todo), int((LIMIT-cost)/RESERVE))
                if not size:
                    print("Spending limit reached")
                    break
                take, todo = todo[:size], todo[size:]
                n = list(pool.map(lambda task:send(client, task),take))
                cost = summary(all_jobs)
                if sum(n) == 0:
                    raise RuntimeError("Empty responses")


if __name__=="__main__":
    main()
