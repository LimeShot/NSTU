#set document(title: "Лабораторная работа №3. Dask DataFrame", author: "Чумаков Илья")
#set page(paper: "a4", margin: (left: 30mm, right: 15mm, top: 20mm, bottom: 20mm))
#set text(font: "Liberation Serif", size: 14pt, lang: "ru", region: "RU")
#set par(
  justify: true,
  first-line-indent: (amount: 7mm, all: true),
  leading: 0.58em,
  spacing: 0.55em,
)
#set heading(numbering: "1.1")
#show heading: it => block(
  above: if it.level == 1 { 15pt } else { 10pt },
  below: if it.level == 1 { 15pt } else { 10pt },
  sticky: true,
  {
    set par(first-line-indent: 0pt, justify: false)
    set text(size: if it.level == 1 { 16pt } else { 14pt }, weight: "bold")
    if it.numbering != none {
      counter(heading).display(it.numbering)
      h(0.5em)
    }
    it.body
  },
)
#show math.equation.where(block: true): set block(above: 5pt, below: 7pt)
#set figure(gap: 5pt)
#set figure(supplement: [Рисунок])
#show figure.caption: set par(first-line-indent: 0pt, justify: false)
#show figure.caption: set text(size: 12pt)
#show figure: set figure.caption(separator: [ — ])
#show figure.where(kind: table): set figure.caption(position: top)
#show figure.where(kind: table): set align(left)

#show raw.where(block: true): it => block(
  width: 100%,
  breakable: true,
  fill: luma(248),
  stroke: 0.4pt + luma(192),
  inset: (x: 8pt, y: 6pt),
  {
    set text(size: 8.5pt, font: "Noto Sans Mono")
    set par(first-line-indent: 0pt, justify: false, leading: 0.35em)
    it
  },
)

#let results-table(caption, widths, headers, rows, alignments: right) = block(
  above: 9pt,
  below: 10pt,
  figure(
    {
      set text(size: 11pt)
      set par(first-line-indent: 0pt, justify: false, leading: 0.32em)
      table(
        columns: widths,
        align: alignments,
        stroke: 0.45pt + luma(124),
        inset: (x: 5pt, y: 3.6pt),
        fill: (x, y) => if y == 0 { luma(240) },
        table.header(..headers.map(h => table.cell(align: center + horizon, strong(h)))),
        ..rows.flatten(),
      )
    },
    kind: table,
    supplement: [Таблица],
    caption: caption,
  )
)

#let operations = counter("operations")
#let operation(title) = [
  #operations.step()#context strong([Операция #operations.display("1") — #title.])
]

#{
  set par(first-line-indent: 0pt, justify: false, leading: 0.47em)

  block(width: 100%, height: 100%)[
    #place(top + center, text(size: 11pt)[
      МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ РОССИЙСКОЙ ФЕДЕРАЦИИ
    ])
    #place(top + center, dy: 11mm, text(size: 11pt)[
      «НОВОСИБИРСКИЙ ГОСУДАРСТВЕННЫЙ ТЕХНИЧЕСКИЙ УНИВЕРСИТЕТ»
    ])
    #place(top + center, dy: 20mm, line(length: 100%, stroke: 0.5pt))
    #place(top + center, dy: 29mm, [Кафедра систем сбора и обработки данных])
    #place(top + center, dy: 51mm, image("assets/nstu-logo.svg", width: 26mm, alt: "НГТУ НЭТИ"))

    #place(top + center, dy: 110mm, align(center, box(width: 127mm, stack(
      spacing: 4.5mm,
      text(size: 17pt, weight: "bold")[ОТЧЁТ],
      [*по лабораторной работе № 3*],
      [*по дисциплине:* «Распределенные информационные системы и базы данных»],
      [*Тема* — работа с Dask DataFrame],
    ))))

    #place(top + left, dy: 173mm, [
      Выполнил:#linebreak()
      Студент гр. АТМ-25, АВТФ#linebreak()
      _Чумаков И. В._
    ])
    #place(top + right, dy: 173mm, box(width: 65mm, align(left)[
      Преподаватель:#linebreak()
      _Павлова Анна Илларионовна_
    ]))

    #place(top + center, dy: 236mm, [Новосибирск])
    #place(top + center, dy: 247mm, [2026])
  ]
}
#pagebreak()
#set page(numbering: "1", number-align: center)

