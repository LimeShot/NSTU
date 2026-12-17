"""Two additional arms and a 25-example test. Use exactly the same fine-tuning loop."""
from selection import Dataset, REPS, ROOT
from adaptive import adaptive_arms, NEW_REPS
from curve import nested_arms
import finetune
from hashlib import sha256
import json

OUT = ROOT / "runs_adaptive"


def main():
    assert finetune.engine.DEVICE == "cuda"
    data = Dataset()
    meta = finetune.protocol(data)
    base = ROOT / "runs"
    assert meta == json.loads((base / "info.json").read_text())
    for name in ("adaptive.py", "diagnostics.py", "adaptive_train.py", "curve.py"):
        meta["code"][name] = sha256((ROOT / name).read_bytes()).hexdigest()
    exp = sha256(json.dumps(meta, sort_keys=True).encode()).hexdigest()
    OUT.mkdir(exist_ok=True)
    info = OUT / "info.json"
    if info.exists():
        assert json.loads(info.read_text()) == meta
    else:
        info.write_text(json.dumps(meta, indent=2) + "\n")
    print(meta["gpu"], exp, flush=True)
    finetune.OUT = OUT
    inp = finetune.engine.Inputs(data.rows)
    for rep in range(REPS):
        for fold in range(4):
            arms, _ = adaptive_arms(data, fold, rep, 1, "scarce")
            test = data.tests(fold)
            for arm in ("same_n", "adaptive"):
                finetune.fit(inp, arms[arm], test, fold, rep, arm, exp)
    print("Both additional arms complete. Starting 25-example control.", flush=True)
    rep = REPS + NEW_REPS
    for fold in range(4):
        _, arms = next(nested_arms(data, 1, fold, rep, levels=(25,)))
        for arm in ("same_n", "adaptive", "repeat"):
            finetune.fit(inp, arms[arm], data.tests(fold), fold, rep, arm, exp)
    print("All additional runs complete.", flush=True)


if __name__ == "__main__":
    main()
