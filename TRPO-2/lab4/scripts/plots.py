#!/usr/bin/env python3
"""Графики производительности и памяти для отчёта по л.р.4."""
import csv
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

base = os.path.join(os.path.dirname(__file__), "..")
figs = os.path.join(base, "figures")

# --- время и трудоёмкость ---
ns, imp_min, imp_avg, fun_min, fun_avg, comps = [], [], [], [], [], []
with open(os.path.join(base, "perf", "perf_time.csv")) as f:
    for row in csv.DictReader(f):
        ns.append(int(row["n"]))
        imp_min.append(float(row["imp_min_ms"]))
        imp_avg.append(float(row["imp_avg_ms"]))
        fun_min.append(float(row["fun_min_ms"]))
        fun_avg.append(float(row["fun_avg_ms"]))
        comps.append(int(row["comparisons"]))

plt.figure(figsize=(7, 4.5))
plt.plot(ns, imp_min, "o-", label="императивная (мин.)")
plt.plot(ns, imp_avg, "o--", label="императивная («грязное», среднее)")
plt.plot(ns, fun_min, "s-", label="функциональная (мин.)")
plt.plot(ns, fun_avg, "s--", label="функциональная («грязное», среднее)")
k = imp_min[-1] / (ns[-1] * math.log2(ns[-1]))
plt.plot(ns, [k * n * math.log2(n) for n in ns], "k:", label="C·N·log2(N)")
plt.xscale("log"); plt.yscale("log")
plt.xlabel("N, элементов"); plt.ylabel("время, мс")
plt.title("Время сортировки слиянием от размерности")
plt.grid(True, which="both", alpha=0.3)
plt.legend(fontsize=8)
plt.tight_layout()
plt.savefig(os.path.join(figs, "perf_time.png"), dpi=150)

plt.figure(figsize=(7, 4.5))
plt.plot(ns, comps, "o-", label="сравнений (замер)")
plt.plot(ns, [n * math.log2(n) for n in ns], "k:", label="N·log2(N)")
plt.xscale("log"); plt.yscale("log")
plt.xlabel("N, элементов"); plt.ylabel("число сравнений")
plt.title("Трудоёмкость: число сравнений от размерности")
plt.grid(True, which="both", alpha=0.3)
plt.legend()
plt.tight_layout()
plt.savefig(os.path.join(figs, "perf_comparisons.png"), dpi=150)

# --- память ---
mns, mbytes, mper = [], [], []
with open(os.path.join(base, "perf", "perf_memory.csv")) as f:
    for row in csv.DictReader(f):
        mns.append(int(row["n"]))
        mbytes.append(int(row["bytes"]) / 1024.0 / 1024.0)
        mper.append(float(row["bytes_per_element"]))

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9, 4))
ax1.plot(mns, mbytes, "o-")
ax1.set_xlabel("N, элементов"); ax1.set_ylabel("занятая куча, МиБ")
ax1.set_title("Память структуры данных от N")
ax1.grid(alpha=0.3)
ax2.plot(mns, mper, "o-")
ax2.set_ylim(0, max(mper) * 1.4)
ax2.set_xlabel("N, элементов"); ax2.set_ylabel("байт на элемент")
ax2.set_title("Удельный расход памяти")
ax2.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(figs, "perf_memory.png"), dpi=150)

print("ok")
