#import "report_template.typ": lab-report
#show: lab-report.with(number: 2, title: "Работа с массивами с помощью Dask")

= Цель работы

Освоить создание массивов Dask, выполнение операций над ними и изменение размеров блоков.

Задания:

+ Создать массивы NumPy и Dask, вычислить сумму и среднее, определить размеры массивов и блоков.
+ Создать большой трёхмерный массив и выполнить операции с ним.
+ Изменить размеры блоков с помощью `rechunk` и повторить вычисление.

= Подготовка к работе

Установка библиотек, импорт функций и запуск клиента:

```python
%pip install -q "dask[array,distributed]" graphviz numpy

import sys
import numpy as np
import dask.array as da
from dask.distributed import Client

client = Client(processes=False, threads_per_worker=4,
                n_workers=1, memory_limit="4GB")
client
```

#figure(image("lab2_assets/client_card.png", width: 100%), caption: [Вывод клиента Dask при запуске])


Клиент успешно создан: один рабочий узел и четыре потока.

Время измерено командой #box[`%%time`] при сохранённом локальном запуске ноутбука. При запуске в Google Colab значения могут отличаться.

#pagebreak(weak: true)
= Задание 1. Создание массивов и работа с блоками

== Случайный массив

Создаётся массив размером 10 000 × 10 000 с блоками 1000 × 1000. Массив складывается с транспонированным. Затем выбирается каждая вторая строка и столбцы начиная с 5000, после чего вычисляется среднее по строкам.

```python
da.random.seed(42)
x = da.random.random((10000, 10000), chunks=(1000, 1000))
y = x + x.T
z = y[::2, 5000:].mean(axis=1)
z

random_result = z.compute()
print("Форма результата:", random_result.shape)
print("Первые значения:", random_result[:5])
```

*Результат:*

```text
Форма результата: (5000,)
Первые значения: [1.00114113 0.99160989 1.00755624 0.99121573 0.99342518]
```

Время вычисления — *351~мс*. Получено 5000 средних значений, близких к единице.


#pagebreak(weak: true)
== Преобразование NumPy в Dask

Массив 4 × 4 из чисел от 1 до 16 разделён на четыре блока размером 2 × 2. Для него вычисляется сумма всех элементов.

```python
narr = np.array([
    [1, 2, 3, 4],
    [5, 6, 7, 8],
    [9, 10, 11, 12],
    [13, 14, 15, 16]
])
darr = da.from_array(narr, chunks=(2, 2))
print("Блоки:", darr.chunks)

darr.sum().visualize(rankdir="LR")

small_sum = darr.sum().compute()
print("Сумма:", small_sum)
```

#figure(image("lab2_assets/sum_graph.png", width: 100%, height: 75mm, fit: "contain"), caption: [Граф вычисления суммы четырёх блоков])

*Результат:*

```text
Блоки: ((2, 2), (2, 2))
Сумма: 136
```

Сумма равна *136*. Время выполнения — *23,6~мс*. Сначала суммируются элементы отдельных блоков, затем складываются частичные суммы.


#pagebreak(weak: true)
== Массивы из единиц

Создаются массивы размером 10 000 × 12 000. Сначала Dask выбирает блоки автоматически, затем задаётся размер блока 5000 × 4000: получается шесть блоков. В обоих массивах находится среднее значение.

```python
shape = (10000, 12000)
ones_np = np.ones(shape)

ones_da = da.ones(shape)
ones_da

chunk_shape = (5000, 4000)
ones_da = da.ones(shape, chunks=chunk_shape)
print("Форма:", ones_da.shape)
print("Количество блоков:", ones_da.npartitions)
ones_da

numpy_mean = ones_np.mean()
print("Среднее NumPy:", numpy_mean)

mean_of_ones_da = ones_da.mean()

dask_mean = mean_of_ones_da.compute()
print("Среднее Dask:", dask_mean)

mean_of_ones_da.visualize(rankdir="LR")
```

*Результат:* среднее значение NumPy и Dask равно *1,0*.


Время вычисления среднего: NumPy — *21,7~мс*, Dask — *28,8~мс*. Подготовка операции `ones_da.mean()` заняла *750~мкс*; результат получен после вызова `compute()`.

#figure(image("lab2_assets/mean_graph.png", width: 100%, height: 100mm, fit: "contain"), caption: [Граф вычисления среднего значения массива из шести блоков])


#pagebreak(weak: true)
== Тип и объём данных

После вызова `compute()` получается массив NumPy. Определим размеры объектов и полный объём данных массива Dask.

