"""Metrics on held-out texts. Columns suffixed by v2 refer to neutral pairs from the second pool."""
import numpy as np


def stats(data, fold, test_ids, probs, focus=2):
    assert np.isfinite(probs).all() and np.allclose(probs.sum(1), 1, atol=1e-5)
    assert np.array_equal(test_ids, data.tests(fold))
    d = data.eval[fold]
    truth = data.y[d["real"]]
    real = probs[np.searchsorted(test_ids, d["real"])]
    pred = real.argmax(1)
    cm = np.bincount(3 * truth + pred, minlength=9).reshape(3, 3)
    f = 200 * cm.diagonal() / (cm.sum(0) + cm.sum(1))
    out = dict(n=len(truth), macro=f.mean(), f_neu=f[0], f_pos=f[1], f_neg=f[2],
               recall=100 * cm[focus, focus] / cm[focus].sum(),
               precision=100 * cm[focus, focus] / max(1, cm[:, focus].sum()),
               real_rate=100 * np.mean(pred == focus))
    for k, suffix in (("matched", ""), ("transfer", "_v2")):
        pairs = d[k][0]
        assert not data.y[pairs].any()
        p = probs[np.searchsorted(test_ids, pairs)]
        human, synth = 100 * p[:, :, focus].mean(axis=0)
        err_h, err_s = 100 * (p.argmax(axis=2) == focus).mean(axis=0)
        out.update({name + suffix: v for name, v in
                    dict(gap=synth-human, human=human, synth=synth, err_h=err_h,
                         err_s=err_s, hard_gap=err_s-err_h).items()})
    return out
