"""Re-evaluate the earlier 0/30/60 per-region allocation experiment."""
from pathlib import Path
from multiprocessing import Pool
from itertools import product
import sys

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from region_dose import KEY, GEO, setup, allocate, curves

REGION = KEY + ["region"]
METHODS = ["mean", "linear", "trees", "boost", "net"]
ARCHIVE = OUT.parent / "Области"


def wide(df):
    a = df[df.dose == 30].set_index(REGION)
    b = df[df.dose == 60].set_index(REGION).loc[a.index]
    np.testing.assert_allclose(a[GEO], b[GEO])
    q = a[GEO].copy()
    q["true_first"] = a.gain
    q["true_next"] = b.gain - a.gain
    return q.reset_index()


def forecasts(repeat):
    df = pd.read_csv(ARCHIVE / "curves.csv")
    history = wide(df)
    if repeat:
        jobs = list(product(range(2), range(8, 24), (150, 600)))
        with Pool(3) as pool:
            values = pool.map(curves, jobs)
        q = wide(pd.DataFrame(sum(values, []), columns=REGION + ["dose"] + GEO + ["base", "gain"]))
        assert set(q.draw).isdisjoint(history.draw)
    else:
        q = history.copy()
    cols = ["size"] + GEO
    for (half, p), test in q.groupby(["half", "pool"]):
        train = history[(history.half != half) & (history.pool != p)]
        scaler = StandardScaler()
        x = scaler.fit_transform(train[cols])
        z = scaler.transform(test[cols])
        target = train[["true_first", "true_next"]].to_numpy()
        pred = {"linear": Ridge(alpha=15).fit(x, target).predict(z)}
        pred["mean"] = np.stack([test["size"].map(train.groupby("size")[col].mean())
                                 for col in ("true_first", "true_next")], axis=1)
        old = df[(df.half != half) & (df.pool != p)]
        features = ["size", "dose"] + GEO
        trees = ExtraTreesRegressor(n_estimators=120, min_samples_leaf=8, random_state=881)
        trees.fit(old[features], old.gain)
        first, total = [trees.predict(test.assign(dose=dose)[features]) for dose in (30, 60)]
        pred["trees"] = np.column_stack([first, total - first])
        pred["boost"] = np.column_stack([
            HistGradientBoostingRegressor(max_iter=80, learning_rate=.05, max_leaf_nodes=6,
                                          min_samples_leaf=15, l2_regularization=3,
                                          early_stopping=False, random_state=831)
            .fit(x, y).predict(z) for y in target.T])
        pred["net"] = np.mean([
            MLPRegressor(hidden_layer_sizes=(32, 16), alpha=1., batch_size=64,
                         learning_rate_init=.003, max_iter=500, n_iter_no_change=15,
                         tol=.001, random_state=seed).fit(x, target).predict(z)
            for seed in (391, 771, 905)], axis=0)
        for method, values in pred.items():
            q.loc[test.index, [method + "_first", method + "_next"]] = values
    assert q.notna().all().all()
    return q


def assess(item):
    task, part = item
    rows = []
    with threadpool_limits(limits=1):
        _, pools, score, svm = setup(task)
        for pool, sets in pools.items():
            if len(sets) < 2:
                continue
            regions = sorted(sets)
            frame = part[part.pool == pool].set_index("region").loc[regions]
            plans = {"equal": np.full(len(sets), 30)}
            for method in METHODS[1:]:
                values = frame[[method + "_first", method + "_next"]].to_numpy()
                plans[method] = allocate(values.cumsum(axis=1))
            cache = {}
            for name, plan in plans.items():
                if tuple(plan) not in cache:
                    idx = np.concatenate([sets[i][:n] for i, n in zip(regions, plan)])
                    assert len(np.unique(idx)) == len(idx) == len(regions) * 30
                    cache[tuple(plan)] = score(idx), svm(idx)
                rows.append([*task, pool, name, ",".join(map(str, regions)), ",".join(map(str, plan)),
                             *cache[tuple(plan)]])
    return rows


def summary(q, plans):
    for size, data in q.groupby("size"):
        print("Real pairs", size)
        def centered(x):
            return x - x.groupby([data[k] for k in KEY]).transform("mean")
        for method in METHODS:
            stats = []
            for dose in ("first", "next"):
                y, pred = data["true_" + dose], data[method + "_" + dose]
                corr = np.nan if method == "mean" else centered(y).corr(centered(pred))
                stats.extend([(y - pred).abs().mean(), corr])
            print(method, "MAE, centered r for first and next", np.round(stats, 4))
        for clf in ("ridge", "svm"):
            tab = plans[plans["size"] == size].pivot(index=KEY, columns="model", values=clf)
            for name in METHODS[1:]:
                diff = tab[name] - tab.equal
                print(clf, name, "vs uniform", round(diff.mean(), 4),
                      "wins/ties", (diff > 0).sum(), (diff == 0).sum(),
                      "halves", diff.groupby(level="half").mean().round(4).tolist(),
                      "pools", diff.groupby(level="pool").mean().round(4).tolist())


if __name__ == "__main__":
    repeat = "--repeat" in sys.argv
    tag = "repeat_" if repeat else ""
    if "--summary" in sys.argv:
        q = pd.read_csv(OUT / f"{tag}cluster_predictions.csv")
        results = pd.read_csv(OUT / f"{tag}cluster_choices.csv")
    else:
        with threadpool_limits(limits=1):
            q = forecasts(repeat)
        with Pool(3) as pool:
            rows = pool.map(assess, list(q.groupby(KEY[:3])))
        results = pd.DataFrame(sum(rows, []), columns=KEY + ["model", "regions", "plan", "ridge", "svm"])
        ref = pd.read_csv(ARCHIVE / "plans.csv")
        for label, source in ([] if repeat else [("equal", "equal"), ("trees", "geometry")]):
            cols = ["ridge", "svm"]
            original = ref[ref.rule == source].set_index(KEY).sort_index()
            measured = results[results.model == label].set_index(KEY).sort_index()
            assert original.index.equals(measured.index) and (original.plan == measured.plan).all()
            np.testing.assert_allclose(original[cols], measured[cols], atol=1e-6)
        q.to_csv(OUT / f"{tag}cluster_predictions.csv", index=False)
        results.to_csv(OUT / f"{tag}cluster_choices.csv", index=False)
    summary(q, results)