```python
print("Тип после compute():", type(ones_da.compute()))

def var_size(value):
    return sys.getsizeof(value) / 1024**2

print("Форма NumPy:", ones_np.shape)
print("Форма Dask:", ones_da.shape)
print(f"Объект NumPy: {var_size(ones_np):.2f} МиБ")
print(f"Объект Dask: {var_size(ones_da):.6f} МиБ")
print(f"Объём данных Dask: {ones_da.nbytes / 1024**2:.2f} МиБ")
del ones_np
```

*Результат:*

```text
Тип после compute(): <class 'numpy.ndarray'>
Форма NumPy: (10000, 12000)
Форма Dask: (10000, 12000)
Объект NumPy: 915.53 МиБ
Объект Dask: 0.000084 МиБ
Объём данных Dask: 915.53 МиБ
```

Полный объём данных составляет *915,53 МиБ*. Маленький размер объекта Dask не включает данные его блоков.


#pagebreak(weak: true)
= Задание 2. Большой массив и операции с ним

Создаётся массив из единиц размером 2000 × 200 × 2000. Он складывается с транспонированным массивом. Затем выбирается каждая вторая строка по первой оси и вычисляется среднее по третьей оси.

```python
big_shape = (2000, 200, 2000)
big_da = da.ones(big_shape)
print(f"Объём данных: {big_da.nbytes / 1024**3:.2f} ГиБ")
print("Количество блоков:", big_da.npartitions)
big_da

z_da = (big_da + big_da.T)[::2, :].mean(axis=2)
result = z_da.compute()
print("Форма результата:", result.shape)
print("Начало результата:", result[:3, :5])

z_da.dask.visualize(rankdir="TB")
```

#figure(
  grid(columns: (1fr, 1fr), gutter: 5mm,
    image("lab2_assets/big_cube.svg", width: 100%, height: 75mm, fit: "contain"),
    image("lab2_assets/big_graph.png", width: 100%, height: 75mm, fit: "contain"),
  ), caption: [Блоки большого массива и граф вычислений],
)

*Результат:*

```text
Объём данных: 5.96 ГиБ
Количество блоков: 49
Форма результата: (1000, 200)
Начало результата: [[2. 2. 2. 2. 2.]
 [2. 2. 2. 2. 2.]
 [2. 2. 2. 2. 2.]]
```

Объём массива — *5,96 ГиБ*, число исходных блоков — *49*. Получен массив размером *1000 × 200*, состоящий из двоек. Время вычисления — *597~мс*.


#pagebreak(weak: true)
= Задание 3. Изменение размера блоков

Для большого массива устанавливаются блоки размером 50 × 50 × 50. Затем повторяется операция из второго задания.

```python
new_chunk_shape = (50, 50, 50)
rechunked_big_da = big_da.rechunk(new_chunk_shape)
print("Новые размеры блоков:", rechunked_big_da.chunksize)
print("Количество блоков:", rechunked_big_da.npartitions)
rechunked_big_da

z_da_rechunked = (rechunked_big_da + rechunked_big_da.T)[::2, :].mean(axis=2)
result_rechunked = z_da_rechunked.compute()
print("Форма результата:", result_rechunked.shape)
print("Начало результата:", result_rechunked[:3, :5])

z_da_rechunked.dask.visualize(rankdir="TB")
```

#figure(
  grid(columns: (1fr, 1fr), gutter: 5mm,
    image("lab2_assets/rechunk_cube.svg", width: 100%, height: 85mm, fit: "contain"),
    image("lab2_assets/rechunk_graph.png", width: 100%, height: 85mm, fit: "contain"),
  ), caption: [Блоки после rechunk и граф вычислений],
)

*Результат:*

```text
Новые размеры блоков: (50, 50, 50)
Количество блоков: 6400
Форма результата: (1000, 200)
Начало результата: [[2. 2. 2. 2. 2.]
 [2. 2. 2. 2. 2.]
 [2. 2. 2. 2. 2.]]
```

После изменения разбиения получается *6400 блоков*. Результат сохраняется: массив *1000 × 200* из двоек. Время выполнения — *14,6~с*. В этом примере более мелкие блоки замедлили вычисление: увеличилось число задач.

Завершение работы клиента:

```python
client.close()
```


= Заключение

Выполнены все три задания. Созданы массивы NumPy и Dask, вычислены суммы и средние значения, построены графы вычислений. Изменение размеров блоков сохранило результат, но повлияло на время выполнения.


