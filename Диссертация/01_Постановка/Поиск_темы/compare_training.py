"""Reproduce the paper's real-only splits and compare validation scores offline."""
import json
import os
from pathlib import Path
import sys

os.environ.update(HF_HUB_OFFLINE="1", HF_DATASETS_OFFLINE="1", DISABLE_SAFETENSORS_CONVERSION="1")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(ROOT / "Paper"))

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score
from sklearn.preprocessing import normalize
from sklearn.svm import LinearSVC
from threadpoolctl import threadpool_limits
from forecast_data import Fast, design
from neural_pilot import CACHE, DATA, MODEL, data
from models.train_ruroberta_synthetic import load_dataset, split_real_train, sample_per_label


def compare():
    paper = ROOT / "Диссертация/03_Статья/results/per_seed/repeated"
    df = load_dataset(DATA / "train_no_test_overlap.jsonl", "real_train", True, True)
    df["idx"] = np.arange(len(df))
    inputs, y, groups, src = data()
    real = np.flatnonzero(src == 0)
    assert np.array_equal(real, df.idx) and np.array_equal(y[real], df.label)
    raw = np.load(CACHE / "emb.npy", mmap_mode="r")[real]
    # The paper normalizes whitespace in the aspect as well as in the text.
    # Re-encode the single affected row without mutating the shared cache.
    changed = np.flatnonzero(df.input_text.to_numpy() != np.asarray(inputs[:len(real)]))
    if len(changed):
        assert all(" ".join(inputs[i].split()) == " ".join(df.input_text[i].split()) for i in changed)
        from collect import encoder
        raw[changed] = encoder()(df.iloc[changed].rename(columns={"aspect": "target"}))
        print("Re-encoded rows with normalized whitespace:", len(changed))
    rows = []
    for seed in [1, 2, 3, 4, 42]:
        run = paper / "lowres_1to1" / f"seed_{seed}"
        config = json.loads((run / "run_config.json").read_text())
        assert config["seed"] == seed and config["model_name"] == MODEL
        assert config["max_length"] == 128 and config["input_format"] == "text+aspect"
        tr, va = split_real_train(df, config["val_size"], seed)
        val = va.idx.to_numpy()
        ids = sample_per_label(tr, config["limited_real_per_label"], seed)
        assert len(val) == 728 and len(ids) == 1500
        saved = pd.read_csv(run / "results.csv").set_index("scenario").loc["real500"]
        assert saved.train_size == len(ids) and saved.validation_size == len(val)
        assert np.bincount(y[ids.idx]).tolist() == [500, 500, 500]
        for n in (150, 225, 1500):
            # The two smaller controls are nested draws, not the pilot source texts.
            train = (ids if n == 1500 else sample_per_label(ids, n//3, seed)).idx.to_numpy()
            assert not set(train).intersection(val)
            x = normalize(raw - raw[train].mean(axis=0))
            d = design(x)
            ridge = (d[val] @ Fast(d, y[real], train, val).w).argmax(1)
            svm = LinearSVC(dual=True, C=1, random_state=42, max_iter=3000).fit(x[train], y[train])
            rows.append(dict(seed=seed, n=n, validation=len(val),
                             shared_text_rows=np.isin(groups[val], groups[train]).sum(),
                             ridge_val=100*f1_score(y[val], ridge, average="macro"),
                             svm_val=100*f1_score(y[val], svm.predict(x[val]), average="macro"),
                             paper_full_val=100*saved.val_macro_f1 if n == 1500 else None,
                             paper_full_test=100*saved.test_macro_f1 if n == 1500 else None))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    path = HERE / "compare_training.csv"
    if "--summary" in sys.argv:
        results = pd.read_csv(path)
    else:
        with threadpool_limits(limits=1):
            results = compare()
        results.to_csv(path, index=False)
    print(results.round(3).to_string(index=False))
    print(results.groupby("n").mean().round(4).to_string())
