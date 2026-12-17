"""Reusable version of the threshold rule. Inputs are raw frozen encoder embeddings."""
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import normalize


def select_by_origin(real_neutral, synthetic_neutral, candidates, slots):
    """Return candidate indices, the number of unfilled slots and all detector scores.

    Use *training* data only. The first two matrices share a reference class.
    The candidates belong to the class being augmented. Lower scores represent
    weaker evidence of generation. Scores are not calibrated probabilities.
    """
    human, machine, pool = [np.asarray(x, dtype=np.float64) for x in
                            (real_neutral, synthetic_neutral, candidates)]
    if not isinstance(slots, (int, np.integer)) or slots < 0:
        raise ValueError("slots must be a nonnegative integer")
    if any(x.ndim != 2 or not np.isfinite(x).all() for x in (human, machine, pool)):
        raise ValueError("Expected finite 2D matrices")
    if not len(human) or not len(machine) or not human.shape[1]:
        raise ValueError("Need examples from both sources in the reference class")
    if len({x.shape[1] for x in (human, machine, pool)}) != 1:
        raise ValueError("Embedding dimensions must match")
    if not len(pool):
        return np.empty(0, dtype=int), slots, np.empty(0)
    ref = np.concatenate((human, machine))
    labels = np.r_[np.zeros(len(human), dtype=int), np.ones(len(machine), dtype=int)]
    center = ref.mean(axis=0)
    detector = LogisticRegression(C=5, class_weight="balanced", max_iter=600, tol=1e-6)
    detector.fit(normalize(ref - center), labels)
    scores = detector.decision_function(normalize(pool - center))
    accepted = np.argsort(scores)[:min(slots, np.count_nonzero(scores <= 0))]
    return accepted, slots - len(accepted), scores
