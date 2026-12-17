"""Verify the composition of each run and align it to the old linear experiment."""
import sys
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score
from threadpoolctl import threadpool_limits
from train import OUT, SEEDS, ARMS, prepare


def verify():
    _, labels, variants, meta = prepare()
    sizes = [225] if "--small" in sys.argv else list(SEEDS)
    if not (OUT / "scores.csv").exists() and "--small" not in sys.argv:
        raise RuntimeError("Run summary.py after completing training first")
    saved = pd.read_csv(OUT / "scores.csv") if (OUT / "scores.csv").exists() else None
    old = {}
    for split, name in enumerate(("decision", "additional")):
        t = pd.read_csv(OUT.parent/f"{name}.csv")
        # Preserve the order of the 20 random draws in decision.py.
        old[split] = t[t.extra.isin([0, 180])]
    aligned, matched = [], []
    for size in sizes:
        for j, seed in enumerate(SEEDS[size]):
            by_arm = variants[size, seed]
            reference = labels[by_arm["repeat"]]
            signatures = set()
            for arm in ARMS:
                train = by_arm[arm]
                if arm != "base":
                    assert np.array_equal(reference, labels[train])
                    assert np.bincount(labels[train[size:]]).tolist() == [60, 60, 60]
                with np.load(OUT / "runs" / f"{size}_{seed}_{arm}.npz") as r:
                    assert all(np.array_equal(r[k], v) for k, v in meta.items())
                    assert np.array_equal(train, r["train"])
                    assert r["pred"].shape == r["y"].shape and np.isin(r["pred"], [0, 1, 2]).all()
                    signatures.add(str(r["signature"]))
                    for split, linear in old.items():
                        i = meta["split"] == split
                        n = int(i.sum())
                        actual = f1_score(r["y"][i], r["pred"][i], average="macro") * 100
                        if saved is not None:
                            ref = saved[(saved["size"] == size) & (saved.seed == seed)
                                        & (saved.arm == arm) & (saved.validation == n)]
                            assert len(ref) == 1 and np.isclose(ref.macro_f1.iloc[0], actual, atol=1e-8, rtol=0)
                        if arm == "repeat":
                            continue
                        policy = "closer" if arm == "first" else arm
                        row = linear[(linear["size"] == size) & (linear.policy == policy)].iloc[j if arm == "random" else 0]
                        aligned.append(dict(size=size, seed=seed, validation=n, arm=arm,
                                            ridge=row.ridge, svm=row.svm, full=actual))
            assert len(signatures) == 1
            for other in ("direct", "random"):
                shared = int((by_arm[other][size:] == by_arm["first"][size:]).sum())
                matched.append(dict(size=size, seed=seed, reference=other, matching_answers=shared,
                                    changed_answers=180-shared))
    df = pd.DataFrame(aligned)
    matches = pd.DataFrame(matched)
    print("Scores paired with the original frozen classifiers")
    print(df.groupby(["size", "validation", "arm"])[["ridge", "svm", "full"]].mean().round(3))
    print("Different response indices out of 180")
    print(matches.groupby(["size","reference"]).changed_answers.agg(["mean","min","max"]))
    if "--small" not in sys.argv:
        df.to_csv(OUT / "aligned.csv", index=False)
        matches.to_csv(OUT / "matches.csv", index=False)
        assert len(saved) == 80 and len(df) == 64
        print("Verified 40 training sets, 80 macro-F1 values and 64 matches to previous scores.")


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        verify()
