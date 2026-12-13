#import "report_template.typ": lab-report
#show: lab-report.with(number: 1, title: "Параллельные вычисления с Dask")

= Цель работы

Цель работы — изучить возможности Dask на примерах последовательного и параллельного выполнения вычислений.

Выполнить следующие задания в обоих вариантах:

+ Рассчитать скидку на товары и их общую стоимость.
+ Найти сумму случайных чисел.
+ Реализовать собственную функцию — одномерную свёртку.
+ Найти сумму логарифмов трёх чисел.

Установка библиотек и подключение функций:

```python
%pip install -q dask graphviz

from dask import delayed
from time import sleep
from random import randint, seed
from math import log
```

= Расчёт скидки на товары

Применить скидку 20 % к товарам стоимостью 100 и 200 и найти общую стоимость.

```python
def apply_discount(price):
    sleep(1)
    return price * 0.8

def get_total(a, b):
    sleep(1)
    return a + b

# Последовательно
x = apply_discount(100)
y = apply_discount(200)
z = get_total(x, y)
print(z)

# Параллельно
x = delayed(apply_discount)(100)
y = delayed(apply_discount)(200)
z = delayed(get_total)(x, y)
z.visualize()
print(z.compute())
```

#figure(
  image("lab1_assets/discount_graph.png", width: 100%, height: 40mm, fit: "contain"),
  caption: [Граф вычислений для расчёта скидок],
)

*Результат:* цены после скидки — 80 и 160. Общая стоимость в обеих версиях — *240*.

*Время выполнения:* последовательно — около *3~с*, параллельно — *2~с*. Расчёт двух скидок выполняется одновременно, после чего складываются полученные цены.

#pagebreak(weak: true)
= Сумма случайных чисел

Сгенерировать десять случайных чисел от 1 до 100 и найти их сумму. Используется функция `get_total` из первого задания.

```python
def sum_numbers(numbers):
    sleep(1)
    return sum(numbers)

seed(42)
numbers = [randint(1, 100) for i in range(10)]
print(numbers)

# Последовательно
x = sum_numbers(numbers[:5])
y = sum_numbers(numbers[5:])
z = get_total(x, y)
print(z)

# Параллельно
x = delayed(sum_numbers)(numbers[:5])
y = delayed(sum_numbers)(numbers[5:])
z = delayed(get_total)(x, y)
z.visualize()
print(z.compute())
```

#figure(
  image("lab1_assets/sum_graph.png", width: 100%, height: 45mm, fit: "contain"),
  caption: [Граф вычислений суммы случайных чисел],
)

*Результат:*

```text
Числа: [82, 15, 4, 95, 36, 32, 29, 18, 95, 14]
Последовательно: 420
Параллельно: 420
```

*Время выполнения:* последовательно — около *3~с*, параллельно — *2~с*. Суммы двух половин списка вычисляются одновременно, затем складываются.

#pagebreak(weak: true)
= Собственная функция — свёртка

Вычислить свёртку сигнала `[1, 2, 3, 4, 5]` с ядром `[2, -1, 3]`. Учитываются только полные наложения ядра на сигнал.

```python
def convolution(x, h, i):
    result = 0
    for j in range(len(h)):
        result += x[i + j] * h[len(h) - 1 - j]
    return result

signal = [1, 2, 3, 4, 5]
kernel = [2, -1, 3]
n = len(signal) - len(kernel) + 1

# Последовательно
result = [convolution(signal, kernel, i) for i in range(n)]
print(result)

# Параллельно
tasks = [delayed(convolution)(signal, kernel, i)
         for i in range(n)]
z = delayed(list)(tasks)
z.visualize()
print(z.compute())
```

#figure(
  image("lab1_assets/convolution_graph.png", width: 100%, height: 55mm, fit: "contain"),
  caption: [Граф вычислений свёртки],
)

*Результат:*

```text
Последовательно: [7, 11, 15]
Параллельно: [7, 11, 15]
```

*Время выполнения:* последовательно — *26,2~мкс*, параллельно — *1,03~мс*. Для трёх элементов расчёт очень короткий, поэтому создание и выполнение задач Dask занимают больше времени, чем обычный цикл.

#pagebreak(weak: true)
= Сумма логарифмов трёх чисел

Вычислить сумму натуральных логарифмов чисел 2, 3 и 5.

```python
def logarithm(x):
    sleep(1)
    return log(x)

# Последовательно
x = logarithm(2)
y = logarithm(3)
z = logarithm(5)
print(x + y + z)

# Параллельно
x = delayed(logarithm)(2)
y = delayed(logarithm)(3)
z = delayed(logarithm)(5)
total = delayed(sum)([x, y, z])
total.visualize()
print(total.compute())
```

#figure(
  image("lab1_assets/logs_graph.png", width: 100%, height: 50mm, fit: "contain"),
  caption: [Граф вычислений суммы логарифмов],
)

*Результат:*

```text
Последовательно: 3.401197381662155
Параллельно: 3.4011973816621555
```

*Время выполнения:* последовательно — около *3~с*, параллельно — *1~с*. Три логарифма вычисляются независимо, поэтому соответствующие операции выполняются одновременно.

= Заключение

Выполнены все четыре задания. Результаты последовательных и параллельных вычислений совпали с учётом точности вычислений. В примерах с задержкой `sleep(1)` параллельное выполнение сократило общее время ожидания. Для маленькой свёртки быстрее оказался обычный цикл.