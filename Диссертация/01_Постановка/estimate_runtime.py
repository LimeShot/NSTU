"""Estimate historical wall time from original local file timestamps, not GPU profiling."""
from pathlib import Path
from statistics import median
import json
from collections import defaultdict

root = Path(__file__).resolve().parents[2] / "Paper/model_training_results/repeated"
times = defaultdict(list)
for start in sorted(root.glob("lowres_*/seed_*/scenario_summary.csv")):
    cfg = json.loads((start.parent / "run_config.json").read_text())
    if not (cfg["gpu"] == "NVIDIA GeForce RTX 5060 Ti" and cfg["epochs"] == 4
            and cfg["max_length"] == 128 and cfg["bf16"] and cfg["batch_size"] == 8
            and cfg["gradient_accumulation_steps"] == 4):
        continue
    t = start.stat().st_mtime
    for report in sorted(start.parent.glob("*/reports/metrics.json"), key=lambda p:p.stat().st_mtime):
        info = json.loads(report.read_text())
        duration = report.stat().st_mtime - t
        if duration <= 0:
            raise ValueError("Check timestamps on original run files")
        key = 0 if info["scenario"] == "real500" else cfg["synthetic_per_real"]
        times[key].append((info["train_size"],duration))
        t += duration
if set(times) != {0,1,2,3}:
    raise ValueError("Expected historical runs with all three ratios and a baseline")
print("ratio n train_min train_max seconds_min median max")
for k, rows in sorted(times.items()):
    sizes, sec = zip(*rows)
    print(k,len(rows),min(sizes),max(sizes),round(min(sec),1),round(median(sec),1),round(max(sec),1))
for ratio in (1,2,3):
    for strategies, repeats in [(4,3),(7,5)]:
        total = repeats*(median(t for _,t in times[0])+strategies*median(t for _,t in times[ratio]))
        print("ratio",ratio,"runs",repeats*(strategies+1),"hours",round(total/3600,2))
