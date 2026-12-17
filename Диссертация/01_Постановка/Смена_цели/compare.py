"""Compare identical synthetic fragments with different pairings, using train only."""
from compose import CACHE, DATA, HERE, MODEL, N, REV, input_data
from collections import Counter, defaultdict
import json
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, roc_auc_score
from sklearn.preprocessing import normalize
from sklearn.svm import LinearSVC
from threadpoolctl import threadpool_limits

ARMS = ("base", "single", "mixed0", "mixed25", "mixed50", "mixed75")
VIEWS = ("mean", "target")


def original_vectors(texts, src):
    """Check token lengths against the previous cache and pool block 23."""
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV, local_files_only=True)
    split = np.flatnonzero(src <= 1)
    assert np.array_equal(split, np.arange(len(split)))
    enc = tok(texts[:len(split)], max_length=128, truncation=True, return_offsets_mapping=True)
    lengths = np.load(CACHE / "length.npy")
    assert np.array_equal(lengths[split], list(map(len, enc["input_ids"])))
    offsets = np.r_[0, lengths.cumsum()]
    states = np.load(CACHE / "hidden.npy", mmap_mode="r")
    assert states.shape == (offsets[-1], 1024)
    raw = [json.loads(v) for v in (DATA / "train_no_test_overlap.jsonl").read_text().splitlines()]
    out = np.full((len(split), 2, 1024), np.nan, np.float32)
    categories = []
    for r, token_spans in enumerate(enc["offset_mapping"]):
        context, name = texts[r].rsplit("\nАспект: ", 1)
        if src[r] == 0:
            # Use the annotated mention when a name occurs more than once.
            categories.append(raw[r]["aspect"]["ner"])
            st = raw[r]["aspect"]["aspect_loc"][0]["pos_start"]
            pre = raw[r]["context"]["text"][:st]
            start = len("Текст: ") + len(" ".join((pre + "@").split())) - 1
            name = " ".join(name.split())
            assert context.startswith(name, start), (r, start)
        else:
            start = context.find(name, len("Текст: "))
            if start == -1 or token_spans[-2][1] < len(texts[r].rstrip()):
                continue
        pos = [k for k, (l, u) in enumerate(token_spans) if l < start + len(name) and u > start]
        assert pos
        vecs = states[offsets[r]:offsets[r+1]].astype(np.float32)
        out[r] = vecs.mean(0), vecs[pos].mean(0)
    return out, np.array(categories)


def group_data(texts, y, groups, src):
    rows = defaultdict(list)
    for r in np.flatnonzero(src == 0):
        rows[groups[r]].append(r)
    one, two, many = [], [], []
    for ids in rows.values():
        names = {" ".join(texts[r].rsplit("\nАспект: ", 1)[1].lower().split()) for r in ids}
        if len(ids) == 1:
            one.append(ids[0])
        if len(names) == len(ids) == 2:
            two.append(ids)
        if len(names) > 1 and len(set(y[ids])) > 1:
            many.append(ids)
    assert (len(one), len(two), len(many)) == (3591, 444, 223)
    return np.array(one), np.array(two), many


def archived(many, y, src, groups):
    """Full fine-tuning from another experiment, grouped by the source text."""
    arms = ["base", "random", "sparse", "sparse_high"]
    check = HERE.parent / "Оценка_гипотез"
    ref = pd.read_csv(check / "finetune.csv").set_index(["fold", "rep", "arm"])
    stats = []
    with np.load(check / "predictions.npz") as prev:
        for name in arms:
            pred = np.full((2, (src == 0).sum()), -1)
            scores = []
            seen = set()
            for f in range(5):
                v = prev[f"ids_{f}"]
                assert not seen.intersection(groups[v])
                seen.update(groups[v])
                assert np.array_equal(y[v], prev[f"true_{f}"])
                for j in range(2):
                    pred[j, v] = prev[f"pred_{f}_{j}_{name}"]
                    score = 100 * f1_score(y[v], pred[j, v], average="macro")
                    assert np.isclose(score, ref.loc[(f, j, name), "macro_f1"])
                    scores.append(score)
            assert (pred >= 0).all()
            exact = np.array([(pred[:, v] == y[v]).all(axis=1) for v in many])
            changed = np.array([np.ptp(pred[:, v], axis=1) > 0 for v in many])
            stats.append(dict(arm=name, macro_f1=np.mean(scores), texts=len(many),
                              full_correct=100*exact.mean(), different=100*changed.mean(),
                              n_full_correct=exact.sum(), n_evaluations=exact.size))
    return pd.DataFrame(stats)


def bases(one, y, src, groups):
    for rep in range(8):
        rng = np.random.default_rng(945181 + rep)
        train = np.concatenate([rng.permutation(one[y[one] == c])[:50] for c in range(3)])
        val = np.setdiff1d(np.flatnonzero(src == 0), train)
        assert not set(groups[train]).intersection(groups[val])
        yield rep, train, val


