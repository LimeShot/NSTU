"""Post hoc check. A favorable logit displacement need not cross a decision boundary."""
import numpy as np
import pandas as pd
from analysis import ARMS, HERE, N, dataset, load_runs
from summary import lock


def run():
    m = dataset()
    r = load_runs(m)
    _, policy = lock(m,r)
    scores = pd.read_csv(HERE/"scores.csv")
    pairs = m["pairs"]
    ctrl = m["split"][pairs[:,0]]==1
    records = []
    for group in ("diff","pos","neg"):
        pick = ctrl & m["masks"][group]
        p = pairs[pick]
        left, right = p.T
        i,j = m["y"][p].T
        assert np.all(i!=j)
        for rep in range(N):
            choices = {name:k for k,name in enumerate(ARMS)}
            choices.update({k:v[rep] for k,v in policy.items()})
            for name, k in choices.items():
                z = r["logits"][rep,k].astype(float)
                a = z[left,i]-z[left,j]
                b = z[right,j]-z[right,i]
                correct = (z.argmax(-1)[p]==m["y"][p]).all(1)
                directional = a+b>0
                crossed = (a>0)&(b>0)
                assert np.all(~crossed | directional)
                assert np.all(~correct | ((a>=0)&(b>=0)))
                proj = r["proj"][rep,k,pick]
                ref = scores[(scores.split=="control")&(scores.rep==rep)&(scores.method==name)]
                assert np.isclose(100*correct.mean(), ref[group].item())
                records.append(dict(rep=rep, method=name, group=group, count=len(p), avg_proj=proj.mean(),
                                    directed=100*directional.mean(), correct_sides=100*crossed.mean(),
                                    lost_third=100*(crossed & ~correct).mean(),
                                    tied_but_correct=100*(correct & ~crossed).mean(), exact=100*correct.mean()))
    df = pd.DataFrame(records)
    avg = df.groupby(["group","method"],sort=False).mean().drop(columns="rep")
    assert np.allclose(avg.exact,avg.correct_sides - avg.lost_third + avg.tied_but_correct)
    avg.to_csv(HERE/"boundaries.csv")
    print(avg.loc["diff"].round(3).to_string())


if __name__ == "__main__":
    run()
