"""Check the proposed 3-class pairing design on the pilot fragments. No training."""
from compose import input_data, spans, MODEL, REV
from itertools import combinations
import numpy as np


def layouts(ids):
    # Class order in CABSAR preprocessing is neutral, positive, negative.
    swaps = list(combinations(range(3), 2))
    for arm, counts in [("uniform", (25, 25, 25)), ("0+", (45, 15, 15)),
                        ("0-", (15, 45, 15)), ("+-", (15, 15, 45))]:
        pairs = ids.copy()
        for block, s in zip(pairs, np.repeat(np.arange(3), counts), strict=True):
            i, j = swaps[s]
            block[1, [i, j]] = block[1, [j, i]]
        yield arm, pairs


def check(series, tok):
    texts, y, groups, src, ids, *_ = input_data(series)
    real = set(groups[src == 0])
    for arm, pairs in layouts(ids):
        assert np.array_equal(np.sort(ids, axis=2), np.sort(pairs, axis=2))
        left, right = pairs.transpose(1, 0, 2).reshape(2, -1)
        table = np.zeros((3, 3), int)
        np.add.at(table, (y[left], y[right]), 1)
        assert np.all(table.sum(0) == 75) and np.all(table.sum(1) == 75)
        assert table.trace() == 75 and np.array_equal(table, table.T)
        assert sorted(table.flat) == ([25]*9 if arm == "uniform" else [15]*6 + [45]*3)
        prompts, joined = [], set()
        for i, j in zip(left, right, strict=True):
            parts, names = zip(*(texts[k].rsplit("\nАспект: ", 1) for k in (i, j)))
            expr = " ".join(p.removeprefix("Текст: ") for p in parts)
            assert expr.lower() not in real
            joined.add(expr.lower())
            for name in names:
                assert expr.lower().count(name.lower()) == 1
                prompts.append(f"Текст: {expr}\nАспект: {name}")
        assert len(joined) == 225 and len(set(prompts)) == 450
        tokens, positions = spans(tok, prompts)
        assert all(positions)
        print(series, arm, table.tolist(), "max tokens", max(map(len, tokens)))


if __name__ == "__main__":
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REV, local_files_only=True)
    for k in (0, 1):
        check(k, tokenizer)
