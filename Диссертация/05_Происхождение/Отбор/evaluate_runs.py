"""Paired analysis of complete GPU runs. Preview does not create permanent tables."""
from selection import ARMS, REPS, BASE, ROOT, Dataset, key
from metrics import stats
from hashlib import sha256
import argparse
import json
import numpy as np
import pandas as pd
from scipy.special import softmax
from sklearn.metrics import f1_score

OUT = ROOT / "runs"
MORE = ROOT / "runs_adaptive"
ADAPTIVE = ("same_n", "adaptive", "repeat")


def experiment(folder, data):
    meta = json.loads((folder / "info.json").read_text())
    assert meta["features"] == data.exp
    for name, digest in meta["code"].items():
        src = BASE if name in ("train.py", "design.py") else ROOT
        assert sha256((src / name).read_bytes()).hexdigest() == digest
    return sha256(json.dumps(meta, sort_keys=True).encode()).hexdigest()


def load(data, preview, additional=False, extreme=False):
    additional = additional or extreme
    names = ADAPTIVE if additional else ARMS
    exps = {OUT: experiment(OUT, data)}
    if additional:
        from adaptive import adaptive_arms, NEW_REPS
        from curve import nested_arms
        exps[MORE] = experiment(MORE, data)
    reps = [REPS + NEW_REPS] if extreme else list(range(REPS))
    oof = np.full((len(reps), len(names), len(data.y)), -1, dtype="i1")
    rows = []
    for r, rep in enumerate(reps):
        for fold in range(4):
            if extreme:
                _, arms = next(nested_arms(data, 1, fold, rep, levels=(25,)))
            elif additional:
                arms, _ = adaptive_arms(data, fold, rep, 1, "scarce")
            else:
                arms, _ = data.sample(fold, rep)
            heads, orders = set(), set()
            for a, arm in enumerate(names):
                folder = MORE if extreme or arm in ("adaptive", "same_n") else OUT
                path = folder / f"{rep}_{fold}_{arm}.npz"
                if preview and not path.exists():
                    continue
                with np.load(path) as obj:
                    assert obj["arm"] == arm and obj["fold"] == fold and obj["rep"] == rep
                    assert obj["exp"] == exps[folder] and obj["seed"] == key(fold, rep) + 6000
                    assert np.array_equal(arms[arm], obj["train"])
                    assert len(obj["loss"]) == (60 if arm == "real" else 80)
                    assert np.isfinite(obj["loss"]).all()
                    heads.add(str(obj["head"]))
                    if arm != "real":
                        orders.add(str(obj["order"]))
                    ids = obj["ids"]
                    p = softmax(obj["logits"].astype(float), axis=1)
                    result = stats(data, fold, ids, p)
                    assert np.isclose(result["macro"], 100 * f1_score(
                        data.y[data.eval[fold]["real"]],
                        p[np.searchsorted(ids, data.eval[fold]["real"])].argmax(1), average="macro"))
                    rows.append(dict(rep=rep, fold=fold, arm=arm, n_syn=np.count_nonzero(data.src[arms[arm]]), **result))
                    assert np.all(oof[r, a, ids] == -1)
                    oof[r, a, ids] = p.argmax(axis=1)
            assert len(heads) <= 1 and len(orders) <= 1
    if not preview:
        assert len(rows) == len(reps) * 4 * len(names)
        assert np.all(oof[:, :, data.src == 0] >= 0)
    return pd.DataFrame(rows), oof


