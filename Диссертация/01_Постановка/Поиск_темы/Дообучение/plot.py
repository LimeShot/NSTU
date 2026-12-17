"""Plot matched changes for each initialization. No error bars across overlapping splits."""
import os
from pathlib import Path
import tempfile
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "cabsar-plot-cache"))
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import FuncFormatter

PAIRS = [
    ("first", "random", "По первому − случайный"),
    ("first", "direct", "По первому − по каждому"),
    ("direct", "random", "По каждому − случайный"),
    ("first", "repeat", "По первому − повтор"),
    ("direct", "repeat", "По каждому − повтор"),
    ("random", "repeat", "Случайный − повтор")
]
INK, MUTED, GRID = "#192f45", "#495f73", "#dde6ec"
COLORS = {2099: "#006D65", 969: "#5B56A0"}


def signed(x):
    return f"{x:+.2f}".replace(".", ",").replace("-", "−")


def make_chart(table):
    t = table.pivot(index=["size", "validation", "seed"], columns="arm", values="macro_f1")
    lim = int(np.ceil(max(np.abs(t[a]-t[b]).max() for a, b, _ in PAIRS)+.05))
    fig = plt.figure(figsize=(12.7, 7.8), facecolor="white", dpi=152)
    def title(x, y, s, size=10, color=INK, bold=False, align="left"):
        fig.text(x, y, s, ha=align, va="center", color=color, fontsize=size,
                 fontweight="bold" if bold else "normal")
    title(.03, .945, "Как меняется макро-F1 при одинаковом числе шагов", 18, bold=True)
    title(.03, .888, "RuRoBERTa-large   /   CABSAR   /   180 добавленных пар   /   Разность в процентных пунктах", 11, MUTED)
    for k, (val, color) in enumerate(COLORS.items()):
        x = .03 + k*.222
        title(x, .825, "●", 13, color)
        title(x+.020, .825, f"{val:,} пар для оценки".replace(",", " "), 10.5, color, True)
    title(.56, .825, "Малая точка — один запуск     ◆   Средняя разность", 10.5, MUTED)
    for k, size in enumerate((225, 1500)):
        base = .286 + .361*k
        ax = fig.add_axes([base, .185, .268, .525])
        title(base+.150, .753, f"{size:,} реальных пар".replace(",", " "), 12, INK, True, "center")
        for i, (a, b, name) in enumerate(PAIRS):
            y = len(PAIRS)-1-i
            if not k:
                title(.03, .185+.525*(y+.5)/len(PAIRS), name, 10.8, INK, i == 0)
            for j, (val, color) in enumerate(COLORS.items()):
                sub = t.loc[(size, val)]
                d = (sub[a]-sub[b]).to_numpy()
                h = y + (.165 if j == 0 else -.165)
                ax.plot([d.min(), d.max()], [h, h], lw=1.2, color=color, alpha=.39)
                ax.scatter(d, np.repeat(h,len(d)), s=34, color=color, edgecolors="white", linewidths=.6, zorder=3)
                ax.scatter(d.mean(), h, marker="D", s=65, color=color, edgecolors="white", linewidths=1., zorder=4)
                ax.text(1.034, h, signed(d.mean()), transform=ax.get_yaxis_transform(), va="center",
                        fontsize=10, fontweight="bold", color=color)
            if y:
                ax.axhline(y-.5, color=GRID, lw=.8)
        ax.set(xlim=(-lim, lim), ylim=(-.5, len(PAIRS)-.5), yticks=[])
        ax.set_xticks(np.arange(-lim,lim+1, 1 if lim<=4 else 2) if lim%2==0 or lim<=4 else np.arange(-lim+1, lim, 2))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: str(int(x)).replace("-", "−")))
        ax.grid(axis="x", lw=.65, color=GRID)
        ax.axvline(0, color=INK, lw=1.1)
        ax.tick_params(axis="x", colors=MUTED, length=0, pad=6, labelsize=10)
        for s in ax.spines.values():
            s.set_visible(False)
    title(.03, .098, "Правее нуля выигрывает первый из двух способов. Линия соединяет минимум и максимум по инициализациям.", 10, MUTED)
    title(.03, .048, "Для 225 пар было пять инициализаций, для 1 500 — три. В обоих случаях использованы те же ответы DeepSeek.", 10, MUTED)
    fig.savefig(HERE/"comparison.png", dpi=152)
    plt.close(fig)


if __name__ == "__main__":
    make_chart(pd.read_csv(HERE/"scores.csv"))
