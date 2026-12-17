"""Re-evaluate archived DeepSeek responses at equal generation and selection budgets."""
import os
os.environ.update(HF_HUB_OFFLINE="1", DISABLE_SAFETENSORS_CONVERSION="1",
                  TOKENIZERS_PARALLELISM="false", OPENBLAS_NUM_THREADS="1",
                  OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
from pathlib import Path
import sys
import json
import time
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import normalize
from sklearn.svm import LinearSVC

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))
from neural_pilot import data, MODEL, REV


def responses():
    source = OUT.parent / "Проверка"
    saved = pd.read_csv(source / "deepseek_eval.csv")
    items = []
    for path in sorted((source / "deepseek").glob("*.json")):
        rec = json.loads(path.read_text())
        if rec["arm"] not in ("random", "sparse"):
            continue
        assert rec["model"] == "deepseek/deepseek-v4-flash"
        for idx, item in zip(rec["anchors"], json.loads(rec["answer"])["items"], strict=True):
            items.append(dict(fold=rec["fold"], arm=rec["arm"], batch=rec["j"], anchor=idx,
                              label=rec["label"], text=item["text"].strip(),
                              aspect=item["aspect"].strip()))
    tab = pd.DataFrame(items).merge(saved, on=["fold","arm","batch","anchor","label"],
                                    validate="one_to_one")
    assert len(tab) == 180 and tab.text.nunique() == len(tab)
    assert (tab.groupby(["fold","arm","label"]).size() == 10).all()
    return tab


def vectors(inputs):
    import torch
    from transformers import AutoModel, AutoTokenizer
    torch.set_num_threads(5)
    model = AutoModel.from_pretrained(MODEL, revision=REV, add_pooling_layer=False,
                                      local_files_only=True, use_safetensors=False).eval()
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV, local_files_only=True)
    enc = tok(inputs, truncation=True, max_length=128, padding="max_length", return_tensors="pt")
    lens = enc.attention_mask.sum(1).numpy()
    order = np.argsort(lens, kind="stable")
    emb = np.zeros((len(inputs), 1024), dtype=np.float32)
    start = time.monotonic()
    with torch.inference_mode():
        for i in range(0, len(order), 48):
            ix = order[i:i+48]
            lim = int(lens[ix].max())
            mask = enc.attention_mask[ix, :lim]
            z = model(input_ids=enc.input_ids[ix, :lim], attention_mask=mask).last_hidden_state
            emb[ix] = ((z * mask[:, :, None]).sum(1) / mask.sum(1)[:, None]).numpy()
            if i % 480 == 0:
                print("encoded", i + len(ix), "of", len(inputs), round(time.monotonic()-start,1), flush=True)
    assert np.isfinite(emb).all()
    return emb


