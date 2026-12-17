"""Diagnose remaining origin cues with two neutral-only detectors. Exploratory frozen-model refinements."""
from selection import Dataset, ROOT, REPS, assign, quantiles
from probes import train
from metrics import stats
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import normalize
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist
from itertools import product
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import numpy as np
import pandas as pd


def detect(train_x, test_x, y):
    clf = LogisticRegression(C=5, class_weight="balanced", max_iter=600, tol=1e-6)
    return clf.fit(train_x, y).decision_function(test_x)


def diagnose(job):
    source, fold, rep = job
    arms, score = data.sample(fold, rep, source)
    base = arms["real"]
    real = base[data.y[base] == 2]
    ref = np.r_[base[data.y[base] == 0], data.indices(fold, source, 0)]
    pool = data.indices(fold, source, 2)
    assert np.all(data.fold[ref] != fold) and not data.y[ref].any()
    assert len(real) == 100 and len(pool) == 1125 and len(ref) == 1525
    use = np.r_[ref, real, pool]
    y = (data.src[ref] == source).astype(int)
    z = normalize(data.x[use] - data.x[ref].mean(axis=0))
    emb = detect(z[:len(ref)], z, y)
    bow = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3,
                          max_features=50000, sublinear_tf=True)
    tf = bow.fit_transform([data.rows[i]["text"] for i in ref])
    char = detect(tf, bow.transform([data.rows[i]["text"] for i in use]), y)
    vec = np.column_stack((score[use], emb, char))
    vec /= vec[:len(ref)].std(axis=0)
    human = vec[len(ref):len(ref)+len(real)]
    cand = vec[-len(pool):]
    j = assign(quantiles(human[:, 1], 300), cand[:, 1])
    row, k = linear_sum_assignment(cdist(human.repeat(3, axis=0), cand, metric="sqeuclidean"))
    assert np.array_equal(row, np.arange(300))
    test = data.tests(fold)
    out = []
    for arm, extra in [("random", arms["random"][900:]), ("selected", arms["selected"][900:]),
                       ("detector", pool[j]), ("joint", pool[k])]:
        assert len(np.unique(extra)) == 300 and np.isin(extra, pool).all()
        group = cand[np.searchsorted(pool, extra)]
        train_ids = np.r_[base, extra]
        x = data.x[train_ids]
        center = x.mean(axis=0)
        clf = train(normalize(x-center), data.y[train_ids])
        p = clf.predict_proba(normalize(data.x[test]-center))
        info = dict(arm=arm, source=source, fold=fold, rep=rep, **stats(data, fold, test, p))
        for dim, name in [(1, "emb"), (2, "char")]:
            x0, x1 = human[:, dim], group[:, dim]
            info[name+"_passing"] = (cand[:, dim] <= 0).sum()
            info[name+"_false"] = 100 * (x0 > 0).mean()
            info[name+"_detected"] = 100 * (x1 > 0).mean()
            info[name+"_auc"] = roc_auc_score(np.r_[np.zeros(len(x0)), np.ones(len(x1))], np.r_[x0, x1])
        out.append(info)
    return out


if __name__ == "__main__":
    data = Dataset()
    jobs = list(product((1, 2), range(4), range(REPS)))
    with ProcessPoolExecutor(max_workers=3, mp_context=mp.get_context("fork")) as workers:
        frame = pd.DataFrame([r for result in workers.map(diagnose, jobs) for r in result])
    ref = pd.read_csv(ROOT / "linear.csv")
    keys = ["source", "fold", "rep", "arm"]
    old = ref[(ref.scenario == "scarce") & ref.arm.isin(["random", "selected"])]
    new = frame[frame.arm.isin(["random", "selected"])]
    assert np.allclose(old.sort_values(keys).macro, new.sort_values(keys).macro, rtol=0, atol=1e-4)
    frame.to_csv(ROOT / "diagnostics.csv", index=False, float_format="%.8f")
    cols = ["macro", "f_neg", "gap", "gap_v2", "emb_passing", "emb_false", "emb_detected",
            "emb_auc", "char_passing", "char_false", "char_detected", "char_auc"]
    print(frame.groupby(["source", "arm"])[cols].mean().round(3).to_string())
