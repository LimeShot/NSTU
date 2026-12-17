"""Use the article's dataset, teacher, splitter and actual student trainer, fully offline."""
from contextlib import redirect_stdout
from hashlib import sha256
from pathlib import Path
import argparse
import gc
import json
import math
import os
import random
import sys
import time

os.environ.update(HF_HUB_OFFLINE="1", HF_DATASETS_OFFLINE="1", DISABLE_SAFETENSORS_CONVERSION="1",
                  TOKENIZERS_PARALLELISM="false", HF_HUB_DISABLE_PROGRESS_BARS="1",
                  HF_DATASETS_DISABLE_PROGRESS_BARS="1", OMP_NUM_THREADS="3", OPENBLAS_NUM_THREADS="1")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROJECT = ROOT / "Paper"
ARCHIVE = ROOT / "Диссертация/03_Статья/results/per_seed/repeated"
HISTORY = PROJECT / "model_training_results/repeated"
OUT = HERE / "runs"
SEEDS = (1, 2, 3, 4, 42)
REV = "5192d064ca6ac67c14c40e017ce41612e010f05f"
sys.path.insert(0, str(PROJECT))
import numpy as np
import pandas as pd
import torch
import datasets
from transformers import TrainerCallback
from transformers.utils import logging
from models import train_ruroberta_synthetic as paper

datasets.disable_progress_bars()
logging.set_verbosity_error()
LABELS = paper.LABEL_ID_TO_NAME
KEYS = [f"{split}_{metric}" for split in ("val", "test")
        for metric in ("accuracy", "macro_f1", "weighted_f1", "macro_precision", "macro_recall")]
PARAMS = ("max_length", "epochs", "max_steps", "batch_size", "eval_batch_size",
          "gradient_accumulation_steps", "learning_rate", "weight_decay", "warmup_ratio",
          "seed", "bf16", "gradient_checkpointing", "dataloader_num_workers")


def save(path, values):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(values, ensure_ascii=False, indent=2))
    temp.replace(path)


def read(path):
    return json.loads(path.read_text())


def archive(seed):
    saved = {}
    for arm, job, scenario in (("base", "lowres_1to1", "real500"),
                               ("attr", "lowres_1to2", "real500_attr_1to3")):
        root = ARCHIVE / job / f"seed_{seed}"
        conf = read(root / "run_config.json")
        assert conf["seed"] == seed and conf["model_name"] == paper.DEFAULT_MODEL
        assert conf["limited_real_per_label"] == 500 and conf["input_format"] == "text+aspect"
        assert conf["relabel_min_confidence"] == .7 and conf["synthetic_label_source"] == "teacher"
        assert conf["synthetic_per_real"] == (2 if arm == "attr" else 1)
        metrics = pd.read_csv(root/"results.csv").set_index("scenario").loc[scenario].to_dict()
        stored = read(HISTORY / job / f"seed_{seed}" / scenario / "reports/metrics.json")
        assert all(abs(metrics[k]-stored[k]) < 1e-12 for k in KEYS)
        saved[arm] = stored
        if arm == "base":
            base_config = conf
        else:
            assert all(base_config[k] == conf[k] for k in PARAMS)
    return conf, saved


def steps(n, cfg):
    return math.ceil(n/(cfg["batch_size"]*cfg["gradient_accumulation_steps"]))*int(cfg["epochs"])


def frames(seed):
    conf, saved = archive(seed)
    teacher_path = HISTORY / "_teacher_cache" / f"seed_{seed}"
    meta = read(teacher_path/"teacher_cache_meta.json")
    assert meta["teacher_train_size"] == 4119 and meta["seed"] == seed
    assert (teacher_path/"model.safetensors").exists()
    def dataset(key, source):
        frame = paper.load_dataset(PROJECT/conf[key], source, True, require_aspect=True)
        frame["row_id"] = np.arange(len(frame))
        return frame
    real = dataset("real_train_path", "real_train")
    val_train, val = paper.split_real_train(real, conf["val_size"], seed)
    real_subset = paper.sample_per_label(val_train, 500, seed)
    test = dataset("real_test_path", "real_test")
    pool = dataset("attr_path", "attr_aspect")
    assert tuple(map(len, (real, val_train, val, real_subset, test, pool))) == (4847,4119,728,1500,1341,4500)
    assert set(real_subset.row_id) <= set(val_train.row_id)
    assert not set(val.row_id) & set(real_subset.row_id)
    assert not set(test.text.str.lower()) & (set(real.text.str.lower()) | set(pool.text.str.lower()))
    assert paper.summarize_labels(real_subset) == json.loads(saved["base"]["train_label_counts"])
    return conf, saved, teacher_path, real_subset, val, test, pool