def diagnostics(pred, projected, y, left, right, diff, x, weights):
    joint = (pred[left] == y[left]) & (pred[right] == y[right])
    change = pred[left] != pred[right]
    diff_score = projected[left] - projected[right]
    shift = np.linalg.norm(diff_score - diff_score.mean(1, keepdims=True), axis=1)
    # Post hoc geometry check. Only differences of scores affect argmax.
    # A common offset of the three class weights cancels out.
    normals = weights[1:] - weights[0]
    assert np.linalg.matrix_rank(normals) == 2
    axes = np.linalg.qr(normals.T, mode="reduced")[0]
    dz = x[left].astype(float) - x[right]
    assert np.all(np.linalg.norm(dz, axis=1) > 0)
    projection = dz @ axes
    assert np.allclose(projection @ (axes.T @ normals.T),
                       diff_score[:, 1:] - diff_score[:, :1], atol=1e-6)
    fraction = (projection**2).sum(1) / (dz**2).sum(1)
    assert 0 <= fraction.min() and fraction.max() <= 1
    return (dict(exact_diff=100*joint[diff].mean(), exact_same=100*joint[~diff].mean(),
                 change_diff=100*change[diff].mean(), change_same=100*change[~diff].mean(),
                 proj_diff=100*fraction[diff].mean(), proj_same=100*fraction[~diff].mean(),
                 exact_both=100*joint.mean(), auc_scores=roc_auc_score(diff, shift)),
            np.stack([joint, change, fraction]).astype(float))


def compare():
    texts, y, groups, src, *_ = input_data(0)
    one, pairs, many = group_data(texts, y, groups, src)
    left, right = pairs.T
    diff = y[left] != y[right]
    assert diff.sum() == 177
    print("Pairs", Counter(tuple(sorted(y[p])) for p in pairs))
    original, ner = original_vectors(texts, src)
    same_type = ner[left] == ner[right]
    archive = archived(many, y, src, groups)
    print(archive.round(3).to_string(index=False))
    archive.to_csv(HERE / "archived.csv", index=False)
    rows, decisions, used = [], defaultdict(list), set()
    for series in (0, 1):
        _, _, _, _, ids, turns, _, path = input_data(series)
        indices = ids.ravel()
        assert not used.intersection(indices)
        used.update(indices)
        assert np.array_equal(np.bincount(y[indices]), [150]*3)
        assert not set(groups[indices]).intersection(groups[src == 0])
        assert len(set(groups[indices])) == 450
        with np.load(path) as cache:
            assert np.array_equal(ids, cache["ids"]) and np.array_equal(turns, cache["turns"])
            features = cache["features"]
            a, b = cache["check_features"], original[cache["check_idx"]]
            cos = (a*b).sum(-1) / (np.linalg.norm(a, axis=-1)*np.linalg.norm(b, axis=-1))
            print("Series", series, "min cosine, CPU vs old cache", cos.min(axis=0))
            assert cos.min() > .99
        for rep, train, val in bases(one, y, src, groups):
            for v, view in enumerate(VIEWS):
                center = original[train, v].mean(0)
                x = normalize(original[:len(ner), v] - center)
                distance = 1 - (x[left] * x[right]).sum(1)
                for arm in ARMS:
                    if arm == "base":
                        xt, yt = x[train], y[train]
                    else:
                        if arm == "single":
                            extra = original[indices, v]
                        else:
                            use_mixed = (np.arange(N) < int(arm[5:])).astype(int)
                            extra = features[np.arange(N), use_mixed, :, v].reshape(N*6, -1)
                        xt = np.r_[x[train], normalize(extra - center)]
                        yt = np.r_[y[train], y[indices]]
                    clf = LinearSVC(C=1, dual=True, random_state=42, max_iter=3000).fit(xt, yt)
                    assert clf.n_iter_ < 3000
                    scores = clf.decision_function(x)
                    pred = scores.argmax(1)
                    result, flags = diagnostics(pred, scores, y, left, right, diff, x, clf.coef_)
                    result["macro"] = 100*f1_score(y[val], pred[val], average="macro")
                    result["auc_emb"] = roc_auc_score(diff, distance)
                    result["auc_same_type"] = roc_auc_score(diff[same_type], distance[same_type])
                    rows.append(dict(series=series, rep=rep, view=view, arm=arm, **result))
                    decisions[view, arm].append(flags)
    df = pd.DataFrame(rows)
    assert len(df) == 192 and not df.isna().any().any()
    df.to_csv(HERE / "scores.csv", index=False)
    print(df.groupby(["series", "view", "arm"], sort=False).mean().round(3).to_string())
    print(df.drop(columns=["series", "rep"]).groupby(["view","arm"], sort=False).mean().round(3).to_string())
    # Sample whole real texts, keeping both conditions and all fits together.
    rng = np.random.default_rng(535781)
    intervals = []
    for metric, what, mask in (("exact_diff", 0, diff), ("exact_same", 0, ~diff),
                               ("change_diff", 1, diff), ("change_same", 1, ~diff),
                               ("proj_diff", 2, diff), ("proj_same", 2, ~diff)):
        sample = rng.integers(mask.sum(), size=(5000, mask.sum()))
        for view in VIEWS:
            def per_text(arm):
                return np.array(decisions[view, arm])[:, what, :][:, mask]
            for ref in ("mixed0", "single"):
                delta = 100*(per_text("mixed75") - per_text(ref))
                low, high = np.quantile(delta.mean(0)[sample].mean(1), [.025, .975])
                means = delta.mean(1)
                intervals.append(dict(view=view, ref=ref, metric=metric, n_texts=mask.sum(),
                                      diff=means.mean(), low=low, high=high, wins=(means>0).sum()))
    summary = pd.DataFrame(intervals)
    print(summary.round(3).to_string(index=False))
    summary.to_csv(HERE / "differences.csv", index=False)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        compare()
