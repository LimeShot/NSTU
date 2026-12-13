#!/usr/bin/env python3
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / "memory_results.csv"
FIGURES = ROOT / "figures"
TABLES = ROOT / "tables"


def read_rows():
    with CSV_PATH.open(encoding="utf-8") as source:
        rows = list(csv.DictReader(source, delimiter=";"))
    integer_fields = {"BlockSize", "BufferSize", "LaunchNum"}
    for row in rows:
        for field in integer_fields:
            row[field] = int(row[field])
        for field in row.keys() - integer_fields - {"MemoryType", "ElementType", "Timer"}:
            row[field] = float(row[field])
    return rows


def final_rows(rows):
    groups = defaultdict(list)
    for row in rows:
        key = (row["MemoryType"], row["BlockSize"], row["BufferSize"])
        groups[key].append(row)
    return [max(group, key=lambda item: item["LaunchNum"]) for group in groups.values()]


def write_csv(path, rows, fields):
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=fields, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def block_size_plot(rows):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    for memory_type in ("RAM", "SSD", "flash"):
        selected = [
            row for row in rows
            if row["MemoryType"] == memory_type
            and (memory_type == "RAM" or row["BufferSize"] == 1024 * 1024)
        ]
        selected.sort(key=lambda row: row["BlockSize"])
        x = np.array([row["BlockSize"] / (1024 * 1024) for row in selected])
        axes[0].plot(x, [row["WriteBandwidth"] for row in selected], "o-", label=memory_type)
        axes[1].plot(x, [row["ReadBandwidth"] for row in selected], "o-", label=memory_type)
    for axis, title in zip(axes, ("Запись", "Чтение")):
        axis.set_title(title)
        axis.set_xlabel("Размер блока, МиБ")
        axis.set_ylabel("Пропускная способность, МиБ/с")
        axis.set_yscale("log")
        axis.grid(True, alpha=0.3)
        axis.legend()
    fig.tight_layout()
    fig.savefig(FIGURES / "bandwidth_by_block.png", dpi=180)
    plt.close(fig)


def error_plot(rows):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    for memory_type in ("RAM", "SSD", "flash"):
        selected = [
            row for row in rows
            if row["MemoryType"] == memory_type
            and (memory_type == "RAM" or row["BufferSize"] == 1024 * 1024)
        ]
        selected.sort(key=lambda row: row["BlockSize"])
        x = np.array([row["BlockSize"] / (1024 * 1024) for row in selected])
        axes[0].plot(x, [row["RelError(write)"] for row in selected], "o-", label=memory_type)
        axes[1].plot(x, [row["RelError(read)"] for row in selected], "o-", label=memory_type)
    for axis, title in zip(axes, ("Запись", "Чтение")):
        axis.set_title(title)
        axis.set_xlabel("Размер блока, МиБ")
        axis.set_ylabel("Относительная погрешность, %")
        axis.grid(True, alpha=0.3)
        axis.legend()
    fig.tight_layout()
    fig.savefig(FIGURES / "error_by_block.png", dpi=180)
    plt.close(fig)


def launch_plot(rows):
    grouped = defaultdict(lambda: defaultdict(list))
    for row in rows:
        grouped[row["MemoryType"]][row["LaunchNum"]].append(row)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    for memory_type, launch_groups in grouped.items():
        launches = sorted(launch_groups)
        write_errors = [
            np.mean([row["RelError(write)"] for row in launch_groups[launch]])
            for launch in launches
        ]
        read_errors = [
            np.mean([row["RelError(read)"] for row in launch_groups[launch]])
            for launch in launches
        ]
        axes[0].plot(launches, write_errors, "o-", label=memory_type)
        axes[1].plot(launches, read_errors, "o-", label=memory_type)
    for axis, title in zip(axes, ("Запись", "Чтение")):
        axis.set_title(title)
        axis.set_xlabel("Число испытаний")
        axis.set_ylabel("Средняя относительная погрешность, %")
        axis.grid(True, alpha=0.3)
        axis.legend()
    fig.tight_layout()
    fig.savefig(FIGURES / "error_by_launch.png", dpi=180)
    plt.close(fig)


def buffer_plot(rows):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    for memory_type in ("SSD", "flash"):
        selected = [
            row for row in rows
            if row["MemoryType"] == memory_type and row["BlockSize"] == 64 * 1024 * 1024
        ]
        selected.sort(key=lambda row: row["BufferSize"])
        x = np.array([row["BufferSize"] / 1024 for row in selected])
        axes[0].semilogx(x, [row["WriteBandwidth"] for row in selected], "o-", label=memory_type)
        axes[1].semilogx(x, [row["ReadBandwidth"] for row in selected], "o-", label=memory_type)
    for axis, title in zip(axes, ("Запись", "Чтение")):
        axis.set_title(title)
        axis.set_xlabel("Размер буфера, КиБ")
        axis.set_ylabel("Пропускная способность, МиБ/с")
        axis.grid(True, alpha=0.3)
        axis.legend()
    fig.tight_layout()
    fig.savefig(FIGURES / "bandwidth_by_buffer.png", dpi=180)
    plt.close(fig)


def main():
    FIGURES.mkdir(exist_ok=True)
    TABLES.mkdir(exist_ok=True)
    rows = read_rows()
    summaries = final_rows(rows)

    block_summary = [
        {
            "MemoryType": row["MemoryType"],
            "BlockMiB": f'{row["BlockSize"] / (1024 * 1024):.6g}',
            "BufferKiB": f'{row["BufferSize"] / 1024:.6g}',
            "WriteMiBs": f'{row["WriteBandwidth"]:.2f}',
            "ReadMiBs": f'{row["ReadBandwidth"]:.2f}',
            "WriteErrorPct": f'{row["RelError(write)"]:.2f}',
            "ReadErrorPct": f'{row["RelError(read)"]:.2f}',
        }
        for row in sorted(summaries, key=lambda item: (item["MemoryType"], item["BlockSize"], item["BufferSize"]))
    ]
    write_csv(
        TABLES / "summary.csv",
        block_summary,
        ["MemoryType", "BlockMiB", "BufferKiB", "WriteMiBs", "ReadMiBs",
         "WriteErrorPct", "ReadErrorPct"],
    )

    block_size_plot(summaries)
    error_plot(summaries)
    launch_plot(rows)
    buffer_plot(summaries)


if __name__ == "__main__":
    main()
