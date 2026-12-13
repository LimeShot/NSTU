"""Лабораторная работа 3. Анализ велопоездок Citi Bike в Dask и pandas."""

# Установка: python -m pip install "dask[dataframe]" pandas pyarrow
from pathlib import Path

import dask
import dask.dataframe as dd
import pandas as pd
import pyarrow.parquet as pq

# Исходный Parquet (Citi Bike, сентябрь 2024):
# https://data.source.coop/zluo43/citibike/new_schema_combined_with_geom.parquet/year=2024/month=9/data_0.parquet
DATA = Path(__file__).resolve().parent / "data" / "citibike_2024_09.parquet"
COLUMNS = [
    "started_at", "ended_at", "start_station_id", "end_station_id",
    "start_station_name", "rideable_type",
]


def operations(rides):
    # 1. Индексный срез по датам на таблице суточных подсчётов.
    daily = rides.assign(day=rides["started_at"].dt.floor("D"))
    daily = daily.groupby("day").size().rename("rides").reset_index().set_index("day")
    week = daily.loc["2024-09-02":"2024-09-08", ["rides"]]

    # 2. Lambda вычисляет длительность каждой поездки в минутах.
    timed = rides.assign(
        duration_min=lambda frame: (frame["ended_at"] - frame["started_at"]).dt.total_seconds() / 60,
    )

    # 3. Булева фильтрация для анализа поездок длительностью от 1 до 180 минут.
    valid = timed[timed["duration_min"].between(1, 180)]

    # 4. Для анализа по станциям старта нужны ID и название станции.
    with_start = valid.dropna(subset=["start_station_id", "start_station_name"])

    # 5. Задание 3. Число поездок и средняя длительность по станции старта.
    stations = with_start.groupby("start_station_name").agg(
        rides=("duration_min", "count"), avg_minutes=("duration_min", "mean"),
    )

    # 6. Сортировка станций по числу стартов.
    popular = stations.sort_values("rides", ascending=False)

    # 7. Удаление повторов пар «станция старта, станция финиша».
    routes = valid[["start_station_id", "end_station_id"]].dropna().drop_duplicates()

    # 8. Частоты типов велосипедов.
    bike_types = valid["rideable_type"].value_counts()

    # 9. Скользящее среднее по семи дням с записями в суточной таблице.
    rolling = daily["rides"].rolling(7).mean()

    # 10. Накопительное число поездок с начала месяца.
    cumulative = daily["rides"].cumsum()

    return (
        week, valid["duration_min"].mean(), valid.shape[0], with_start.shape[0],
        stations, popular, routes.shape[0], bike_types, rolling, cumulative,
    )


def main():
    # Parquet. Читаем только нужные столбцы и используем группы строк как партиции.
    metadata = pq.ParquetFile(DATA).metadata
    rides = dd.read_parquet(DATA, columns=COLUMNS, split_row_groups=True)
    print(f"Исходных записей: {metadata.num_rows:,}. Групп строк: {metadata.num_row_groups}.")
    print(f"Партиций Dask: {rides.npartitions}.")

    # Отдельный пример: фильтр первого дня применяется при чтении Parquet.
    filters = [
        ("started_at", ">=", pd.Timestamp("2024-09-01")),
        ("started_at", "<", pd.Timestamp("2024-09-02")),
    ]
    first_day = dd.read_parquet(DATA, columns=["rideable_type"], filters=filters)
    first_day_count = first_day.shape[0].compute()
    print(f"Строк за 1 сентября при чтении с фильтром: {first_day_count:,}.")

    # В pandas считаем поездки по типам велосипеда за 1 сентября.
    first_day_pd = pd.read_parquet(DATA, columns=["rideable_type"], filters=filters)
    print("\nТипы велосипедов за 1 сентября (pandas)")
    print(first_day_pd["rideable_type"].value_counts())

    # Dask выполняет отложенные операции над полным набором.
    (week, mean_minutes, valid_count, start_count, stations, popular, route_count,
     bike_types, rolling, cumulative) = dask.compute(*operations(rides))

    print("\n1. Срез за 2–8 сентября")
    print(week.sort_index())
    print(f"\n2. Средняя длительность после фильтра: {mean_minutes:.2f} мин.")
    print(f"3. Поездок длительностью от 1 до 180 минут: {valid_count:,}.")
    print(f"4. Из них с известной станцией старта: {start_count:,}.")
    print(f"5. Средняя длительность рассчитана для {len(stations):,} названий станций.")
    print("\n6. Пять станций с наибольшим числом стартов")
    print(popular.head().round(2))
    print(f"\n7. Уникальных пар станций: {route_count:,}.")
    print("\n8. Типы велосипедов")
    print(bike_types.sort_values(ascending=False))
    print("\n9. Среднее число стартов за семь дней, последние пять значений")
    print(rolling.sort_index().tail().round(1))
    print("\n10. Накопительное число поездок, последние пять значений")
    print(cumulative.sort_index().tail())


if __name__ == "__main__":
    main()
