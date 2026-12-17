"""Independent checks for the ranking, effect counts, and the CLI."""
from design_news import (HERE, rows_and_split, DRAWS, OUT, digest)
from diagnose import predict
from outcomes import verify
from pathlib import Path
import numpy as np
import pandas as pd
import subprocess
import sys
import tempfile


def cli(data):
    rows,t,h,s,_ = data
    with tempfile.TemporaryDirectory() as path:
        root = Path(path)
        files = [root/(name+".tsv") for name in ("real","synth","pool")]
        for f,ids in zip(files,[h[:12],s[:12],t[:16]]):
            pd.DataFrame([{k:rows[i][k] for k in ("text","target")} for i in ids]).to_csv(
                f,sep="\t",index=False)
        for mode in ("char","vector"):
            out = root/(mode+".tsv")
            subprocess.run([sys.executable,"-B",HERE/"rank.py",*files,out,"--mode",mode],check=True)
            tab = pd.read_csv(out,sep="\t")
            assert tab.row.nunique()==16 and np.array_equal(tab["rank"],np.arange(1,17))
            assert tab.score.is_monotonic_decreasing and tab.selected.sum()==4


def check():
    exp = verify()
    data = rows_and_split()
    rows,t,h,s,_ = data
    if (HERE/"vectors.npy").is_file():
        recalc = predict(data,np.load(HERE/"vectors.npy"))
        pre = pd.read_csv(HERE/"before.csv")
        assert list(pre)==list(recalc)
        for column in pre:
            if pre[column].dtype.kind=="f":
                assert np.allclose(pre[column],recalc[column],atol=1e-8)
            else:
                assert np.array_equal(pre[column],recalc[column])
    print("Ranking and hashes verified",exp,flush=True)
    cli(data)
    print("CLI passed",flush=True)
    if "--cli" in sys.argv:
        return
    pre = pd.read_csv(HERE/"before.csv")
    mask = pre.rank_vector.to_numpy()<=536
    assert mask.sum()==536
    gold = np.array([a["y"] for a in rows_and_split(reveal=True)[0]])[t]
    totals = np.zeros(len(t),int)
    all_changes = np.zeros(len(t),int)
    for draw in DRAWS:
        labels = {}
        for arm in "RNPS":
            with np.load(OUT/f"{draw}_{arm}.npz") as r:
                assert r["exp"]==exp
                labels[arm] = r["logits"].argmax(axis=1)
        for arm,c in [("N",2),("P",1)]:
            totals += (gold==0)&(labels["R"]==0)&(labels[arm]==c)
            all_changes += (labels["R"]==gold)&(labels[arm]!=gold)
    groups = pd.read_csv(HERE/"groups.csv").query('dataset=="news_neural" and draw=="all"')
    for name,idx in [("overall",np.ones(len(t),bool)),("chosen",mask),("rest",~mask)]:
        row = groups[groups.group==name].iloc[0]
        assert row.hits==totals[idx].sum() and row.affected==(totals[idx]>0).sum()
        assert row.new==all_changes[idx].sum()
    print("Replicated directly from logits",totals[mask].sum(),"/",totals.sum(),
          "individual texts",(totals[mask]>0).sum(),"/",(totals>0).sum())
    print("PASS")


if __name__=="__main__":
    check()
