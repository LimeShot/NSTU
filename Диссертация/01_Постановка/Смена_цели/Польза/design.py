"""One fixed split of whole CABSAR train texts, with matched synthetic training arms."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import os
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_PROGRESS_BARS="1",
                  DISABLE_SAFETENSORS_CONVERSION="1", TOKENIZERS_PARALLELISM="false")
from compose import input_data, MODEL, REV, N
from check_mix import layouts
from compare import group_data

MIX = ("uniform", "0+", "0-", "+-")
ARMS = MIX + ("different", "same", "single", "repeat")
SEEDS = (31031, 31032, 31033, 31034, 31035, 31036)
RUNS = HERE / "runs"


def partition(texts, y, groups, src):
    one, two, _ = group_data(texts, y, groups, src)
    real = np.flatnonzero(src == 0)
    assert np.array_equal(real, np.arange(4847))
    rng = np.random.default_rng(907145)
    bases = np.concatenate([rng.permutation(one[y[one] == c])[:300].reshape(6, 50)
                            for c in range(3)], axis=1)
    assert len(set(groups[bases.ravel()])) == 900
    valid = np.setdiff1d(real, bases.ravel())
    assert not set(groups[valid]) & set(groups[bases.ravel()])
    pair_lookup = set(groups[two[:, 0]])
    by_group = defaultdict(list)
    for r in valid:
        by_group[groups[r]].append(r)
    strata = defaultdict(list)
    for key, ids in by_group.items():
        labels = tuple(sorted(y[ids]))
        code = ("pair", labels) if key in pair_lookup else ("other", labels if len(ids) == 1 else ())
        strata[code].append(key)
    assignment = {}
    for code, keys in sorted(strata.items()):
        for j, k in enumerate(rng.permutation(len(keys))):
            assignment[keys[k]] = int(j >= round(len(keys)/3))
    split = np.asarray([assignment[groups[r]] for r in valid])
    loc = np.full(len(real), -1)
    loc[valid] = np.arange(len(valid))
    p = loc[two]
    assert p.min() >= 0 and np.all(split[p[:, 0]] == split[p[:, 1]])
    assert not set(groups[valid[split == 0]]) & set(groups[valid[split == 1]])
    meta = dict(ids=valid, y=y[valid], split=split, pairs=p, bases=bases,
                group=np.unique(groups[valid], return_inverse=True)[1])
    return meta


def join(texts, pairs, order, real):
    """Emit the two targets in original fragment order, keeping target positions."""
    joined, unique = {}, set()
    for block in pairs:
        for i, j in zip(*block):
            (a, u), (b, v) = (texts[k].rsplit("\nАспект: ", 1) for k in (i, j))
            text = a.removeprefix("Текст: ") + " " + b.removeprefix("Текст: ")
            assert text.lower() not in real
            unique.add(text.lower())
            for k, name in ((i, u), (j, v)):
                assert text.lower().count(name.lower()) == 1
                joined[k] = f"Текст: {text}\nАспект: {name}"
    assert len(unique) == 225 and len(joined) == 450
    return [joined[i] for i in order]


def prepare():
    texts, y, groups, src, *_ = input_data(0)
    meta = partition(texts, y, groups, src)
    real = set(groups[src == 0])
    inputs = texts[:4847]
    labels = y[:4847].tolist()
    variants, tables, seen = [], [], set()
    for series in range(2):
        _, _, _, _, ids, turns, *_ = input_data(series)
        original = ids.ravel()
        assert len(set(groups[original])) == 450 and not set(groups[original]) & (seen | real)
        seen.update(groups[original])
        for shift in (0, 25, 50):
            base = meta["bases"][len(variants)]
            modes = {arm: np.roll(blocks, -shift, axis=0)
                     for arm, blocks in layouts(np.roll(ids, shift, axis=0))}
            modes["different"] = ids.copy()
            for b, step in zip(modes["different"], turns):
                b[1] = np.roll(b[1], step)
            modes["same"] = ids
            arms = {}
            for arm, blocks in modes.items():
                assert np.array_equal(np.sort(ids, axis=2), np.sort(blocks, axis=2))
                left, right = blocks.transpose(1, 0, 2).reshape(2, -1)
                tab = np.zeros((3, 3), int)
                np.add.at(tab, (y[left], y[right]), 1)
                assert np.all(tab.sum(0)==75) and np.all(tab.sum(1)==75)
                assert tab.trace() == {"different": 0, "same": 225}.get(arm, 75)
                if arm in MIX:
                    assert np.array_equal(tab, tab.T)
                    target = [50]*3 if arm == "uniform" else np.where(np.arange(3)==MIX.index(arm)-1,90,30)
                    assert np.array_equal(2*tab[np.triu_indices(3, 1)], target)
                tables.append(tab)
                arms[arm] = np.r_[base, len(inputs) + np.arange(450)]
                inputs.extend(join(texts, blocks, original, real))
                labels.extend(y[original])
            arms["single"] = np.r_[base, len(inputs) + np.arange(450)]
            inputs.extend(texts[i] for i in original)
            labels.extend(y[original])
            repeat = np.empty(450, int)
            for c in range(3):
                repeat[y[original] == c] = np.tile(base[y[base] == c], 3)
            arms["repeat"] = np.r_[base, repeat]
            assert np.all(np.unique(arms["repeat"], return_counts=True)[1] == 4)
            assert tuple(arms) == ARMS
            variants.append(np.stack(list(arms.values())))
    labels, variants = np.array(labels), np.stack(variants)
    assert variants.shape == (6, 8, 600)
    assert (labels[variants] == labels[variants[:, :1]]).all()
    assert np.all(np.bincount(labels[variants[0, 0]]) == 200)
    meta["tables"] = np.array(tables).reshape(6, 6, 3, 3)
    digest = sha256((REV+"\n"+"\n".join(inputs)).encode())
    for item in [labels, variants, *meta.values()]:
        digest.update(item.tobytes())
    meta["signature"] = digest.hexdigest()
    return inputs, labels, variants, meta


if __name__ == "__main__":
    from collections import Counter
    _, _, _, m = prepare()
    print("Design", m["signature"])
    for k in range(2):
        sub = m["split"] == k
        p = m["pairs"][sub[m["pairs"][:, 0]]]
        print(k, sub.sum(), "rows", len(set(m["group"][sub])), "texts", len(p), "pairs",
              Counter(tuple(sorted(r)) for r in m["y"][p].tolist()))
