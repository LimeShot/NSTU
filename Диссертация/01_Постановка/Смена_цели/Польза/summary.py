"""Evaluate validation-locked choices on different texts. Re-use each sampled text across all fits."""
from analysis import (HERE, RUNS, MIX, ARMS, MAIN, N, TOL_FALSE, TOL_F1, dataset, read,
                      load_runs, macro, metrics, select, choose_rows)
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from threadpoolctl import threadpool_limits

BOOT = 5000
METRICS = ("diff","false_diff","macro","both","same","swap","pos","neg","change",
           "dist12_diff","dist12_same","dist24_diff","dist24_same","proj_diff")


def lock(m, r):
    validation = metrics(m, r, 0)
    expected = choose_rows(validation)
    observed = pd.read_csv(HERE/"selection.csv")
    pd.testing.assert_frame_equal(observed, expected, check_exact=False, atol=1e-10, rtol=0.)
    return validation, select(validation)[1]


def resample(m, r, n=BOOT):
    """Sample intact control texts, including all their labelled entities."""
    k = m["split"] == 1
    _, groups = np.unique(m["group"][k], return_inverse=True)
    total = int(groups.max())+1
    idx = np.full(len(k), -1)
    idx[k] = groups
    assert total == 2174
    rng = np.random.default_rng(8151927)
    weights = rng.multinomial(total, np.full(total, 1./total), size=n).astype(np.float32)
    y = m["y"]
    pred = r["logits"].argmax(-1)
    shape = pred.shape[:2]
    # One row per real text, one column per model and confusion-matrix cell.
    votes = np.eye(9,dtype=np.float32)[3*y[k]+pred[..., k]].transpose(2,0,1,3)
    counts = np.zeros((total,*shape,9), np.float32)
    np.add.at(counts, groups, votes)
    boot_cm = (weights @ counts.reshape(total,-1)).reshape(n,*shape,3,3)
    b = dict(macro=macro(boot_cm.astype(float)))
    p = m["pairs"]
    use = k[p[:, 0]]
    exact = (pred[..., p] == y[p]).all(-1)
    changed = pred[..., p[:,0]] != pred[..., p[:,1]]
    swapped = (pred[..., p] == y[p[:,::-1]]).all(-1)
    for group in ("diff","same","both","pos","neg"):
        pick = use & m["masks"][group]
        cols = idx[p[pick, 0]]
        assert (cols >= 0).all() and len(set(cols)) == len(cols)
        w = weights[:,cols].astype(float)
        assert w.sum(1).min() > 0
        w /= w.sum(1,keepdims=True)
        def aggregate(x):
            return (w @ x[...,pick].reshape(-1,len(cols)).T).reshape(n,*shape)
        b[group] = 100*aggregate(exact)
        if group in ("same","diff"):
            b["false_diff" if group=="same" else "change"] = 100*aggregate(changed)
            for metric in ("dist12","dist24"):
                b[f"{metric}_{group}"] = aggregate(r[metric])
        if group=="diff":
            b["swap"] = 100*aggregate(swapped)
        if group in ("diff","pos","neg"):
            b["proj_"+group] = aggregate(r["proj"])
    return b


def compare(values, boot, policy):
    which = {arm:np.full(N,j) for j,arm in enumerate(ARMS)}
    which.update(policy)
    reps = np.arange(N)
    rows = []
    def record(a, b, name, effect, sample):
        assert effect.shape == (N,) and sample.shape[1:] == (N,)
        lod, hid = np.quantile(sample.mean(1), [.025,.975])
        rows.append(dict(method=a,reference=b,metric=name,delta=effect.mean(),low=lod,high=hid,
                         series0=effect[:3].mean(),series1=effect[3:].mean(),
                         higher=(effect>1e-9).sum(),lower=(effect< -1e-9).sum(),
                         equal=(abs(effect)<=1e-9).sum()))
    for a,b in (("chosen","uniform"),("chosen","single"),("chosen","repeat"),
                ("transfer","uniform"),("weak","uniform"),("uniform","single"),
                ("uniform","repeat"),("single","repeat"),("different","same"),
                ("different","uniform"),("0+","uniform"),("0-","uniform"),("+-","uniform")):
        def delta(mat, key):
            return mat[key][..., reps, which[a]] - mat[key][..., reps, which[b]]
        for key in METRICS:
            record(a,b,key,delta(values,key),delta(boot,key))
        if a in policy and b=="uniform":
            def targeted(mat):
                return np.where(policy["weak"]==1,delta(mat,"pos"),delta(mat,"neg"))
            record(a,b,"weak_group",targeted(values),targeted(boot))
    # Symmetric comparison from the old SVM pilot, NOT a deployable policy.
    for prefix in ("","proj_"):
        def matched(mat):
            pos = mat[prefix+"pos"][...,1]-mat[prefix+"pos"][...,2]
            neg = mat[prefix+"neg"][...,2]-mat[prefix+"neg"][...,1]
            return {"pos":pos,"neg":neg,"average":(pos+neg)/2}
        point, samples = matched(values), matched(boot)
        for key in point:
            record("match","opposite",prefix+key,point[key],samples[key])
    return pd.DataFrame(rows)


