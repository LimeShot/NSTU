import csv
from math import asin, fsum, log2, pi, sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent


def f(x):
    return 3 / sqrt(1 - x * x)


def integrate(a, b, n):
    h = (b - a) / n
    values = [f(a + i * h) for i in range(n + 1)]
    right = h * fsum(values[1:])
    midpoint = h * fsum(f(a + (i + 0.5) * h) for i in range(n))
    trapezoid = h * ((values[0] + values[-1]) / 2 + fsum(values[1:-1]))
    simpson = h / 3 * (
        values[0] + values[-1]
        + 4 * fsum(values[1:-1:2]) + 2 * fsum(values[2:-1:2])
    )
    return right, midpoint, trapezoid, simpson


def main():
    a, b = -pi / 4, pi / 4
    exact = 6 * asin(pi / 4)
    print(f"I = {exact:.15f}")
    names = ("Правые прямоугольники", "Средние прямоугольники", "Трапеции", "Симпсон")
    partitions = (10, 20, 40)
    estimates = [integrate(a, b, n) for n in partitions]
    with (HERE / "results.csv").open("w", newline="", encoding="utf-8") as file:
        out = csv.writer(file)
        out.writerow(["method", "n", "estimate", "error", "order"])
        for name, values in zip(names, zip(*estimates)):
            previous = None
            for n, value in zip(partitions, values):
                error = abs(value - exact)
                order = "—" if previous is None else f"{log2(previous / error):.3f}"
                out.writerow([name, n, f"{value:.10f}", f"{error:.10f}", order])
                previous = error


if __name__ == "__main__":
    main()
