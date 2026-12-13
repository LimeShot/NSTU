# Лабораторная работа 1. Установка: pip install dask

# Лабораторная работа 1
# Параллельные вычисления с Dask. Версия для Google Colab.

from dask import delayed
from time import sleep
from random import randint, seed
from math import log

# 1. Скидка на товары

def apply_discount(price):
    sleep(1)
    return price * 0.8  # Скидка 20%.

def get_total(a, b):
    sleep(1)
    return a + b

# Последовательно:

x = apply_discount(100)
y = apply_discount(200)
z = get_total(x, y)
print(z)

# Параллельно:

x = delayed(apply_discount)(100)
y = delayed(apply_discount)(200)
z = delayed(get_total)(x, y)

print(z.compute())

# 2. Сумма случайных чисел

def sum_numbers(numbers):
    sleep(1)
    return sum(numbers)

seed(42)
numbers = [randint(1, 100) for i in range(10)]
print(numbers)

# Последовательно:

x = sum_numbers(numbers[:5])
y = sum_numbers(numbers[5:])
z = get_total(x, y)
print(z)

# Параллельно:

x = delayed(sum_numbers)(numbers[:5])
y = delayed(sum_numbers)(numbers[5:])
z = delayed(get_total)(x, y)

print(z.compute())

# 3. Своя функция — свёртка
# Ядро разворачиваем, считаем только полные наложения на сигнал.

def convolution(x, h, i):
    # Один элемент свёртки.
    result = 0
    for j in range(len(h)):
        result += x[i + j] * h[len(h) - 1 - j]
    return result

signal = [1, 2, 3, 4, 5]
kernel = [2, -1, 3]
n = len(signal) - len(kernel) + 1

# Последовательно:

result = [convolution(signal, kernel, i) for i in range(n)]
print(result)

# Параллельно — каждый элемент результата является отдельной задачей:

tasks = [delayed(convolution)(signal, kernel, i) for i in range(n)]
z = delayed(list)(tasks)

print(z.compute())

# 4. Сумма логарифмов трёх чисел

def logarithm(x):
    sleep(1)
    return log(x)

# Последовательно:

x = logarithm(2)
y = logarithm(3)
z = logarithm(5)
print(x + y + z)

# Параллельно:

x = delayed(logarithm)(2)
y = delayed(logarithm)(3)
z = delayed(logarithm)(5)
total = delayed(sum)([x, y, z])

print(total.compute())

# **Вывод:** результаты совпадают. Dask выполняет независимые задачи параллельно. `sleep(1)` имитирует длительную операцию, как в методичке. Для маленькой свёртки затраты на Dask больше времени самого расчёта.
