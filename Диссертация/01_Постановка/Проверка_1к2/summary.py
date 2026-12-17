"""Verify the paired design and evaluate the three pre-specified comparisons."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from scipy.sparse import coo_matrix
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUNS = HERE / "runs"
HISTORY = ROOT / "Paper/model_training_results/repeated"
ARCHIVE = ROOT / "Диссертация/03_Статья/results/per_seed/repeated"
SEEDS = (1, 2, 3, 4, 42)
NAMES = ("neutral", "positive", "negative")
ARMS = ("base", "repeat", "attr")
PAIRS = (("attr", "repeat"), ("repeat", "base"), ("attr", "base"))
JOBS = {"base": ("lowres_1to1", "real500"), "attr": ("lowres_1to2", "real500_attr_1to3")}
METRICS = [f"{s}_{k}" for s in ("val", "test")
           for k in ("accuracy", "macro_f1", "weighted_f1", "macro_precision", "macro_recall")]


def read(path):
    return json.loads(path.read_text())


def real_data(stem):
    path = ROOT / "Paper/data" / f"{stem}.jsonl"
    records = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    def norm(text):
        return " ".join(text.lower().split())
    return pd.DataFrame([dict(text=norm(r["context"]["text"]), aspect=norm(r["aspect"]["text"]),
                              label=r["label"]) for r in records])


def validation_overlap(real, folder, seed):
    train, val = train_test_split(real, test_size=.15, random_state=seed, stratify=real.label)
    base = pd.concat([g.sample(500, random_state=seed) for _, g in train.groupby("label")])
    base = base.sample(frac=1, random_state=seed)
    with np.load(folder / "design.npz") as x:
        assert np.array_equal(base.index, x["base"]) and np.array_equal(base.label, x["real_labels"])
        assert np.array_equal(val.index, x["val"])
    return dict(base_val_texts=len(set(base.text) & set(val.text)),
                base_val_inputs=len(set(zip(base.text, base.aspect)) & set(zip(val.text, val.aspect))),
                teacher_val_texts=len(set(train.text) & set(val.text)))


def archive(seed, arm):
    job, scenario = JOBS[arm]
    subdir = Path(job) / f"seed_{seed}"
    cfg = read(ARCHIVE / subdir / "run_config.json")
    assert cfg["seed"] == seed and cfg["epochs"] == 4 and cfg["limited_real_per_label"] == 500
    assert cfg["batch_size"] * cfg["gradient_accumulation_steps"] == 32
    assert arm == "base" or cfg["synthetic_per_real"] == 2
    path = ARCHIVE / subdir / "results.csv"
    saved = pd.read_csv(path).set_index("scenario").loc[scenario].to_dict()
    return saved, HISTORY / subdir / scenario / "reports"


def verify_design(folder):
    d = read(folder / "design.json")
    seed = d["seed"]
    assert folder.name == f"seed_{seed}"
    pool = ROOT / "Paper/data/synthetic_aspect_attr_v3_batch_5.json"
    original = np.array([NAMES.index(json.loads(line)["label"]) for line in pool.read_text().splitlines() if line.strip()])
    assert np.array_equal(np.bincount(original), [1500, 1500, 1500])
    with np.load(folder / "design.npz") as x:
        base, val, rep = x["base"], x["val"], x["repeat"]
        added, ids, y = x["sources"], x["ids"], x["labels"]
        assert len(base) == len(set(base)) == d["base"] == 1500
        assert len(val) == len(set(val)) == 728 and set(val).isdisjoint(base)
        assert set(rep) == set(base) and np.array_equal(np.sort(ids[~added]), np.sort(base))
        assert len(ids) == len(y) == len(rep) == d["total"] == 1500 + d["added"]
        assert np.array_equal(rep[~added], ids[~added]) and np.array_equal(y, x["repeat_labels"])
        assert np.array_equal(np.bincount(x["real_labels"]), [500, 500, 500])
        labels = dict(zip(base, x["real_labels"]))
        assert np.array_equal([labels[j] for j in rep], y)
        teacher = dict(zip(x["accepted"], x["teacher_labels"]))
        assert len(teacher) == d["after_filter"] == len(x["accepted"])
        assert len(set(ids[added])) == d["added"] and np.array_equal(
            [teacher[j] for j in ids[added]], y[added])
        assert np.array_equal(np.bincount(y[added]), np.minimum(np.bincount(x["teacher_labels"]), 1000))
        d["changed_in_added"] = int(np.sum(original[ids[added]] != y[added]))
        changed_accepted = int(np.sum(original[x["accepted"]] != x["teacher_labels"]))
        for i, name in enumerate(NAMES):
            _, freq = np.unique(rep[y == i], return_counts=True)
            assert freq.size == 500 and np.ptp(freq) <= 1 and freq.sum() == d["counts"][name]
        assert d["base_steps"] == 188 and d["matched_steps"] == 4 * math.ceil(len(ids) / 32)
    stats_path = Path("relabeling/attr_aspect_summary.json")
    old = read(HISTORY / "lowres_1to2" / folder.name / stats_path)
    new = read(folder / stats_path)
    assert changed_accepted == new["changed_label_count"]
    assert new["after_confidence_filter_count"] == d["after_filter"] and new["min_confidence"] == .7
    matched = all(new[k] == old[k] for k in ("teacher_label_counts", "changed_label_count",
                                              "after_confidence_filter_count"))
    assert d["quota_match"] == (matched and d["counts"] == json.loads(archive(seed, "attr")[0]["train_label_counts"]))
    return d


def collect(folder, design, test):
    seed = design["seed"]
    rows, heads = [], set()
    for arm in ARMS:
        old, reports = archive(seed, arm) if arm in JOBS else (None, None)
        fresh = (folder / f"{arm}.json").exists()
        if fresh:
            r = read(folder / f"{arm}.json")
            assert r["seed"] == seed and r["arm"] == arm and r["data_hash"] == design[f"{arm}_hash"]
            heads.add(r["head_hash"])
            reports = folder / arm / "reports"
            with np.load(folder / f"{arm}_pred.npz") as pred:
                assert len(pred["y"]) == len(pred["group"]) == len(pred["pred"]) == 1341
                for key in ("y", "group"):
                    assert np.array_equal(test.setdefault(key, pred[key]), pred[key])
                test[seed, arm] = pred["pred"]
                by_class = f1_score(pred["y"], pred["pred"], labels=[0, 1, 2], average=None)
                assert abs(by_class.mean() - r["test_macro_f1"]) < 1e-12
            if old:
                assert r["matches_archive"] == all(abs(r[k]-old[k]) < 1e-10 for k in METRICS)
        else:
            assert old and seed != 1 and read(RUNS / f"seed_1/{arm}.json")["matches_archive"]
            assert arm == "base" or design["quota_match"]
            r = old
        steps = design["base_steps" if arm == "base" else "matched_steps"]
        counts = dict.fromkeys(NAMES, 500) if arm == "base" else design["counts"]
        assert r["train_size"] == sum(counts.values()) and json.loads(r["train_label_counts"]) == counts
        assert r["test_size"] == 1341 and r["validation_size"] == 728
        assert not fresh or r["steps"] == steps
        report = read(reports / "classification_report_test.json")
        classes = np.array([report[name]["f1-score"] for name in NAMES])
        assert abs(classes.mean() - r["test_macro_f1"]) < 1e-12
        assert not fresh or np.allclose(classes, by_class, rtol=0, atol=1e-12)
        rows.append(dict(seed=seed, arm=arm, source="rerun" if fresh else "archive",
                         rows=r["train_size"], updates=steps, test=100*r["test_macro_f1"],
                         validation=100*r["val_macro_f1"], **dict(zip(NAMES, 100*classes)),
                         archived_test=100*old["test_macro_f1"] if old else None,
                         matches_archive=r.get("matches_archive"), seconds=r.get("seconds")))
    assert len(heads) == 1
    return rows


def compare(scores):
    values = scores.pivot(index="seed", columns="arm", values="test").loc[list(SEEDS), list(ARMS)]
    diffs = []
    for a, b in PAIRS:
        delta = values[a] - values[b]
        values[f"{a}_minus_{b}"] = delta
        result = stats.ttest_rel(values[a], values[b])
        lo, hi = result.confidence_interval(.95)
        omitted = (delta.sum() - delta) / (len(delta) - 1)
        diffs.append(dict(method=a, reference=b, n=len(delta), mean=delta.mean(), median=delta.median(),
                          wins=(delta > 0).sum(), ties=(delta == 0).sum(), sd=delta.std(),
                          low95=lo, high95=hi, t=result.statistic, p=result.pvalue,
                          leave_one_out_min=omitted.min(), leave_one_out_max=omitted.max()))
    comp = pd.DataFrame(diffs)
    order = comp.p.argsort().to_numpy()
    sorted_p = comp.p.to_numpy()[order]
    holm = np.maximum.accumulate(sorted_p * np.arange(len(order), 0, -1)).clip(0, 1)
    comp["p_holm"] = holm[np.argsort(order)]
    assert np.allclose(values.attr_minus_repeat + values.repeat_minus_base, values.attr_minus_base)
    return values, comp


def text_bootstrap(test, paired):
    """Conditional sensitivity analysis. All seeds and arms get the same draw of texts."""
    pred = np.array([[test[s, a] for a in ARMS] for s in SEEDS])
    n = len(np.unique(test["group"]))
    models = len(SEEDS) * len(ARMS)
    cell = test["y"][None, None, :]*3 + pred
    columns = 9*np.arange(models).reshape(len(SEEDS), len(ARMS), 1) + cell
    # One row per normalized text, one flattened 3x3 confusion matrix per trained model.
    by_text = coo_matrix((np.ones(cell.size, dtype="i"), (np.tile(test["group"], models), columns.ravel())),
                         shape=(n, 9*models)).tocsr()

    def macro(weights):
        counts = (weights @ by_text).reshape(-1, len(SEEDS), len(ARMS), 3, 3)
        f1 = 200.0 * counts.diagonal(axis1=-2, axis2=-1) / (counts.sum(-1) + counts.sum(-2))
        return f1.mean(axis=-1)

    original = macro(np.ones((1, n), dtype="i"))[0]
    np.testing.assert_allclose(original, paired[list(ARMS)].to_numpy(), rtol=0, atol=1e-10)
    rng = np.random.default_rng(312907)
    draws = []
    for _ in range(100):
        weights = np.array([np.bincount(idx, minlength=n) for idx in rng.integers(n, size=(100, n))], dtype="i")
        draws.append(macro(weights).mean(axis=1))
    samples = np.concatenate(draws)
    result = []
    for a, b in PAIRS:
        delta = samples[:, ARMS.index(a)] - samples[:, ARMS.index(b)]
        low, high = np.quantile(delta, [.025, .975])
        result.append(dict(method=a, reference=b, texts=n, draws=len(delta),
                           mean=paired[f"{a}_minus_{b}"].mean(), low95=low, high95=high))
    return pd.DataFrame(result)


def main():
    real, heldout = real_data("train_no_test_overlap"), real_data("test_no_train_overlap")
    assert set(real.text).isdisjoint(heldout.text)
    test = dict(y=heldout.label.to_numpy(), group=pd.factorize(heldout.text)[0])
    rows, designs = [], []
    for seed in SEEDS:
        folder = RUNS / f"seed_{seed}"
        d = verify_design(folder)
        rows.extend(collect(folder, d, test))
        designs.append({**{k: d[k] for k in ("seed", "base", "after_filter", "added", "changed_in_added", "total",
                         "quota_match", "base_steps", "matched_steps", "test_hash")}, **d["counts"],
                        **validation_overlap(real, folder, seed)})
    design, scores = pd.DataFrame(designs), pd.DataFrame(rows)
    assert design.test_hash.nunique() == 1
    paired, comp = compare(scores)
    design.to_csv(HERE / "design.csv", index=False)
    scores.to_csv(HERE / "scores.csv", index=False)
    paired.to_csv(HERE / "paired.csv")
    comp.to_csv(HERE / "comparisons.csv", index=False)
    if scores.source.eq("rerun").all():
        sensitivity = text_bootstrap(test, paired)
        sensitivity.to_csv(HERE / "text_bootstrap.csv", index=False)
        print("Conditional on the 15 trained models")
        print(sensitivity.round(5).to_string(index=False))
    print("New runs", scores.source.eq("rerun").sum(), "test texts", len(set(test["group"])))
    print(paired.round(4).to_string())
    print(comp.round(6).to_string(index=False))
    print(scores.groupby("arm")[["test", "validation", *NAMES, "archived_test"]].mean().round(5))


if __name__ == "__main__":
    main()
