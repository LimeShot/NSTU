"""Additional controls on fixed representations, using the same real texts and candidate draws."""
from selection import ROOT, Dataset, REPS, quantiles
from metrics import stats
from probes import train
from sklearn.preprocessing import normalize
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import multiprocessing as mp
import numpy as np
import pandas as pd


def selection_info(data, arms, scores, fold, rep, source):
    rows = []
    base = arms["real"]
    target = scores[base[data.y[base] == 2]]
    pool = data.indices(fold, source, 2)
    chosen = arms["selected"][len(base):]
    for arm, ids in arms.items():
        if arm == "real":
            continue
        extra = ids[len(base):]
        assert len(extra) == 300 and np.all(data.y[extra] == 2)
        assert np.isin(extra, pool).all() if arm != "repeat" else np.isin(extra, base).all()
        dist = np.sqrt(np.mean((np.sort(scores[extra]) - quantiles(target, len(extra)))**2))
        info = [data.rows[i]["match"] for i in extra]
        rows.append(dict(fold=fold, rep=rep, source=source, arm=arm, rmse=dist,
                         human=target.mean(), score=scores[extra].mean(), pool=scores[pool].mean(),
                         overlap=len(np.intersect1d(extra, chosen)),
                         words=np.mean([r[3] for r in info]), per=np.mean([r[2] == "PER" for r in info]),
                         twitter=np.mean([r[1] == "twitter" for r in info])))
    assert rows[0]["arm"] == "random" and rows[1]["arm"] == "selected"
    assert all(rows[1]["rmse"] <= r["rmse"] + 1e-10 for r in rows if r["arm"] != "repeat")
    return rows


def compute(task):
    scenario, source, fold, rep = task
    arms, scores = data.sample(fold, rep, source, scenario, controls=True)
    tests = data.tests(fold)
    info = (selection_info(data, arms, scores, fold, rep, source) if scenario == "scarce" else [])
    out = []
    for arm, ids in arms.items():
        x = data.x[ids]
        center = x.mean(axis=0)
        clf = train(normalize(x - center), data.y[ids])
        p = clf.predict_proba(normalize(data.x[tests] - center))
        out.append(dict(scenario=scenario, source=source, fold=fold, rep=rep, arm=arm, n_train=len(ids),
                        **stats(data, fold, tests, p, focus=(1 if scenario == "mirror" else 2))))
    return out, info


if __name__ == "__main__":
    data = Dataset()
    jobs = list(product(("scarce", "mirror", "natural"), (1, 2), range(4), range(REPS)))
    records, checks = [], []
    with ProcessPoolExecutor(max_workers=3, mp_context=mp.get_context("fork")) as workers:
        for i, (result, info) in enumerate(workers.map(compute, jobs), 1):
            records.extend(result)
            checks.extend(info)
            if i % 12 == 0:
                print(i, "of", len(jobs), flush=True)
                pd.DataFrame(records).to_csv(ROOT / "linear.partial.tmp", index=False, float_format="%.8f")
    (ROOT / "linear.partial.tmp").replace(ROOT / "linear.csv")
    pd.DataFrame(checks).to_csv(ROOT / "selection.csv", index=False, float_format="%.8f")
    print(pd.DataFrame(records).groupby(["source", "scenario", "arm"]).macro.mean().unstack().round(3))
