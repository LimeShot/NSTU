"""Проверка 24 сохранённых ответов и построение выборки. Без обращений к API."""
from collections import Counter
import csv
from decimal import Decimal
import json
import random

import numpy as np
from sklearn.preprocessing import normalize
from sample import HERE, original, vectors, encode
from pilot import load, parse, jobs, FORMS, LIMIT
from compare import key_text, tokens, lex, geometry, save

NAMES = ("neutral", "positive", "negative")
MODES = ("base", "form")


def collect():
    sample = json.loads((HERE / "train_sample.json").read_text())["sample"]
    anchors = {a["anchor"]:a for a in sample}
    rows, texts, labels, ids = original()
    real = {key_text(t) for t in texts}
    items, log = [], []
    for m, _ in jobs():
        response = load(m)
        assert response["finish"] == "stop"
        log.append({k: response["usage"][k] for k in ("cost","prompt_tokens","completion_tokens")})
        for i, a in enumerate(parse(response)):
            anchor = m["anchors"][i]
            ref = anchors[anchor]
            t = " ".join(a["text"].split())
            aspect = " ".join(a["aspect"].split())
            mode = m["mode"]
            label = m["label"]
            form = FORMS[bool(label)][m["forms"][i]] if mode == "form" else ""
            items.append(dict(pair=5*m["group"]+i+1, mode=mode, anchor=anchor, source=ref["source"],
                              ner_requested=ref["ner"], sparse_anchor=ref["sparse"], y=label,
                              label=NAMES[label], label_source="prompt", form=form, text=t, aspect=aspect,
                              exact=aspect in t, masked=bool(tokens(t,aspect)),
                              words=len(t.split()), copy_train=key_text(t) in real,
                              same_name=key_text(rows[anchor]["aspect"]["text"])==key_text(aspect),
                              model=response["model"],provider=response.get("provider"), job=m["job"]))
    items.sort(key=lambda r:(r["pair"],r["mode"]))
    assert len(items) == 120
    assert len(set((a["mode"], a["anchor"]) for a in items)) == 120
    assert all(a["pair"] == b["pair"] and a["anchor"] == b["anchor"] and a["y"] == b["y"]
               for a, b in zip(items[::2], items[1::2]))
    total = sum(Decimal(str(u["cost"])) for u in log)
    assert total < LIMIT
    usage = dict(requests=len(log), model=items[0]["model"], providers=dict(Counter(r["provider"] for r in items)),
                 input_tokens=sum(u["prompt_tokens"] for u in log),
                 output_tokens=sum(u["completion_tokens"] for u in log), cost_usd=str(total))
    print(usage, flush=True)
    order = list(range(1,121))
    random.Random(5431936).shuffle(order)
    for i, row in zip(order, items):
        row["sample_id"] = f"T{i:03}"
    # Do not overwrite any user annotations on reruns.
    blind = HERE / "Проверка_меток.csv"
    selected = sorted(items,key=lambda r:r["sample_id"])
    if not blind.exists():
        with blind.open("x", encoding="utf-8-sig", newline="") as out:
            w = csv.writer(out,delimiter=";")
            w.writerow(["Код","Текст","Цель","Оценка","Комментарий"])
            for row in selected:
                w.writerow([row["sample_id"],row["text"],row["aspect"],"",""])
    else:
        with blind.open(encoding="utf-8-sig",newline="") as f:
            before=list(csv.reader(f,delimiter=";"))[1:]
        assert {tuple(r[:3]) for r in before} == {(r["sample_id"],r["text"],r["aspect"]) for r in items}
    return items, usage


def equal_length(items):
    pairs = []
    for a,b in zip(items[::2],items[1::2]):
        x, y = [tokens(r["text"],r["aspect"]) for r in (a,b)]
        if min(len(x), len(y)) >= 3:
            pairs.append((x,y))
    rng = random.Random(151226)
    stats = []
    for _ in range(500):
        sample = {"base":[], "form":[]}
        for pair in pairs:
            k = min(map(len,pair))
            for mode, seq in zip(MODES,pair):
                start = rng.randrange(1+len(seq)-k)
                sample[mode].append(seq[start:start+k])
        stats.append([lex(sample[m]) for m in MODES])
    assert stats[0][0]["words"] == stats[0][1]["words"]
    return {m:{k:float(np.mean([s[i][k] for s in stats])) for k in stats[0][0]} for i,m in enumerate(MODES)}