#align(center, text(size: 16pt, weight: "bold")[Содержание])
#v(12pt)
#{
  set par(first-line-indent: 0pt, justify: false)
  show outline.entry: set text(size: 13pt)
  show outline.entry: it => {
    it
    v(3pt)
  }
  outline(title: none, depth: 2, indent: auto)
}
#pagebreak()


= Цель работы

Освоить обработку больших таблиц с помощью Dask DataFrame. Выполнить десять операций на самостоятельно выбранном наборе данных, включая индексный срез и вычисление с помощью лямбда-функции.

В задании 3 среднее рассчитывается по группам. Для велопоездок группой служит станция старта, а измеряемой величиной — длительность поездки в минутах.

= Исходные данные и чтение Parquet

Файл `citibike_2024_09.parquet` содержит 4~996~265 обезличенных поездок Citi Bike в Нью-Йорке. Он занимает 253~МиБ и содержит 77 групп строк. Все старты пришлись на 1–30 сентября 2024 года. Последняя поездка закончилась 1 октября.

#results-table(
  [Назначение столбцов и пропуски в исходных данных],
  (40mm, 1fr, 22mm),
  ([Столбец], [Зачем используется], [Пропуски]),
  (
    ([`started_at`], [День старта и расчёт длительности], [0]),
    ([`ended_at`], [Время финиша для расчёта длительности], [0]),
    ([`start_station_id`], [Идентификатор начальной станции для подсчёта пар], [4~457]),
    ([`end_station_id`], [Идентификатор конечной станции для подсчёта пар], [13~309]),
    ([`start_station_name`], [Группировка по названию станции старта], [4~457]),
    ([`rideable_type`], [Подсчёт поездок по типу велосипеда], [0]),
  ),
  alignments: (left, left, right),
)

В полном наборе 3~320~714 поездок на электровелосипедах и 1~675~551 на обычных. По `columns` Dask читает шесть из 15 столбцов файла. Параметр `split_row_groups=True` даёт 77 партиций Dask.

```python
rides = dd.read_parquet(DATA, columns=COLUMNS, split_row_groups=True)
```

При чтении одного столбца использован фильтр по времени старта. Левая граница соответствует полуночи 1 сентября, правая — полуночи 2 сентября и исключается из интервала.

```python
filters = [
    ("started_at", ">=", pd.Timestamp("2024-09-01")),
    ("started_at", "<", pd.Timestamp("2024-09-02")),
]
first_day = dd.read_parquet(DATA, columns=["rideable_type"], filters=filters)
first_day_count = first_day.shape[0].compute()

first_day_pd = pd.read_parquet(DATA, columns=["rideable_type"], filters=filters)
first_day_pd["rideable_type"].value_counts()
```

Dask насчитал 128~440 записей за 1 сентября. В pandas подсчитано число поездок этого дня по типам велосипеда. Операции Dask образуют граф вычислений. Вызов `dask.compute` выполняет расчёт и возвращает итоговые таблицы, ряды и отдельные числа.

#pagebreak()

= Операции с велопоездками

== Срез, длительность и очистка

#operation[Индексный срез] Сначала подсчитано число стартов по каждому дню. Затем из суточной таблицы с индексом `day` выбран период со 2 по 8 сентября включительно. Срез вернул семь строк. За 2 сентября учтено 144~360 поездок, за 8 сентября — 160~097.

```python
week = daily.loc["2024-09-02":"2024-09-08", ["rides"]]
```

#operation[Лямбда-функция] Разность между временем финиша и старта преобразована в секунды и поделена на 60. Результат записан в столбец `duration_min`.

