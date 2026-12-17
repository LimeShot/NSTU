"""Recalculate paired F1 differences and bootstrap whole validation texts."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
REPS = 3000
ARMS = ("base", "random", "sparse", "sparse_high")


def frozen():
    from finetune import CACHE, data, normalize, samples
    from forecast_data import Fast, LinearSVC, design, metric
    from threadpoolctl import threadpool_limits

    _, y, groups, source = data()
    emb = np.load(CACHE / "emb.npy", mmap_mode="r")
    rows = []
    with threadpool_limits(limits=1):
        for f, val, arms, fallback in samples(y, groups, source):
            ids = np.unique(arms["base"])
            x = normalize(emb - emb[ids].mean(0))
            d = design(x)
            for name, ix in arms.items():
                # The matched-step real baseline is used once for non-iterative fits.
                idx = ids if name == "base" else ix
                svm = LinearSVC(dual=True, C=1, max_iter=3000, random_state=42).fit(x[idx], y[idx])
                w = Fast(d, y, idx, val).w
                rows.append(dict(fold=f, arm=name, fallback=fallback[name],
                                 ridge=metric(y[val], (d[val] @ w).argmax(1)),
                                 svm=metric(y[val], svm.predict(x[val]))))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "frozen.csv", index=False)
    print(df.groupby("arm")[["ridge", "svm"]].mean().round(3))


def bootstrap():
    # One draw of validation texts per fold, shared by all methods and seeds.
    rng = np.random.default_rng(108971)
    df = pd.read_csv(OUT / "finetune.csv").pivot(
        index=["fold", "rep"], columns="arm", values="macro_f1").loc[:, ARMS]
    assert df.shape == (10, 4)
    archive = np.load(OUT / "predictions.npz")
    draws = np.zeros((REPS, len(ARMS)))
    seen = []
    for f in range(5):
        true, group = archive[f"true_{f}"], archive[f"group_{f}"]
        seen.extend(archive[f"ids_{f}"])
        count = int(group.max() + 1)
        cells = np.zeros((count, 2, len(ARMS), 9))
        for rep in range(2):
            for j, name in enumerate(ARMS):
                pred = archive[f"pred_{f}_{rep}_{name}"]
                np.add.at(cells[:, rep, j], (group, true * 3 + pred), 1)

        def f1(confusion):
            c = confusion.reshape(-1, 2, len(ARMS), 3, 3)
            return 200 * np.mean(c.diagonal(axis1=-2, axis2=-1) /
                                 (c.sum(axis=-2) + c.sum(axis=-1)), axis=-1)

        assert np.allclose(f1(cells.sum(0))[0], df.loc[f].to_numpy())
        weights = rng.multinomial(count, np.full(count, 1 / count), size=REPS)
        draws += f1(weights @ cells.reshape(count, -1)).mean(1) / 5
    assert len(set(seen)) == len(seen) == 4847
    print("macro F1 in % by fold, averaged over both seeds")
    print(df.groupby(level=0).mean().round(3))
    print(df.mean().round(3))
    for left, right in [("random", "base"), ("sparse", "base"), ("sparse", "random"), ("sparse_high", "base"),
                        ("sparse_high", "random"), ("sparse_high", "sparse")]:
        diff = df[left] - df[right]
        by_fold = diff.groupby(level=0).mean()
        lo, hi = np.quantile(draws[:, ARMS.index(left)] - draws[:, ARMS.index(right)], [.025, .975])
        omitted = (by_fold.sum() - by_fold) / (len(by_fold) - 1)
        print(left, "-", right, "mean, median, 95% conditional interval, leave-one-fold-out range",
              np.round([diff.mean(), diff.median(), lo, hi, omitted.min(), omitted.max()], 3),
              "wins(out of 10 / 5)", int((diff > 0).sum()), int((by_fold > 0).sum()),
              "by fold", by_fold.round(3).tolist())


def hits():
    data = pd.read_csv(OUT.parent / "Проверка" / "deepseek_eval.csv")
    batches = data.groupby(["fold", "arm", "label", "batch"])
    assert len(batches) == 72 and (batches.size() == 5).all()
    print("DeepSeek V4 Flash, counts / 90 texts and mean F1 gain")
    print(data.groupby("arm").agg({"high10": "sum", "high20": "sum", "gain": "mean"}).round(3))
    print(data.groupby(["arm", "fold"]).high10.sum().unstack())
    other = pd.read_csv(OUT.parent / "Поиск" / "versions.csv")
    print("Same prompts across versions, counts / 45 texts. V4 overlaps previous rows.")
    print(other.groupby(["model", "arm"]).high.sum().unstack())
    prompts = pd.read_csv(OUT / "anchors.csv")
    print("Match to the example's own cluster, compared to within-prompt permutations")
    print(prompts.groupby("model")[["match6", "chance6", "match12", "chance12"]].mean().round(4))
    print(prompts.groupby(["model", "fold"])[["match6", "chance6"]].mean().round(4))


if __name__ == "__main__":
    if "--frozen" in sys.argv:
        frozen()
    else:
        hits()
        bootstrap()