def evaluate():
    items, usage = collect()
    matched = equal_length(items)
    ids, y, ref, center, density = vectors()
    z = normalize(encode([f"Текст: {r['text']}\nАспект: {r['aspect']}" for r in items]) - center)
    sim = z @ ref.T
    nearest = np.argsort(-sim, axis=1)[:,:10]
    threshold = np.median(density)
    a = density < threshold
    raw, texts, _, _ = original()
    for i, row in enumerate(items):
        anchor = np.flatnonzero(ids == row["anchor"]).item()
        assert bool(a[anchor]) == row["sparse_anchor"]
        source_tokens = tokens(texts[row["anchor"]])
        answer_tokens = tokens(row["text"])
        def chunks(t, k):
            return {tuple(t[j:j+k]) for j in range(len(t)-k+1)}
        common = next((k for k in range(min(len(source_tokens),len(answer_tokens)),0,-1)
                       if chunks(source_tokens,k) & chunks(answer_tokens,k)),0)
        row["overlap_n"] = common
        row["screen"] = bool(row["masked"] and not row["copy_train"] and not row["same_name"]
                             and 8<=row["words"]<=30 and common < 5)
        row.update(sim_anchor=float(sim[i,anchor]), threshold_anchor=float(density[anchor]),
                   own=bool(sim[i,anchor] >= density[anchor]), anchor_in_ten=bool(anchor in nearest[i]),
                   s10=float(sim[i,nearest[i,-1]]), sparse=bool(sim[i,nearest[i,-1]] < threshold))
    summary = {"usage":usage, "unique":len({key_text(r["text"]) for r in items}),"A":int(a.sum())}
    passing = {x["pair"] for x,b in zip(items[::2],items[1::2]) if x["screen"] and b["screen"]}
    summary["paired_screen_n"] = len(passing)
    stats = []
    for mode in MODES:
        idx = [i for i,r in enumerate(items) if r["mode"]==mode]
        group = [items[i] for i in idx]
        labs = np.array([r["y"] for r in group])
        assert np.all(np.bincount(labs)==20)
        prop = geometry(ref,y,z[idx],labs)
        cnt = {k:sum(r[k] for r in group) for k in
               ("exact","masked","copy_train","same_name","own","anchor_in_ten","sparse")}
        cnt["length_ok"] = sum(8<=r["words"]<=30 for r in group)
        cnt["overlap5"] = sum(r["overlap_n"]>=5 for r in group)
        cnt["screen"] = sum(r["screen"] for r in group)
        cnt["own_paired_screen"] = sum(r["own"] for r in group if r["pair"] in passing)
        cnt["sparse_paired_screen"] = sum(r["sparse"] for r in group if r["pair"] in passing)
        sub = [i for i in idx if items[i]["pair"] in passing]
        cov = geometry(ref, y, z[sub], np.array([items[i]["y"] for i in sub]))
        cnt["requested_paired_screen"] = round(cov["coverage_requested_pct"]*a.sum()/100)
        cnt["mean_words"] = float(np.mean([r["words"] for r in group]))
        cnt["own_sparse"] = sum(r["own"] and r["sparse_anchor"] for r in group)
        cnt["covered_any"] = round(prop["coverage_any_pct"]*a.sum()/100)
        cnt["covered_requested"] = round(prop["coverage_requested_pct"]*a.sum()/100)
        summary[mode] = {**cnt, **prop, "balanced_lex":matched[mode]}
        for label in range(3):
            part = [r for r in group if r["y"]==label]
            stats.append({"mode":mode,"label":label,"n":len(part),
                          **{k:sum(r[k] for r in part) for k in ("exact","own","anchor_in_ten","sparse")}})
    save("by_class.csv",stats)
    save("details.csv",items)
    with (HERE/"Синтетика_120.jsonl").open("w",encoding="utf-8") as file:
        for r in items:
            out = {k:r[k] for k in ("sample_id","pair","anchor","mode","source","label","label_source",
                                    "form","text","model","job","sparse_anchor","sparse","own")}
            out["aspect"] = {"text":r["aspect"],"ner":r["ner_requested"]}
            out.update(status="unverified", synthetic=True, ner_source="prompt",
                       overlap_n=r["overlap_n"], passes_screen=r["screen"], matched_screen=r["pair"] in passing)
            print(json.dumps(out,ensure_ascii=False),file=file)
    with (HERE/"Пары.csv").open("w",newline="",encoding="utf-8-sig") as file:
        w=csv.writer(file,delimiter=";")
        w.writerow(["Пара","Строка CABSAR с нуля","Жанр","Заданная метка","Разреженный образец","Исходный текст","Исходная цель",
                    "Текст А","Цель А","Попадание А","Общие слова подряд А","Приём Б","Текст Б","Цель Б","Попадание Б","Общие слова подряд Б","Проверки прошли оба"])
        for x,b in zip(items[::2],items[1::2]):
            w.writerow([x["pair"],x["anchor"],x["source"],x["label"],int(x["sparse_anchor"]),
                        texts[x["anchor"]],raw[x["anchor"]]["aspect"]["text"],
                        x["text"],x["aspect"],int(x["own"]),x["overlap_n"],
                        b["form"],b["text"],b["aspect"],int(b["own"]),b["overlap_n"],int(x["pair"] in passing)])
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    (HERE/"metrics.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n")


if __name__ == "__main__":
    evaluate()
