import csv
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
A = [[Fraction(value, 100) for value in row] for row in (
    (286, 14, -76, -96),
    (14, 238, -96, -28),
    (-76, -96, 337, 66),
    (-96, -28, 66, 290),
)]
B = [1, 2, 3, 4]
N = len(B)


def minor(matrix, i, j):
    return [row[:j] + row[j + 1:] for k, row in enumerate(matrix) if k != i]


def det(matrix):
    if len(matrix) == 1:
        return matrix[0][0]
    return sum(value * (-1)**j * det(minor(matrix, 0, j))
               for j, value in enumerate(matrix[0]))


def exact_solutions():
    delta = det(A)
    inverse = [[(-1)**(i + j) * det(minor(A, j, i)) / delta
                for j in range(N)] for i in range(N)]
    from_inverse = [sum(a * b for a, b in zip(row, B)) for row in inverse]
    deltas = [det([row[:j] + [B[i]] + row[j + 1:] for i, row in enumerate(A)])
              for j in range(N)]
    return delta, deltas, from_inverse, [value / delta for value in deltas]


def iterate(a, b, eps, q, seidel):
    x = [b[i] / a[i][i] for i in range(N)]
    for count in range(1, 1001):
        next_x = x.copy()
        for i in range(N):
            values = next_x if seidel else x
            off_diag = sum(a[i][j] * values[j] for j in range(N) if j != i)
            next_x[i] = (b[i] - off_diag) / a[i][i]
        step = max(abs(u - v) for u, v in zip(next_x, x))
        if q / (1 - q) * step <= eps:
            return next_x, count
        x = next_x
    raise RuntimeError("Iteration limit exceeded")


def main():
    delta, deltas, exact, cramer = exact_solutions()
    assert exact == cramer
    assert [sum(a * x for a, x in zip(row, exact)) for row in A] == B
    print("det A =", delta, "det A_i =", *deltas)
    print("x =", *exact)
    a = [[float(value) for value in row] for row in A]
    q = max(sum(abs(row[j]) / abs(row[i]) for j in range(N) if j != i)
            for i, row in enumerate(a))
    with (HERE / "results.csv").open("w", newline="", encoding="utf-8") as file:
        out = csv.writer(file)
        out.writerow(["method", "x1", "x2", "x3", "x4", "error", "eps", "iterations"])
        for name, seidel in [("Простые итерации", False), ("Гаусс — Зейдель", True)]:
            for eps in (0.01, 0.001, 0.0001):
                x, count = iterate(a, B, eps, q, seidel)
                error = max(abs(value - float(ref)) for value, ref in zip(x, exact))
                out.writerow([name, *(f"{value:.8f}" for value in x),
                              f"{error:.8f}", eps, count])


if __name__ == "__main__":
    main()