def detailed(m, r, policy, parts):
    rows = []
    for split, vals in zip(("val","control"),parts):
        for rep in range(N):
            choices = {arm:j for j,arm in enumerate(ARMS)}
            choices.update({k:v[rep] for k,v in policy.items()})
            for name,j in choices.items():
                scores = {k:v[rep,j] for k,v in vals.items()}
                scores["weak_group"] = scores["pos" if policy["weak"][rep]==1 else "neg"]
                rows.append(dict(split=split, rep=rep, series=rep//3, seed=m["seeds"][rep],
                                 method=name, arm=ARMS[j], **scores))
    df = pd.DataFrame(rows)
    df.to_csv(HERE/"scores.csv",index=False)
    grouped = df.groupby(["split","method"], sort=False)[[*MAIN,"change","weak_group"]].mean()
    grouped.to_csv(HERE/"means.csv")
    print(grouped.loc["control"].round(3).to_string())
    print(df[(df.split=="control") & df.method.isin(["uniform","chosen","weak","transfer"])]
          [["rep","method","arm","diff","false_diff","macro","both","weak_group"]].round(3).to_string(index=False))
    return df


def geometry(m, df):
    base = read(RUNS/"before.npz")
    assert base["design"] == m["signature"]
    u = m["split"][m["pairs"][:, 0]]==1
    d = m["masks"]["diff"]
    start = {}
    for layer in ("dist12","dist24"):
        start[layer+"_diff"] = base[layer][u & d].mean()
        start[layer+"_same"] = base[layer][u & ~d].mean()
        start["auc_"+layer] = roc_auc_score(d[u],base[layer][u])
    cols = list(start) + ["proj_diff","proj_fixed_w_diff","proj_fixed_z_diff"]
    tab = df[df.split=="control"].groupby("method", sort=False)[cols].mean()
    # Split the difference from uniform symmetrically between the head input and its normal.
    ref = tab.loc["uniform","proj_diff"]
    tab["input_contribution"] = ((tab.proj_fixed_w_diff-ref)+(tab.proj_diff-tab.proj_fixed_z_diff))/2
    tab["normal_contribution"] = ((tab.proj_fixed_z_diff-ref)+(tab.proj_diff-tab.proj_fixed_w_diff))/2
    assert np.allclose(tab.input_contribution+tab.normal_contribution, tab.proj_diff-ref)
    tab = pd.concat([pd.DataFrame([start],index=["pretrained"]), tab])
    tab.to_csv(HERE/"geometry.csv",index_label="method")
    print(tab.round(5).to_string())


def main():
    m = dataset()
    r = load_runs(m)
    val, policy = lock(m, r)
    ctrl = metrics(m, r, 1)
    df = detailed(m, r, policy, (val, ctrl))
    with threadpool_limits(limits=1):
        boot = resample(m,r)
    diffs = compare(ctrl, boot, policy)
    diffs.to_csv(HERE/"contrasts.csv",index=False)
    print(diffs[diffs.metric.isin(["diff","false_diff","macro","both","average","weak_group"])].round(3).to_string(index=False))
    sel = diffs[(diffs.method=="chosen") & (diffs.reference=="uniform")].set_index("metric")
    main_effect = sel.loc["diff"]
    passed = (main_effect.delta >= 1 and main_effect.higher >= 4
              and min(main_effect.series0,main_effect.series1)>0
              and sel.loc["macro","delta"] >= -TOL_F1 and sel.loc["false_diff","delta"] <= TOL_FALSE)
    print("Predefined criterion met:", bool(passed))
    print("Training and inference seconds",r["seconds"].sum())
    geometry(m,df)


if __name__ == "__main__":
    main()
