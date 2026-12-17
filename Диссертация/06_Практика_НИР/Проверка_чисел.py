"""Пересчёт характеристик CABSAR из § 2.2 и проверка разбиений из § 2.7 без синтетических данных."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

PAPER = Path(__file__).resolve().parents[2] / "Paper"
sys.path.insert(0, str(PAPER / "synthetic_data"))
from make_no_overlap_split import normalize_for_duplicate_check


def check(title, actual, expected):
    if actual != expected:
        raise ValueError(f"{title} — получено {actual}, в отчёте {expected}")
    print(f"✓ {title} — {actual}")


def norm(text):
    return " ".join(text.lower().split())


def data(filename):
    with (PAPER / "data" / filename).open(encoding="utf-8") as stream:
        return [json.loads(row) for row in stream if row.strip()]


def corpus():
    train, test = data("train.jsonl"), data("test.jsonl")

    def key(r):
        return normalize_for_duplicate_check(r["context"]["text"])

    def labels(rows):
        return Counter(int(r["label"]) for r in rows)

    test_keys = set(map(key, test))
    overlap = set(map(key, train)) & test_keys
    rows = [r for r in train if key(r) not in test_keys]
    check("Очистка CABSAR", [len(train), len(test), len(overlap), len(train)-len(rows), len(rows)],
          [5364, 1341, 362, 517, 4847])
    check("Исходное обучение", labels(train), {0:2454, 1:1829, 2:1081})
    check("Исключённые записи", labels(train)-labels(rows), {0:253, 1:153, 2:111})
    check("Обучение после очистки", labels(rows), {0:2201, 1:1676, 2:970})
    check("Тест", labels(test), {0:614, 1:460, 2:267})
    check("Пересечение после очистки", len(set(map(key, rows)) & test_keys), 0)
    check("Совпадение с сохранённой выборкой", rows == data("train_no_test_overlap.jsonl"), True)
    check("Оценки лиц и организаций",
          [labels(r for r in rows if r["aspect"]["ner"] == t) for t in ("PER","ORG")],
          [{0:1467, 1:1427, 2:786}, {0:734, 1:249, 2:184}])
    by_text = defaultdict(list)
    by_pair = defaultdict(set)
    by_span = defaultdict(set)
    counts = Counter()
    for r in rows:
        t, aspect, c = norm(r["context"]["text"]), r["aspect"], int(r["label"])
        name = norm(aspect["text"])
        by_text[t].append((name, c))
        by_pair[t, name].add(c)
        loc = tuple((v["pos_start"], v["pos_end"]) for v in aspect["aspect_loc"])
        by_span[t, name, loc].add(c)
        counts[r["source"], c] += 1
    check("Источники по классам", [[counts[s, c] for c in range(3)]
          for s in ("lenta", "lj", "twitter")], [[1229,329,306],[604,605,267],[368,742,397]])
    check("Лица и организации", Counter(r["aspect"]["ner"] for r in rows), {"PER":3680, "ORG":1167})
    check("Число сообщений по количеству записей", Counter(map(len, by_text.values())),
          {1:3591, 2:482, 3:74, 4:15, 5:2})
    mixed = [v for v in by_text.values() if len({c for _, c in v}) > 1]
    check("Разные оценки в сообщении", [len(mixed), sum(len({a for a,_ in v}) > 1 for v in mixed)],
          [231, 223])
    check("Противоречивые метки при совпадении имени и при совпадении позиций",
          [sum(len(v)>1 for v in by_pair.values()),
           len({(t, a) for (t,a,_), v in by_span.items() if len(v)>1})], [11,8])
    example = norm("По мнению британской певицы и актрисы Паломы Фейт, лучшей любовной композицией является Into My Arms Ника Кейва.")
    check("Контрольная запись CABSAR с двумя сущностями", sorted(by_text[example]),
          [("ника кейва", 1), ("паломы фейт", 0)])
    return rows


def folds(rows):
    groups = np.array([norm(r["context"]["text"]) for r in rows])
    check("Количество сообщений", len(set(groups)), 4164)
    y = np.array([int(r["label"]) for r in rows])
    splitter = StratifiedGroupKFold(5, shuffle=True, random_state=123)
    seen = []
    for f, (train, valid) in enumerate(splitter.split(groups, y, groups)):
        check(f"Общие сообщения, разбиение {f+1}", len(set(groups[train]) & set(groups[valid])), 0)
        for p in range(5):
            rng = np.random.default_rng(42 + f + 5*p)
            order = [rng.permutation(train[y[train] == c]) for c in range(3)]
            previous = set()
            for n in (50, 200, 500):
                ids = np.concatenate([indices[:n] for indices in order])
                if not previous < set(ids) or len(set(ids)) != 3*n:
                    raise ValueError(f"Нарушена вложенность выборок, {f=}, {p=}, {n=}")
                if np.bincount(y[ids], minlength=3).tolist() != [n]*3:
                    raise ValueError(f"Нарушен состав классов, {f=}, {p=}, {n=}")
                previous = set(ids)
        print(f"✓ Разбиение {f+1} — 150, 600 и 1500 записей, пять повторов")
        seen.extend(valid)
    check("Каждая запись проходит проверку один раз", sorted(seen) == list(range(len(rows))), True)


if __name__ == "__main__":
    real = corpus()
    folds(real)