```python
timed = rides.assign(duration_min=lambda frame:
    (frame["ended_at"] - frame["started_at"]).dt.total_seconds() / 60)
```

#operation[Фильтрация] Для дальнейшего анализа сохранены поездки длительностью от 1 до 180 минут включительно. Границы позволяют исключить слишком короткие и аномально длинные записи. Суточные счётчики, скользящее среднее и накопительная сумма строятся по всем исходным записям.

#operation[Обработка пропусков] Перед группировкой по станции старта исключены записи без её идентификатора или названия. Записи без станции финиша также исключены из подсчёта уникальных маршрутов.

```python
valid = timed[timed["duration_min"].between(1, 180)]
with_start = valid.dropna(subset=["start_station_id", "start_station_name"])
```

== Средняя длительность по станции старта

#operation[Группировка и агрегация] Для каждого названия начальной станции рассчитаны количество поездок и средняя длительность. Среднее учитывает все подходящие поездки станции из разных партиций.

```python
stations = with_start.groupby("start_station_name").agg(
    rides=("duration_min", "count"), avg_minutes=("duration_min", "mean"),
)
```

#operation[Сортировка] Таблица отсортирована по числу стартов по убыванию. В итоговую выборку вошли пять станций с наибольшим числом стартов.

#results-table(
  [Пять станций по количеству стартов],
  (1fr, 31mm, 36mm),
  ([Станция], [Поездки], [Среднее, мин]),
  (
    ([W 21 St & 6 Ave], [17~433], [10,35]),
    ([Broadway & E 14 St], [16~511], [10,84]),
    ([Broadway & W 58 St], [16~481], [17,26]),
    ([8 Ave & W 31 St], [16~100], [13,17]),
    ([West St & Chambers St], [15~891], [16,76]),
  ),
  alignments: (left, right, right),
)

После фильтра по длительности осталось 4~989~505 поездок со средним временем 13,00~мин. Для 4~985~084 поездок известна начальная станция. Группировка по её названию дала 2~140 групп.

#pagebreak()

== Маршруты и типы велосипедов

#operation[Удаление дубликатов] Из таблицы выбраны идентификаторы станций старта и финиша. Метод `drop_duplicates()` оставил по одной строке для каждой упорядоченной пары. Получено 725~008 пар.

#operation[Подсчёт частот] Метод `value_counts()` подсчитал поездки по типу велосипеда. На электровелосипедах совершено 3~315~992 поездки, на обычных — 1~673~513. Доля электровелосипедов среди поездок после фильтра составила 66,5~%.

== Динамика числа поездок

#operation[Скользящее среднее] Метод `rolling(7).mean()` сглаживает суточный ряд. В данных есть записи за каждый день месяца, поэтому окно из семи наблюдений соответствует календарной неделе. На 30 сентября среднее за последние семь дней составило 145~965 поездок в день.

#figure(
  image("assets/daily-rides.png", width: 100%, alt: "Поездки за день и их среднее за семь дней"),
  caption: [Суточное число поездок в сентябре 2024 года],
)

#operation[Накопительная сумма] Метод `cumsum()` прибавляет число поездок очередного дня к итогу предыдущих дней. К концу сентября накопительный итог составил 4~996~265 поездок.

= Вывод

Десять операций выполнены на полном наборе Citi Bike за месяц. С помощью среза выделена неделя, лямбда-функция рассчитала длительность, а группировка показала среднюю длительность поездки по станции старта. Больше всего стартов зафиксировано на W 21 St & 6 Ave — 17~433 поездки со средним временем 10,35~мин.

= Использованные материалы

- #link("https://citibikenyc.com/system-data")[Citi Bike. Описание и история велопоездок]
- #link("https://source.coop/zluo43/citibike/new_schema_combined_with_geom.parquet/year=2024/month=9/data_0.parquet")[Source Cooperative. Исходный Parquet за сентябрь 2024 года]
- #link("https://docs.dask.org/en/stable/dataframe-parquet.html")[Dask. Чтение Parquet в Dask DataFrame]
