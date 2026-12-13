import csv
from math import copysign
from pathlib import Path

HERE = Path(__file__).resolve().parent
INTERVALS = [(-6.1, -5.6), (0.25, 0.75), (1.15, 1.65)]
TOLERANCES = (0.01, 0.001, 0.0001)


def f(x):
    return ((x + 4) * x - 10) * x + 4


def df(x):
    return (3 * x + 8) * x - 10


def bisection(a, b, eps):
    fa = f(a)
    count = 0
    while (b - a) / 2 > eps:
        mid = (a + b) / 2
        fm = f(mid)
        count += 1
        if fm == 0:
            return mid, count
        if fa * fm < 0:
            b = mid
        else:
            a, fa = mid, fm
    return (a + b) / 2, count


def newton(a, b, eps):
    m = min(abs(df(a)), abs(df(b)))
    x = (a + b) / 2
    for count in range(1, 101):
        x -= f(x) / df(x)
        if abs(f(x)) / m <= eps:
            return x, count
    raise RuntimeError("Newton method did not converge")


def simple_iteration(a, b, eps):
    m, maximum = sorted((abs(df(a)), abs(df(b))))
    tau = copysign(1 / maximum, df(a))
    q = 1 - m / maximum
    x = (a + b) / 2
    for count in range(1, 101):
        next_x = x - tau * f(x)
        if q / (1 - q) * abs(next_x - x) <= eps:
            return next_x, count
        x = next_x
    raise RuntimeError("Simple iteration did not converge")


def plot():
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    fig, axes = plt.subplots(1, 2, figsize=(7, 2.75), layout="constrained")
    for ax, (lo, hi), intervals, title in zip(
        axes, [(-6.35, 1.85), (0.05, 1.8)], [INTERVALS, INTERVALS[1:]],
        ["Все корни", "Положительные корни"],
    ):
        xs = [lo + i * (hi - lo) / 500 for i in range(501)]
        ax.plot(xs, [f(x) for x in xs], color="#175a89")
        ax.axhline(0, color="0.35", linewidth=0.8)
        ax.set(xlim=(lo, hi), title=title, xlabel="x", ylabel="f(x)")
        ax.xaxis.set_major_formatter(FuncFormatter(
            lambda value, _: f"{value:g}".replace("-", "−").replace(".", ",")
        ))
        ax.grid(alpha=0.22)
        for a, b in intervals:
            root, _ = bisection(a, b, 1e-14)
            ax.axvspan(a, b, color="#175a89", alpha=0.13)
            ax.scatter(root, 0, color="#a43920", s=15, zorder=3)
    fig.savefig(HERE / "roots.svg", metadata={"Date": None})
    plt.close(fig)


def main():
    methods = [
        ("Деление пополам", bisection),
        ("Ньютон", newton),
        ("Простые итерации", simple_iteration),
    ]
    with (HERE / "results.csv").open("w", newline="", encoding="utf-8") as file:
        out = csv.writer(file)
        out.writerow(["interval", "method", "eps", "root", "error", "iterations"])
        for index, (a, b) in enumerate(INTERVALS, start=1):
            reference, _ = bisection(a, b, 1e-14)
            for name, solve in methods:
                for eps in TOLERANCES:
                    root, count = solve(a, b, eps)
                    out.writerow([
                        index, name, eps, f"{root:.9f}",
                        f"{abs(root - reference):.9f}", count,
                    ])
    plot()


if __name__ == "__main__":
    main()