def substitute(real, train, seed):
    # Keep every position and label, changing only the synthetic payload.
    control = train[paper.DATASET_COLUMNS+["row_id"]].copy()
    rng = np.random.default_rng(864610+seed)
    for label in sorted(LABELS):
        candidates = real.index[real.label == label].to_numpy()
        positions = train.index[(train.source_dataset == "attr_aspect") & (train.label == label)]
        chosen = np.concatenate([rng.permutation(candidates) for _ in range(math.ceil(len(positions)/len(candidates)))])
        for col in control.columns:
            control.loc[positions, col] = real.loc[chosen[:len(positions)], col].to_numpy()
        counts = control.loc[control.label == label, "row_id"].value_counts()
        assert len(counts) == 500 and counts.max()-counts.min() <= 1
    assert set(control.row_id) == set(real.row_id)
    assert np.array_equal(train.label, control.label)
    assert control.source_dataset.eq("real_train").all()
    assert control.input_text.tolist() == real.set_index("row_id").loc[control.row_id, "input_text"].tolist()
    return control


def signature(frame):
    return sha256(frame[["row_id","input_text","label"]].to_csv(index=False).encode()).hexdigest()


def epoch_status(seed, arm, folder):
    class Progress(TrainerCallback):
        def on_step_end(self, args, state, control, **kwargs):
            if state.global_step % 50 == 0 or state.global_step == state.max_steps:
                status = dict(seed=seed, arm=arm, step=state.global_step, max_steps=state.max_steps)
                save(folder/"progress.json", status)
                print("seed", seed, arm, state.global_step, "/", state.max_steps, flush=True, file=sys.__stdout__)
    return Progress()


def student(arm, frame, val, test, cfg, tokenizer, folder, saved, rng):
    seed = cfg["seed"]
    result_path = folder/f"{arm}.json"
    expected_steps = steps(len(frame), cfg)
    tag = signature(frame)
    if result_path.exists():
        old = read(result_path)
        assert old["data_hash"] == tag and old["steps"] == expected_steps
        return old
    random.setstate(rng[0])
    np.random.set_state(rng[1])
    torch.set_rng_state(rng[2])
    torch.cuda.set_rng_state(rng[3])
    original = paper.Trainer
    audit = {}
    class RecordingTrainer(original):
        def train(self, *args, **kwargs):
            model = self.model
            assert all(p.requires_grad for p in model.parameters())
            audit["head_hash"] = sha256(b"".join(v.detach().cpu().numpy().tobytes()
                                           for v in model.classifier.parameters())).hexdigest()
            self.add_callback(epoch_status(seed, arm, folder))
            ans = super().train(*args, **kwargs)
            audit["steps"] = self.state.global_step
            return ans

        def predict(self, *args, **kwargs):
            pred = super().predict(*args, **kwargs)
            audit["pred"] = np.asarray(pred.predictions.argmax(axis=-1), dtype=np.int8)
            assert np.array_equal(pred.label_ids, test.label)
            return pred

    start = time.monotonic()
    print("Training", seed, arm, "rows", len(frame), "updates", expected_steps, flush=True)
    paper.Trainer = RecordingTrainer
    try:
        with (folder/f"{arm}.log").open("a") as out, redirect_stdout(out):
            result = paper.train_scenario(
                paper.Scenario(arm, frame, val, test), cfg["model_name"], tokenizer, folder,
                **{k:cfg[k] for k in PARAMS}, fp16=False)
    finally:
        paper.Trainer = original
    assert audit["steps"] == expected_steps
    pred = audit.pop("pred")
    np.savez_compressed(folder/f"{arm}_pred.npz", y=test.label.to_numpy(), pred=pred,
                        group=pd.factorize(test.text.str.lower())[0])
    record = dict(seed=seed, arm=arm, seconds=time.monotonic()-start, data_hash=tag, **audit, **result)
    if arm in saved:
        record["matches_archive"] = all(abs(record[k]-saved[arm][k])<1e-10 for k in KEYS)
    save(result_path, record)
    print("Done", seed, arm, round(record["test_macro_f1"]*100,4),
          "seconds", round(record["seconds"],1), "archive match", record.get("matches_archive"), flush=True)
    return record


