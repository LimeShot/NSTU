"""Plot all paired test differences and their intervals across the five seeds."""
import os
from pathlib import Path
import tempfile

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "cabsar-plot-cache"))
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import FuncFormatter, MaxNLocator
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
INK, MUTED, GRID = "#162e44", "#4b647b", "#dce6ee"
PRIMARY, SECONDARY = "#006c65", "#47638b"
LABELS = {"attr": "Синтетика", "repeat": "Повторы", "base": "База"}


def fmt(value):
    return f"{value:+.2f}".replace(".", ",").replace("-", "−")


def main():
    pairs = pd.read_csv(HERE / "paired.csv")
    comp = pd.read_csv(HERE / "comparisons.csv")
    assert len(pairs) == 5 and len(comp) == 3
    fig = plt.figure(figsize=(12.6, 5.45), dpi=165, facecolor="white")
    ax = fig.add_axes([.293, .232, .436, .55])
    fig.text(.035, .906, "Как меняется макро-F1 при добавлении синтетики", fontsize=20,
             color=INK, weight="bold")
    fig.text(.035, .84, "CABSAR   /   1 341 тестовая пара   /   RuRoBERTa-large   /   5 разбиений",
             fontsize=11, color=MUTED)
    ax.set_ylim(-.5, 2.5)
    extent = np.r_[comp.low95, comp.high95, pairs.filter(like="_minus_").values.ravel(), 0]
    margin = max(.3, .075 * np.ptp(extent))
    ax.set_xlim(extent.min() - margin, extent.max() + margin)
    ax.axvspan(0, extent.max() + margin, color="#f0f8f6", lw=0)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=7, integer=True))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:+g}".replace("-", "−") if x else "0"))
    ax.grid(axis="x", color=GRID, linewidth=.9)
    ax.axvline(0, lw=1.35, color="#687e8f")
    ax.set_yticks([])
    ax.tick_params(axis="x", length=0, pad=6, colors=MUTED, labelsize=10)
    ax.spines[:].set_visible(False)
    for i, row in comp.iterrows():
        color = PRIMARY if i == 0 else SECONDARY
        y = 2 - i
        y_fig = .232 + .55 * (y+.5)/3
        a, b = row.method, row.reference
        d = pairs[f"{a}_minus_{b}"]
        assert np.isclose(d.mean(), row["mean"])
        fig.text(.035, y_fig+.019, f"{LABELS[a]} − {LABELS[b].lower()}", va="center",
                 fontsize=13.2, weight="bold", color=color if i == 0 else INK)
        sub = "Одинаковое число шагов" if i == 0 else "Сравнение с 188 шагами"
        fig.text(.035, y_fig-.031, sub, fontsize=10, va="center", color=MUTED)
        ax.scatter(d, y + np.array([-.235, -.155, .155, .235, .08]), s=39, color=color,
                   edgecolor="white", linewidth=.7, zorder=4)
        ax.plot([row.low95, row.high95], [y, y], color=color, lw=2.1, marker="|", ms=10, zorder=3)
        ax.scatter(row["mean"], y, marker="D", s=90, color=color, edgecolor="white", lw=1, zorder=5)
        fig.text(.760, y_fig+.019, f"{fmt(row['mean'])} п. п.", va="center", weight="bold",
                 fontsize=14, color=color)
        fig.text(.760, y_fig-.031, f"95% ДИ  [{fmt(row.low95)} … {fmt(row.high95)}]",
                 va="center", fontsize=10, color=MUTED)
    fig.text(.511, .135, "Разность макро-F1, процентные пункты", ha="center", color=INK, fontsize=11)
    fig.text(.035, .046, "Кружки показывают отдельные разбиения. Ромб — среднее. Линия — 95%-й t-интервал по пяти парным разностям.",
             color=MUTED, fontsize=10.4)
    fig.savefig(HERE / "comparison.png")
    plt.close(fig)


if __name__ == "__main__":
    main()
