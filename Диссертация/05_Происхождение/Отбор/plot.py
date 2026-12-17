"""Plot measured paired effects for the exploratory learning curve."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import pandas as pd

ROOT = Path(__file__).resolve().parent
TEAL = "#006D6A"
AMBER = "#AE541A"
INK = "#14344B"
MUTED = "#496174"
matplotlib.rcParams.update({"font.family":"DejaVu Sans", "svg.fonttype":"path", "svg.hashsalt":"cabsar",
                             "text.color":INK, "axes.labelcolor":MUTED, "xtick.color":MUTED, "ytick.color":MUTED})


def plot():
    df = pd.read_csv(ROOT / "curve.csv")
    f = df.pivot(index=["source", "count", "fold", "rep"], columns="arm", values="macro")
    levels = sorted(df["count"].unique())
    fig, axs = plt.subplots(1, 2, figsize=(9.4, 2.85))
    fig.subplots_adjust(left=.052, bottom=.225, right=.985, top=.75, wspace=.23)
    for idx, (ax, baseline, title) in enumerate(zip(axs, ("repeat", "same_n"),
            ("Сравнение с повторами", "Сравнение со случайным отбором"))):
        limit, ticks = ((-.88, 5.85), [0, 2, 4]) if not idx else ((-.28, 1.77), [0, .5, 1, 1.5])
        ax.set_ylim(*limit)
        ax.set_yticks(ticks)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}".replace(".", ",")))
        ax.set_xticks(levels)
        ax.set_xlim(14, 265)
        ax.tick_params(labelsize=9.6, length=0, pad=5)
        ax.spines[:].set_visible(False)
        ax.yaxis.grid(True, color="#DCE5EB", lw=.9)
        ax.axhline(0, color="#6C8493", lw=1.1)
        ax.set_title(title, fontsize=11.6, color=INK, fontweight="bold", loc="left", pad=10)
        for src, color, marker, lab in ((1, TEAL, "o", "v3"), (2, AMBER, "s", "v2")):
            v = (f.adaptive - f[baseline]).groupby(["source","count"]).mean().loc[src]
            ax.plot(levels, v, marker=marker, markersize=6.6, markeredgewidth=.8,
                    markeredgecolor="white", lw=2.1, color=color, label=lab)
            for x in (25, 250):
                top = (src == 2 if not idx and x == 25 else src == 1)
                ax.annotate(f"{v.loc[x]:+.2f}".replace(".",",").replace("-","−"),
                            (x, v.loc[x]), xytext=(0 if x==25 else -4, 7 if top else (-30 if x==25 else -13)),
                            textcoords="offset points", color=color, fontsize=9.2, fontweight="bold",
                            ha="center")
    fig.text(.009,.948,"Изменение макро-F1, п. п.",fontsize=11.6,fontweight="bold",color=INK)
    handles, labels = axs[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, loc="upper right", ncol=2, bbox_to_anchor=(.993,1.04),
               columnspacing=1.45, handletextpad=.55, fontsize=10)
    fig.text(.51,.033,"Число реальных отрицательных текстов в обучении", ha="center",
             fontsize=10.4, color=MUTED)
    fig.savefig(ROOT / "Кривая.svg", metadata={"Date":None}, bbox_inches="tight", pad_inches=.025)
    plt.close(fig)


if __name__ == "__main__":
    plot()