def run():
    df = responses()
    inputs, y, groups, src = data()
    real = np.flatnonzero(src == 0)
    assert np.array_equal(real, np.arange(4847))
    assert not set(groups[real]) & {" ".join(t.lower().split()) for t in df.text}
    synth = [f"Текст: {r.text}\nАспект: {r.aspect}" for r in df.itertuples()]
    feats = vectors(inputs[:len(real)] + synth)
    sy = df.label.to_numpy()
    splits = StratifiedGroupKFold(5, shuffle=True, random_state=123)
    results = []
    for fold, (tr, va) in enumerate(splits.split(real, y[real], groups[real])):
        if fold > 2:
            break
        rng = np.random.default_rng(42+fold)
        ids = np.concatenate([rng.choice(tr[y[tr] == c], 500, replace=False) for c in range(3)])
        part = df[df.fold == fold]
        assert set(part.anchor) <= set(ids) and all(y[part.anchor] == part.label)
        assert not set(groups[ids]) & set(groups[va])
        z = normalize(feats - feats[ids].mean(0))
        sims = z[len(real)+part.index.to_numpy()] @ z[ids].T
        near = np.argsort(-sims, axis=1)[:, :10]
        df.loc[part.index, "anchor_near"] = (ids[near] == part.anchor.to_numpy()[:, None]).any(1).astype(int)
        df.loc[part.index, "cpu10"] = np.take_along_axis(sims, near, 1)[:, -1]

        def score(take):
            clf = LinearSVC(dual=True, C=1, random_state=42, max_iter=5000)
            clf.fit(z[np.r_[ids, len(real)+take]], np.r_[y[ids], sy[take]])
            return 100 * f1_score(y[va], clf.predict(z[va]), average="macro")

        base = score(np.empty(0, dtype=int))
        for prompt, sub in part.groupby("arm"):
            sets = np.stack([sub.index[sub.label == c].to_numpy() for c in range(3)])
            d = df.density10.to_numpy()[sets]
            best = np.take_along_axis(sets, np.argsort(d, axis=1, kind="stable")[:, :5], 1)
            draws = [("sparse", 0, best), ("all", 0, sets)]
            rand = np.random.default_rng(9740 + fold)
            for rep in range(10):
                order = np.stack([rand.permutation(ix) for ix in sets])
                draws += [("random", 2*rep, order[:, :5]), ("random", 2*rep+1, order[:, 5:])]
            for mode, rep, draw in draws:
                take = np.sort(draw.ravel())
                assert (np.bincount(sy[take]) == len(take)//3).all()
                r = df.loc[take]
                results.append(dict(fold=fold, prompt=prompt, selection=mode, rep=rep,
                                    count=len(take), base=base, f1=score(take),
                                    sparse_pct=100*r.sparse10.mean(), near_pct=100*r.anchor_near.mean(),
                                    old_gain_all=sub.gain.iloc[0]))
    print("density correlation", df.cpu10.corr(df.density10), flush=True)
    df.drop(columns=["text","aspect"]).to_csv(OUT/"neighbours.csv", index=False, float_format="%.8f")
    pd.DataFrame(results).to_csv(OUT/"generation.csv", index=False, float_format="%.8f")


def report():
    table = pd.read_csv(OUT/"generation.csv")
    assert len(table) == 132 and not table.duplicated(["fold","prompt","selection","rep"]).any()
    assert table.groupby("fold").base.nunique().eq(1).all()
    assert table.groupby(["fold","prompt","selection"]).size().unstack().eq(
        pd.Series({"all": 1, "random": 20, "sparse": 1})).all().all()
    tab = table.groupby(["fold","prompt","selection"]).mean().drop(columns="rep").reset_index()
    rnd = tab[(tab.prompt == "random") & (tab.selection == "random")].set_index("fold").f1
    tab["gain"] = tab.f1 - tab.base
    tab["vs_random15"] = (tab.f1 - tab.fold.map(rnd)).where(tab["count"] == 15)
    print(tab.round(4).to_string(index=False))
    print(tab.groupby(["prompt","selection"])[["f1","sparse_pct","near_pct","gain","vs_random15"]].mean())
    tab.to_csv(OUT/"generation_summary.csv", index=False, float_format="%.6f")

    # Keep the direction explicit: the seed is a neighbour of the output.
    # This is not a test of the reverse relation or of semantic equivalence.
    df = pd.read_csv(OUT/"neighbours.csv")
    by_label = df.groupby(["fold","arm","label"])
    assert len(df) == 180 and by_label.size().eq(10).all()
    rank = by_label.density10.rank(method="first")
    original = rank <= 5
    recovered = by_label.cpu10.rank(method="first") <= 5
    df["both"] = df.sparse10 * df.anchor_near
    print("density correlation", df.cpu10.corr(df.density10),
          "selection overlap", (original & recovered).sum(), "of", original.sum())
    counts = []
    for mode, subset in [("all", df), ("sparse", df[original])]:
        r = subset.groupby(["fold","arm"]).agg(
            n=("label", "size"), sparse_count=("sparse10","sum"),
            near_count=("anchor_near","sum"), both_count=("both","sum"))
        counts.append(r.astype(int).reset_index().rename(columns={"arm": "prompt"}).assign(selection=mode))
    hits = pd.concat(counts, ignore_index=True)
    audit = tab.merge(hits, on=["fold","prompt","selection"], validate="one_to_one")
    assert len(audit) == 12 and (audit["count"] == audit.n).all()
    for field in ("sparse", "near"):
        assert np.allclose(audit[field + "_pct"], 100*audit[field + "_count"]/audit.n)
    hits.to_csv(OUT/"coverage.csv", index=False)
    print(hits.groupby(["prompt","selection"])[["n","sparse_count","near_count","both_count"]].sum())
    # Post hoc sensitivity to the accepted fraction. No new classifier fits.
    budget = []
    for quota in range(1, 11):
        counts = df[rank <= quota].groupby(["fold", "arm"]).agg(
            n=("label", "size"), sparse_count=("sparse10", "sum"))
        assert counts.n.eq(3*quota).all()
        budget.append(counts.astype(int).reset_index().assign(accepted_per_label=quota))
    pd.concat(budget, ignore_index=True).to_csv(OUT/"budget.csv", index=False)
    pair = tab[tab["count"] == 15].pivot(index="fold", columns=["prompt","selection"], values="f1")
    diff = pd.DataFrame({p: pair[p,"sparse"] - pair[p,"random"] for p in ["random","sparse"]})
    diff["interaction"] = diff["sparse"] - diff["random"]
    diff.to_csv(OUT/"interaction.csv", float_format="%.6f")
    print(diff.round(5))


if __name__ == "__main__":
    if "--summary" not in sys.argv:
        run()
    report()