def compare(df, names=ARMS):
    ref = df[df.arm == names[1]].set_index(["rep", "fold"])
    records = []
    for name in names:
        if name == names[1]:
            continue
        alt = df[df.arm == name].set_index(["rep", "fold"])
        for metric in ("macro", "f_neg", "gap", "gap_v2", "hard_gap", "hard_gap_v2"):
            diff = (ref[metric] - alt[metric]).dropna()
            # Identical differences in error counts can differ by one rounding unit in float.
            diff = diff.mask(diff.abs() < 1e-10, 0.0)
            if len(diff):
                records.append(dict(baseline=name, metric=metric, n=len(diff), mean=diff.mean(),
                                    median=diff.median(), sd=diff.std(), smallest=diff.min(),
                                    largest=diff.max(), positive=(diff>0).sum(), negative=(diff<0).sum(),
                                    **{f"rep{i}":v for i,v in diff.groupby("rep").mean().items()},
                                    **{f"fold{i}":v for i,v in diff.groupby("fold").mean().items()}))
    return pd.DataFrame(records)


def paired_bootstrap(data, oof, names=ARMS, n_boot=4000):
    """Fixed predictions. Resample held-out real texts, keeping folds, labels and pairings."""
    rng = np.random.default_rng(907642)
    means = np.zeros((n_boot, len(oof), len(names)))
    for fold in range(4):
        ids = data.eval[fold]["real"]
        # Joint prediction patterns let us sample the same articles for all arms and seeds.
        preds = oof[:, :, ids].reshape(-1, len(ids)).T
        cm = np.zeros((n_boot, preds.shape[1], 3, 3))
        for c in range(3):
            values, counts = np.unique(preds[data.y[ids] == c], axis=0, return_counts=True)
            freq = rng.multinomial(counts.sum(), counts/counts.sum(), size=n_boot)
            hot = np.eye(3)[values].reshape(len(counts), -1)
            cm[:, :, c, :] = (freq @ hot).reshape(n_boot, -1, 3)
        f = 200 * np.diagonal(cm, axis1=-2, axis2=-1) / (cm.sum(2) + cm.sum(3))
        means += f.mean(-1).reshape(means.shape) / 4
    means = means.mean(1)
    results = []
    for k, arm in enumerate(names):
        if k != 1:
            delta = means[:, 1] - means[:, k]
            low, high = np.percentile(delta, [2.5, 97.5])
            results.append(dict(baseline=arm, draws=n_boot, low=low, high=high))
    return pd.DataFrame(results)


def confusion(data, oof, names):
    """Pool held-out predictions for each class. One prediction per text for each repetition."""
    mask = data.src == 0
    labels = ("neutral", "positive", "negative")
    truth = np.tile(data.y[mask], len(oof))
    records = []
    for k, arm in enumerate(names):
        pred = oof[:, k, :][:, mask].reshape(-1)
        cm = np.bincount(3*truth + pred, minlength=9).reshape(3, 3)
        for label, cells in zip(labels, cm):
            rates = dict(zip(labels, 100*cells/cells.sum()))
            records.append(dict(arm=arm, actual=label, decisions=cells.sum(), **rates))
    return pd.DataFrame(records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--adaptive", action="store_true")
    mode.add_argument("--extreme", action="store_true")
    args = parser.parse_args()
    data = Dataset()
    names = ADAPTIVE if args.adaptive or args.extreme else ARMS
    prefix = "extreme_" if args.extreme else ("adaptive_" if args.adaptive else "")
    df, oof = load(data, args.preview, args.adaptive, args.extreme)
    if df.empty:
        raise SystemExit("No completed runs yet.")
    print("Completed:", len(df))
    print(df.pivot(index=["fold", "rep"], columns="arm", values="macro").round(2).to_string())
    print(df.groupby("arm").mean().drop(columns=["rep", "fold", "n"]).T.round(2).to_string())
    diff = compare(df, names)
    if not diff.empty:
        print(diff[diff.metric == "macro"].round(3).to_string(index=False))
    if not args.preview:
        intervals = paired_bootstrap(data, oof, names)
        for name, table in (("network", df), ("delta", diff), ("intervals", intervals),
                            ("confusion", confusion(data, oof, names))):
            table.to_csv(ROOT / f"{prefix}{name}.csv", index=False, float_format="%.8f")
        print(intervals.round(3).to_string(index=False))
