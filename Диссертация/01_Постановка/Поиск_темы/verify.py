"""Reproduce the primary comparison and classification metrics without the API."""
from pathlib import Path
import re
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

OUT = Path(__file__).resolve().parent


def verify():
    for path in OUT.glob("*.md"):
        for link in re.findall(r"\]\(([^)]+)\)", path.read_text()):
            if not link.startswith(("http://", "https://")):
                assert (OUT/link).is_file(), (path, link)
    stats = pd.read_csv(OUT/"deepseek_usage.csv")
    assert len(stats) == 90 and stats.request.nunique() == 45
    assert stats.groupby("request").size().eq(2).all() and stats.finish.eq("stop").all()
    assert stats.model.eq("deepseek/deepseek-v4.1-flash-1017").all()
    assert abs(stats.cost.sum()-.006317404) < 1e-10
    assert tuple(stats[["tokens_in", "tokens_out"]].sum()) == (40038, 25017)
    summary = pd.read_csv(OUT/"deepseek.csv").set_index(["label", "row"])
    obs = pd.read_csv(OUT/"deepseek_items.csv")
    assert len(obs) == 450 and obs.anchor.nunique() == 225
    assert obs.name.sum() == 446 and not obs["copy"].any() and not obs.val.any()
    assert obs.groupby("anchor").pos.nunique().eq(1).all()
    pivot = obs.pivot(index=["label", "row", "pos"], columns="method", values="own")
    delta = (pivot.deepseek0 - pivot.deepseek1).unstack("pos")
    rest = delta.iloc[:, 1:].mean(axis=1)*np.sign(delta[0])
    assert np.allclose(rest, summary.own, atol=1e-6)
    strongest = delta[0].abs().nlargest(15).index
    assert set(strongest) == set(summary[summary["rank"]<=15].index)
    assert (rest.loc[strongest] > 0).sum() == 12 and (rest > 0).sum() == 30
    factor = np.mean(delta.sum(axis=1)**2)/np.mean((delta**2).sum(axis=1))
    assert abs(factor-2.1192) < .0001
    print("DeepSeek", len(obs), "items, cost", stats.cost.sum(), "wins", (rest > 0).sum(),
          "top wins", (rest.loc[strongest] > 0).sum(), "multiplier", round(factor, 4))
    seen = set()
    for name in ("decision", "additional"):
        results = pd.read_csv(OUT/f"{name}.csv")
        with np.load(OUT/f"{name}_predictions.npz") as doc:
            ids, pred, y = doc["ids"], doc["preds"], doc["y"]
            assert pred.shape == (len(results), 2, len(ids)) and not seen.intersection(ids)
            seen.update(ids)
            scores = [[100*f1_score(y, p, average="macro") for p in pair] for pair in pred]
            assert np.allclose(scores, results[["ridge", "svm"]], rtol=0, atol=1e-8)
        bounds = pd.read_csv(OUT/f"{name}_intervals.csv")
        for row in bounds.itertuples():
            part = results[(results["size"] == row.size) & (results.extra == row.extra)]
            avg = part.groupby("policy")[row.classifier].mean()
            assert np.isclose(avg.closer-avg[row.other], row.delta)
        if name == "additional":
            diff = bounds[bounds.other=="random"]
            assert ((diff.low < 0) & (diff.high > 0)).all()
        print(name, len(ids), "pairs,", 2*len(results), "macro-F1 scores verified")


if __name__ == "__main__":
    verify()
