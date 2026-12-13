# Лабораторная работа 2. Работа с массивами Dask
# Установка: pip install "dask[array,distributed]" graphviz numpy

# Лабораторная работа 2
# Работа с массивами с помощью Dask. Версия для Google Colab.

import sys
import numpy as np
import dask.array as da
from dask.distributed import Client

client = Client(processes=False, threads_per_worker=4,
                n_workers=1, memory_limit="4GB")
client

# Задание 1. Создание массивов и работа с блоками

# Случайный массив: складываем его с транспонированным и находим средние значения выбранных строк.

da.random.seed(42)
x = da.random.random((10000, 10000), chunks=(1000, 1000))
y = x + x.T
z = y[::2, 5000:].mean(axis=1)
z

random_result = z.compute()
print("Форма результата:", random_result.shape)
print("Первые значения:", random_result[:5])

# Преобразуем массив NumPy 4 × 4 в массив Dask и вычислим сумму.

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

# Создадим массивы из единиц средствами NumPy и Dask. Для Dask зададим блоки 5000 × 4000.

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

print("Тип после compute():", type(ones_da.compute()))

# Посмотрим размеры объектов и полный объём данных массива.

def var_size(value):
    return sys.getsizeof(value) / 1024**2

print("Форма NumPy:", ones_np.shape)
print("Форма Dask:", ones_da.shape)
print(f"Объект NumPy: {var_size(ones_np):.2f} МиБ")
print(f"Объект Dask: {var_size(ones_da):.6f} МиБ")
print(f"Объём данных Dask: {ones_da.nbytes / 1024**2:.2f} МиБ")
del ones_np

# Задание 2. Создание большого массива и операции с ним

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

# Задание 3. Изменение размера блоков (rechunk)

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

client.close()

# **Вывод:** созданы массивы NumPy и Dask, выполнены операции с блоками и изменение их размера. Сумма чисел от 1 до 16 равна 136, среднее массива единиц — 1. После rechunk значения большого массива и результат вычисления сохраняются.
