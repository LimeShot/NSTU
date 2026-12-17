"""Reproduce the 45 fixed prompts on OpenRouter. Offline unless --send is set."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import re
import sys
from collections import Counter

from generate import jobs, OUT
from neural_pilot import DATA

MODEL = "deepseek/deepseek-v4.1-flash-1017"
URL = "https://openrouter.ai/api/v1/"
TARGET = OUT / "local" / "deepseek"
LIMIT = .06
MAX_TOKENS = 900
RESERVE = .0012


def tasks():
    rows = []
    for t in jobs(transfer=True):
        prompt = t["prompt"]
        assert len(prompt.encode()) <= 3000
        assert not re.search(r"@|https?://|\d{7}", prompt)
        row = dict(t, method=t["method"].replace("transfer", "deepseek"),
                   prompt_sha256=sha256(prompt.encode()).hexdigest())
        row.pop("seed")
        rows.append(row)
    assert len(rows) == 90 and set(Counter(r["prompt_sha256"] for r in rows).values()) == {2}
    return rows


def path(t):
    return TARGET / "{block}_{method}_{row}.json".format(**t)


def valid(row):
    try:
        items = json.loads(row["answer"])["items"]
        return len(items) == 5 and all(isinstance(item[k], str) and item[k].strip()
                                       for item in items for k in ("text", "aspect"))
    except (TypeError, ValueError, KeyError):
        return False


def load(t):
    doc = json.loads(path(t).read_text())
    assert all(t[x] == doc[x] for x in t if x != "prompt")
    assert doc["requested"] == MODEL and valid(doc)
    return doc


def send(client, t):
    body = dict(model=MODEL, temperature=.8, max_tokens=MAX_TOKENS,
                reasoning={"enabled": False}, response_format={"type": "json_object"},
                provider={"max_price": {"prompt": .15, "completion": .60}},
                messages=[dict(role="user", content=t["prompt"])])
    try:
        r = client.post(URL+"chat/completions", json=body)
        if r.status_code != 200:
            return "http"+str(r.status_code)
        obj = r.json()
        answer = obj["choices"][0]["message"]["content"]
        doc = {k: v for k, v in t.items() if k != "prompt"}
        doc.update(requested=MODEL, model=obj["model"], provider=obj.get("provider"),
                   usage=obj["usage"], answer=answer, reason=obj["choices"][0].get("finish_reason"))
        with path(t).open("x", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False)
        if not valid(doc):
            return "format"
        if "cost" not in doc["usage"] or float(doc["usage"]["cost"]) > RESERVE:
            return "usage"
        return "ok"
    except Exception as exc:
        return type(exc).__name__


def cost(rows):
    return sum(float(json.loads(path(t).read_text())["usage"]["cost"]) for t in rows if path(t).exists())


def main():
    rows = tasks()
    done = [t for t in rows if path(t).exists()]
    pending = [t for t in rows if not path(t).exists()]
    print("ready", len(done), "pending", len(pending), "cost USD", round(cost(rows), 8), flush=True)
    if done:
        records = [load(t) for t in done]
        print(Counter((r["model"], r["provider"]) for r in records))
    if not pending or "--send" not in sys.argv:
        return
    import httpx
    from dotenv import dotenv_values
    TARGET.parent.mkdir(mode=0o700, exist_ok=True)
    TARGET.mkdir(mode=0o700, exist_ok=True)
    key = dotenv_values(DATA.parent/"synthetic_data/generating/.env", interpolate=False)["OPENROUTER_API_KEY"]
    with httpx.Client(headers={"Authorization": "Bearer "+key}, timeout=90, follow_redirects=False) as client:
        catalog = client.get(URL+"models").raise_for_status().json()["data"]
        pricing = next(m["pricing"] for m in catalog if m["id"] == MODEL)
        if float(pricing["prompt"]) > 1.5e-7 or float(pricing["completion"]) > 6e-7:
            raise RuntimeError("Changed model price")
        available = client.get(URL+"credits").raise_for_status().json()["data"]
        if available["total_credits"] - available["total_usage"] < LIMIT:
            raise RuntimeError("Insufficient credit for the pilot limit")
        with ThreadPoolExecutor(6) as pool:
            while pending:
                n = min(len(pending), 6 if done else 1, int((LIMIT-cost(rows))/RESERVE))
                if n <= 0:
                    raise RuntimeError("Budget limit")
                batch, pending = pending[:n], pending[n:]
                outcomes = Counter(pool.map(lambda t: send(client, t), batch))
                print(len(rows)-len(pending), outcomes, "USD", round(cost(rows), 8), flush=True)
                if outcomes["ok"] != n:
                    raise RuntimeError("Stopped after incomplete batch")
                done.extend(batch)


if __name__ == "__main__":
    main()
