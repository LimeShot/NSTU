"""Fit equal-input gain predictors. Inference uses no validation scores."""
from pathlib import Path
import os
import sys

os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
import numpy as np
import pandas as pd
import torch
from torch import nn
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

OUT = Path(__file__).resolve().parent
KEY = ["half", "draw", "size", "pool", "n"]
ARMS = ["sparse_low", "sparse_high", "dense_low", "dense_high"]
PRE = "log_size n is_sparse high local r_density r_d_sd r_mix r_m_sd r_support r_div r_mass".split()
POST = "density d_sd mix m_sd support div near other margin_sd cover win shift logit2".split()
STATE = ["size", "n"]


class Compare(nn.Module):
    """Same encoder per alternative and a shared summary of its competitors."""
    def __init__(self, features):
        super().__init__()
        self.encoder = nn.Sequential(nn.Linear(features, 48), nn.GELU(),
                                     nn.Dropout(.10), nn.Linear(48, 24), nn.GELU())
        self.compare = nn.Sequential(nn.Linear(48, 32), nn.GELU(), nn.Linear(32, 1))

    def forward(self, x):
        h = self.encoder(x)
        context = h.mean(1, keepdim=True).expand_as(h)
        return self.compare(torch.cat([h, context], dim=2)).squeeze(-1)


def neural(train, y, test):
    # All four alternatives in each decision always stay together.
    x = torch.as_tensor(train, dtype=torch.float32).reshape(-1, 4, train.shape[1])
    target = torch.tensor(y, dtype=torch.float32).reshape(-1, 4)
    z = torch.as_tensor(test, dtype=torch.float32).reshape(-1, 4, test.shape[1])
    outputs = []
    for seed in (391, 771, 905):
        torch.manual_seed(seed)
        net = Compare(x.shape[2])
        opt = torch.optim.AdamW(net.parameters(), lr=.003, weight_decay=.02)
        for _ in range(45):
            for idx in torch.randperm(len(x)).split(128):
                err = net(x[idx]) - target[idx]
                # Squared error of pairwise gain differences plus level error.
                pair = err[:, :, None] - err[:, None, :]
                loss = err.square().mean() + .5 * pair.square().mean()
                opt.zero_grad(set_to_none=True)
                loss.backward()
                nn.utils.clip_grad_norm_(net.parameters(), 2.0)
                opt.step()
        net.eval()
        with torch.no_grad():
            outputs.append(net(z).numpy().ravel())
            assert torch.allclose(net(z.flip(1)).flip(1), net(z), atol=1e-5)
    return np.mean(outputs, axis=0)


def prepared(archive):
    if archive:
        files = sorted((OUT.parent / "Прогноз").glob("portions_*_*.csv"))
        df = pd.concat([pd.read_csv(p) for p in files], ignore_index=True)
        assert len(df) == 5400
        df = df.rename(columns={"fold": "half", "rep": "draw"})
        df["local"] = df.n * (df.arm == "sparse_low")
        df["fit_target"] = df.gain_i
    else:
        df = pd.read_csv(OUT / "portions.csv")
        assert len(df) == 6912
        df["local"] = 0  # common random histories, no targeted prior requests
        df["fit_target"] = df.gain
    assert not df.duplicated(KEY + ["arm"]).any()
    assert df.groupby(KEY).size().eq(6).all()
    df["log_size"] = np.log(df["size"])
    df["is_sparse"] = df.arm.str.startswith("sparse").astype(float)
    df["high"] = df.arm.str.endswith("high").astype(float)
    df["pos"] = df.arm.map({arm: i for i, arm in enumerate(ARMS)})
    return df.sort_values(KEY + ["pos"]).reset_index(drop=True)


def fit(train, test, archive):
    # Normalize the gain within each (size, history length) using training
    # values only. All methods see the same inputs and the same target scale.
    stats = train.groupby(STATE).fit_target.agg(["mean", "std"])
    tr = train.join(stats, on=STATE)
    te = test.join(stats, on=STATE)
    y = ((tr.fit_target - tr["mean"]) / tr["std"].clip(lower=.05)).to_numpy()
    average = train.groupby(STATE + ["arm"]).fit_target.mean().rename("fixed")
    out = test[KEY + ["arm", "gain"] + ([] if archive else ["gain_svm"])].copy()
    out = out.join(average, on=STATE + ["arm"])
    out["mean"] = te["mean"]
    out["zero"] = 0.
    post = PRE + POST + ([] if archive else ["agreement", "margin", "error"])
    for mode, cols in [("pre", PRE), ("post", post)]:
        scaler = StandardScaler()
        X = scaler.fit_transform(tr[cols])
        Z = scaler.transform(te[cols])
        reg = Ridge(alpha=15)
        trees = ExtraTreesRegressor(n_estimators=120, min_samples_leaf=8, random_state=178, n_jobs=1)
        gb = HistGradientBoostingRegressor(max_iter=100, learning_rate=.055, max_leaf_nodes=9,
                                           min_samples_leaf=20, l2_regularization=3,
                                           early_stopping=False, random_state=831)
        scores = {name: model.fit(X, y).predict(Z) for name, model in
                  [("ridge", reg), ("trees", trees), ("boost", gb)]}
        scores["net"] = neural(X, y, Z)
        for name, z in scores.items():
            out[f"{mode}_{name}"] = te["mean"] + te["std"].clip(lower=.05) * z
    assert out.notna().all().all()
    return out


def predict(df, archive):
    a = df[df.arm.isin(ARMS)].copy()
    output = []
    for (half, p), test in a.groupby(["half", "pool"]):
        # Legacy protocol: inner and outer labels on the same initial base.
        # New protocol: all real texts and one whole synthetic pool excluded.
        mask = a.half.eq(half) if archive else a.half.ne(half)
        train = a[mask & a.pool.ne(p)]
        assert set(train.pool).isdisjoint(test.pool)
        if not archive:
            assert set(train.half).isdisjoint(test.half)
        for part in (train, test):
            assert np.array_equal(part.pos.to_numpy().reshape(-1, 4),
                                  np.tile(np.arange(4), (len(part) // 4, 1)))
        output.append(fit(train, test, archive))
        print("held out", half, p, "decisions", len(test) // 4, flush=True)
    data = pd.concat(output).sort_index()
    assert data.index.equals(a.index)
    return data


if __name__ == "__main__":
    torch.set_num_threads(1)
    archive = "--archive" in sys.argv
    prefix = "archive_" if archive else ""
    with threadpool_limits(limits=1):
        df = prepared(archive)
        forecasts = predict(df, archive)
    forecasts.to_csv(OUT / f"{prefix}predictions.csv", index=False)