def run(seed):
    folder = OUT/f"seed_{seed}"
    folder.mkdir(exist_ok=True, parents=True)
    paper.fix_seed(seed)
    conf, saved, teacher_path, real, val, test, pool = frames(seed)
    tok = paper.AutoTokenizer.from_pretrained(conf["model_name"], revision=REV, local_files_only=True)
    teacher = paper.AutoModelForSequenceClassification.from_pretrained(teacher_path, local_files_only=True)
    relabeled, stats = paper.relabel_with_teacher(pool, "attr_aspect", teacher, tok, folder,
                    conf["max_length"], conf["eval_batch_size"], seed, False, True,
                    conf["dataloader_num_workers"], conf["relabel_min_confidence"])
    del teacher
    gc.collect()
    torch.cuda.empty_cache()
    # The paper starts its first student after the same teacher inference in both jobs.
    rng = (random.getstate(), np.random.get_state(), torch.get_rng_state(), torch.cuda.get_rng_state())
    added = paper.select_synthetic_ratio(real, relabeled, 2, seed)
    train = paper.concat_train(real, added, seed=seed)
    control = substitute(real, train, seed)
    old_stats = read(HISTORY/"lowres_1to2"/f"seed_{seed}"/"relabeling/attr_aspect_summary.json")
    match = all(stats[k] == old_stats[k] for k in ("teacher_label_counts","changed_label_count",
                 "after_confidence_filter_count")) and paper.summarize_labels(train)==json.loads(saved["attr"]["train_label_counts"])
    track = dict(seed=seed, base=len(real), after_filter=len(relabeled), added=len(added), total=len(train),
                 counts=paper.summarize_labels(train), quota_match=match, base_steps=steps(len(real),conf),
                 matched_steps=steps(len(train),conf), attr_hash=signature(train), repeat_hash=signature(control),
                 base_hash=signature(real), validation_hash=signature(val), test_hash=signature(test))
    if (folder/"design.json").exists():
        assert read(folder/"design.json") == track, f"Changed input for seed {seed}"
    save(folder/"design.json", track)
    np.savez_compressed(folder/"design.npz", base=real.row_id, val=val.row_id, real_labels=real.label,
                        sources=train.source_dataset.eq("attr_aspect"), ids=train.row_id,
                        labels=train.label, repeat=control.row_id, repeat_labels=control.label,
                        accepted=relabeled.row_id, teacher_labels=relabeled.label)
    print("Restored", seed, len(train), "class quotas match", match, flush=True)
    def fit(arm, frame):
        return student(arm, frame, val, test, conf, tok, folder, saved, rng)
    # If a reference run differs from the paper, retrain that condition for all seeds.
    first = OUT/"seed_1"
    redo_base = seed == 1 or not read(first/"base.json")["matches_archive"]
    redo_attr = seed == 1 or not read(first/"attr.json")["matches_archive"] or not match
    results = [fit("repeat", control)]
    if redo_attr:
        results.append(fit("attr", train))
    if redo_base:
        results.append(fit("base", real))
    assert len({r["head_hash"] for r in results}) == 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--seeds", type=int, nargs="+", choices=SEEDS, default=SEEDS,
                        help="Run selected seeds. Complete seed 1 first to establish archive agreement.")
    args = parser.parse_args()
    if args.check:
        for seed in args.seeds:
            cfg, metrics, _, real, val, test, pool = frames(seed)
            counts = json.loads(metrics["attr"]["train_label_counts"])
            fake = pd.concat([pool[pool.label == k].iloc[:counts[v]-500] for k,v in LABELS.items()])
            control = substitute(real, paper.concat_train(real,fake,seed=seed), seed)
            assert paper.summarize_labels(control) == counts
            print(seed,len(control),steps(len(control),cfg),counts)
    else:
        print("GPU", torch.cuda.get_device_name(), flush=True)
        for seed in args.seeds:
            run(seed)
