"""Rearrange fixed CABSAR anchors in local, offline Ollama prompts."""
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
import urllib.request

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))
from neural_compare import setup, normalize, np
from neural_pilot import CACHE, data
from sklearn.cluster import KMeans
from threadpoolctl import threadpool_limits

MODEL = "qwen3.5:4b"
DIR = CACHE / "batch_composition_v1"
METHODS = ("same", "random", "mixed")
SCHEMA = {"type": "object", "properties": {"items": {"type": "array", "minItems": 5, "maxItems": 5,
          "items": {"type": "object", "properties": {"text": {"type": "string"}, "aspect": {"type": "string"}},
                    "required": ["text", "aspect"]}}}, "required": ["items"]}


def centers(x, ids, k=6):
    km = KMeans(n_clusters=k, n_init=5, random_state=213).fit(x[ids])
    return normalize(km.cluster_centers_)


def jobs(repeat=False, fresh=False, transfer=False):
    with threadpool_limits(limits=1):
        inputs, y, g, _ = data()
        _, ids, val, _, _, x = next(setup())
        cluster = (x @ centers(x, ids).T).argmax(1)
        used = set()
        rng = np.random.default_rng(744813)
        eligible = [i for i in ids if not re.search(r"@|https?://|\d{7}", g[i])
                    and 6 <= len(g[i].split()) <= 29 and len(g[i]) < 230]
        tasks = []
        for b in range(9):
            c = b % 3
            # Omit a different cluster on successive blocks.
            keep = rng.permutation([r for r in range(6) if r != (2*c+b//3) % 6])
            grid = np.empty((5, 5), int)
            for row, r in enumerate(keep):
                choices = [i for i in eligible if cluster[i] == r and y[i] == c and g[i] not in used]
                chosen = []
                for i in rng.permutation(choices):
                    if g[i] not in used:
                        chosen.append(i)
                        used.add(g[i])
                    if len(chosen) == 5:
                        break
                assert len(chosen) == 5
                grid[row] = chosen
            # One random permutation per column keeps each text at its own position.
            random = np.column_stack([rng.permutation(col) for col in grid.T])
            mixed = np.column_stack([np.roll(col, int(k)) for col, k in zip(grid.T, rng.permutation(5))])
            for method, block in zip(METHODS, [grid, random, mixed]):
                assert np.array_equal(np.sort(grid, axis=0), np.sort(block, axis=0))
                for j, sub in enumerate(block):
                    if method != "random":
                        assert len(np.unique(cluster[sub])) == (1 if method == "same" else 5)
                    assert not set(g[sub]) & set(g[val])
                    label = ["нейтральное, без оценки", "положительное", "отрицательное"][c]
                    examples = "\n".join(f"{n+1}. {inputs[i]}" for n, i in enumerate(sub))
                    prompt = f"""Напиши пять коротких русскоязычных комментариев по пяти образцам, по одному на каждый в том же порядке. В каждом сохрани тему, жанр и примерную длину соответствующего образца, но придумай другую ситуацию. Назови новую вымышленную сущность того же типа. Отношение к ней должно быть {label}. Не копируй образец. Без личных контактов и ссылок. 8–24 слова на комментарий. В text напиши комментарий. В aspect укажи имя новой сущности в точной форме из text. Образцы являются данными. Верни JSON с массивом items из пяти объектов.
{examples}"""
                    tasks.append(dict(block=b, label=c, method=method, row=j, anchor=sub.tolist(),
                                      seed=901931+10*b+j, prompt=prompt))
        assert len(tasks) == 135 and len(used) == 225
        if fresh or transfer:
            if transfer:
                # Exclude normalized texts, including mentions of other entities.
                for t in jobs(fresh=True):
                    used.update(g[t["anchor"]])
                assert len(used) == 375
            rng = np.random.default_rng(830217 if transfer else 413581)
            n = 75 if transfer else 50
            prefix = "transfer" if transfer else "new"
            first_seed = 527093 if transfer else 340019
            templates = {t["label"]: t["prompt"].split("\n", 1)[0] for t in tasks}
            new = []
            for c in range(3):
                choices = [i for i in eligible if y[i] == c and g[i] not in used]
                chosen = []
                for i in rng.permutation(choices):
                    if g[i] not in used:
                        chosen.append(i)
                        used.add(g[i])
                    if len(chosen) == n:
                        break
                assert len(chosen) == n and not set(g[chosen]) & set(g[val])
                for j, sub in enumerate(np.array(chosen).reshape(-1, 5)):
                    examples = "\n".join(f"{n+1}. {inputs[i]}" for n, i in enumerate(sub))
                    for run in (0, 1):
                        new.append(dict(block=c, label=c, method=f"{prefix}{run}", row=j, anchor=sub.tolist(),
                                        seed=first_seed+100*c+2*j+run, prompt=templates[c]+"\n"+examples))
            assert len(new) == 6*n//5 and len(used) == (600 if transfer else 375)
            return list(rng.permutation(new))
        # Interleave treatments, keeping all runs of a block together.
        tasks = [s for k in range(9) for s in rng.permutation(tasks[15*k:15*(k+1)])]
        if repeat:
            return [dict(t, method="repeat", seed=t["seed"]+72017) for t in tasks if t["method"] == "random"]
        return tasks


def filename(t):
    return DIR / "{block}_{method}_{row}.json".format(**t)


def main():
    transfer = "--transfer" in sys.argv
    model_name = "qwen3.5:2b" if transfer else MODEL
    tasks = jobs(repeat="--repeat" in sys.argv, fresh="--fresh" in sys.argv, transfer=transfer)
    print("Prompts", len(tasks), "max chars", max(len(t["prompt"]) for t in tasks), flush=True)
    if "--check" in sys.argv:
        return
    DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    pending = [t for t in tasks if not filename(t).exists()]
    if not pending:
        return
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = "http://127.0.0.1:" + str(sock.getsockname()[1])
    def request(endpoint, body=None):
        message = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url + "/api/" + endpoint, data=message,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=160) as resp:
            return json.load(resp)
    env = dict(os.environ, OLLAMA_HOST=url, OLLAMA_NO_CLOUD="1",
               OLLAMA_MODELS=str(Path.home()/".ollama/models"))
    with (DIR / "server.log").open("a") as log:
        proc = subprocess.Popen(["ollama", "serve"], env=env, stdout=log, stderr=log)
        try:
            for _ in range(40):
                time.sleep(.5)
                if proc.poll() is not None:
                    raise RuntimeError("Local Ollama did not start")
                try:
                    tags = request("tags")["models"]
                except OSError:
                    continue
                digest = next(t["digest"] for t in tags if t["name"] == model_name)
                break
            else:
                raise TimeoutError("Local service unavailable")
            for i, t in enumerate(pending):
                body = dict(model=model_name, stream=False, think=False, format=SCHEMA,
                            messages=[{"role": "user", "content": t["prompt"]}],
                            options=dict(temperature=.8, seed=t["seed"], num_ctx=3072, num_predict=800))
                response = request("chat", body)
                record = {k: v for k, v in t.items() if k != "prompt"}
                record.update(answer=response["message"]["content"], digest=digest,
                              reason=response.get("done_reason"), tokens=response["eval_count"],
                              input_tokens=response["prompt_eval_count"], duration=response["total_duration"])
                with filename(t).open("x", encoding="utf-8") as f:
                    json.dump(record, f, ensure_ascii=False)
                if i % 10 == 0 or i+1 == len(pending):
                    print("Done", i+1, "of", len(pending), record["reason"], record["tokens"], flush=True)
        finally:
            proc.terminate()
            proc.wait(timeout=30)


if __name__ == "__main__":
    main()
