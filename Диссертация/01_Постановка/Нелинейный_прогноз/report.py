"""Recalculate the score of each model's choices, with paired controls."""
from pathlib import Path
import sys
import pandas as pd
import numpy as np

OUT = Path(__file__).resolve().parent
KEY = ["half", "draw", "size", "pool", "n"]
MODELS = ["fixed"] + [f"{mode}_{model}" for mode in ("pre", "post")
                      for model in ("ridge", "trees", "boost", "net")]


def compute(archive):
    prefix = "archive_" if archive else ""
    a = pd.read_csv(OUT / f"{prefix}predictions.csv")
    if archive:
        paths = sorted((OUT.parent / "Прогноз").glob("portions_*_*.csv"))
        raw = pd.concat([pd.read_csv(p) for p in paths], ignore_index=True)
        raw = raw.rename(columns={"fold": "half", "rep": "draw"})
    else:
        raw = pd.read_csv(OUT / "portions.csv")
    assert a.groupby(KEY).size().eq(4).all() and not a.duplicated(KEY + ["arm"]).any()
    assert len(a) * 3 == len(raw) * 2
    group = a.groupby(KEY)
    outcomes = ["gain"] if archive else ["gain", "gain_svm"]
    options = []
    for metric in outcomes:
        choices = raw.pivot(index=KEY, columns="arm", values=metric)
        choices["mean_arm"] = group[metric].mean()
        choices["oracle"] = group[metric].max()
        for model in MODELS:
            best = a.loc[group[model].idxmax()].set_index(KEY)
            choices[model] = best[metric]
            choices[model + "_arm"] = best.arm
            assert (choices[model] <= choices.oracle).all()
        assert choices.notna().all().all()
        choices["classifier"] = metric
        options.append(choices.reset_index())
    decisions = pd.concat(options, ignore_index=True)
    decisions.to_csv(OUT / f"{prefix}choices.csv", index=False)
    stats = []
    for size in [0] + sorted(a["size"].unique().tolist()):
        sub = a if size == 0 else a[a["size"] == size]
        selected = decisions if size == 0 else decisions[decisions["size"] == size]
        targets = sub.groupby(KEY)
        real_rank = targets.gain.rank()
        for method in MODELS + ["zero", "mean"]:
            err = sub[method] - sub.gain
            row = dict(size=size, model=method, mae=err.abs().mean(),
                       centered_mae=(err - err.groupby([sub[k] for k in KEY]).transform("mean")).abs().mean())
            if method in MODELS:
                row["rank"] = targets[method].rank().corr(real_rank)
                for metric, c in selected.groupby("classifier"):
                    row[metric] = c[method].mean()
                    row[metric + "_hit"] = c[method].eq(c.oracle).mean()
                    for base in ["random", "sparse", "sparse_high", "fixed", "mean_arm", "pre_ridge", "pre_trees"]:
                        row[metric + "_vs_" + base] = (c[method] - c[base]).mean()
            stats.append(row)
    stats = pd.DataFrame(stats)
    stats.to_csv(OUT / f"{prefix}metrics.csv", index=False)
    print("0 = all sizes, MAE and gain differences in macro-F1 percentage points")
    cols = ["size", "model", "mae", "centered_mae", "rank", "gain_hit", "gain",
            "gain_vs_random", "gain_vs_sparse", "gain_vs_fixed"]
    if not archive:
        cols += ["gain_svm_vs_sparse", "gain_svm_vs_fixed"]
    print(stats.loc[stats["size"].isin([0, 150, 600, 1500]), cols].round(4).to_string(index=False))
    for label, df in decisions.groupby("classifier"):
        print(label, "raw gains")
        print(df.groupby("size")[["random", "sparse", "mean_arm", "fixed", "pre_ridge",
                                   "pre_trees", "pre_boost", "pre_net", "post_net",
                                   "post_boost", "oracle"]].mean().round(3).to_string())
        if not archive:
            short = raw.groupby(KEY).fallback.max()
            clean = df.set_index(KEY).loc[short == 0]
            print("No quota fallback,", len(clean), "decisions. Gains over sparsity")
            print(clean[MODELS + ["sparse_high"]].sub(clean["sparse"], axis=0).mean().round(4).to_string())
            print("Differences by pool")
            print(df[MODELS + ["sparse_high"]].sub(df["sparse"], axis=0).groupby(df.pool).mean().round(4).to_string())
            start = raw[(raw.n == 0) & (~raw.arm.isin(["sparse", "random"]))].copy()
            start["centered"] = start[label] - start.groupby(KEY)[label].transform("mean")
            print("First portion, centered correlation across pools")
            print(start.pivot(index=["half", "draw", "size", "arm"],
                              columns="pool", values="centered").corr().round(3).to_string())


if __name__ == "__main__":
    compute("--archive" in sys.argv)
