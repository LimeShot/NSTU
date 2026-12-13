#set document(title: "Лабораторная работа №1. Решение нелинейных алгебраических уравнений", author: "Чумаков Илья")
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
#show figure.caption: set par(first-line-indent: 0pt, justify: false)
#show figure.caption: set text(size: 12pt)
#show figure.where(kind: table): set figure.caption(position: top, separator: [ — ])
#show figure.where(kind: table): set align(left)

#show raw.where(block: true): it => block(
  width: 100%,
  breakable: true,
  fill: luma(248),
  stroke: 0.4pt + luma(192),
  inset: (x: 8pt, y: 6pt),
  {
    set text(size: 8.5pt, font: "DejaVu Sans Mono")
    set par(first-line-indent: 0pt, justify: false, leading: 0.35em)
    it
  },
)

#let decimal(value) = value.replace(".", ",").replace("-", "−")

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

#let title-page(number, topic) = {
  set par(first-line-indent: 0pt, justify: false, leading: 0.47em)
  let date = "«___» __________ 2026 г."
  let signature(details) = stack(
    spacing: 5mm,
    details,
    box(width: 43mm)[
      #line(length: 100%, stroke: 0.5pt)
      #align(center)[(подпись)]
    ],
  )

  block(width: 100%, height: 100%)[
    #place(top + center, text(size: 11pt)[
      МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ РОССИЙСКОЙ ФЕДЕРАЦИИ
    ])
    #place(top + center, dy: 11mm, text(size: 11pt)[
      «НОВОСИБИРСКИЙ ГОСУДАРСТВЕННЫЙ ТЕХНИЧЕСКИЙ УНИВЕРСИТЕТ»
    ])
    #place(top + center, dy: 20mm, line(length: 100%, stroke: 0.5pt))
    #place(top + center, dy: 29mm, [Кафедра вычислительной техники])
    #place(top + center, dy: 51mm, image("nstu-logo.svg", width: 26mm, alt: "НГТУ НЭТИ"))

    #place(top + center, dy: 111mm, align(center, stack(
      spacing: 4.5mm,
      text(size: 17pt, weight: "bold")[ОТЧЁТ],
      [*по лабораторной работе № #number*],
      [*по дисциплине:* «Современные численные методы»],
      [*Тема:* «#topic»],
      [Вариант 8],
    )))

    #place(top + left, dy: 173mm, signature([
      Выполнил:\
      Студент гр. АТМ-25, АВТФ\
      _Чумаков И. В._\
      #date
    ]))
    #place(top + right, dy: 173mm, box(width: 65mm, align(left, signature([
      Проверил:\
      _Профессор кафедры ВТ, д.т.н._\
      _Зеркаль С. М._\
      #date
    ]))))

    #place(top + center, dy: 236mm, [Новосибирск])
    #place(top + center, dy: 247mm, [2026])
  ]
}

#title-page(1, [Решение нелинейных алгебраических уравнений])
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

= Цель работы и задание

Найти корни нелинейного уравнения методами деления отрезка пополам, Ньютона и простых итераций. Сравнить точность и число итераций при $epsilon = 0.01$, $0.001$ и $0.0001$. Исходные данные взяты из задания № 8 методички, вариант 8.
$ f(x) = x^3 + 4 x^2 - 10 x + 4 = 0. $

= Изоляция корней

По графику (#ref(<graph>, supplement: [рис.])) выбраны три отрезка. На концах каждого $f(x)$ имеет разные знаки, а производная $f'(x) = 3 x^2 + 8 x - 10$ сохраняет знак. Поэтому на каждом отрезке есть ровно один корень. Многочлен третьей степени имеет не более трёх действительных корней, значит найдены все.

#figure(image("roots.svg", width: 100%), supplement: [Рисунок],
  caption: [График функции и выбранные отрезки изоляции]) <graph>

#results-table(
  [Отрезки изоляции и опорные значения корней],
  (0.95fr, 0.85fr, 0.85fr, 1.15fr),
  ([Отрезок], [$f(a)$], [$f(b)$], [Корень]),
  (
    ([[−6,10; −5,60]], [−13,141000], [9,824000], [−5,832211655]),
    ([[0,25; 0,75]], [1,765625], [−0,828125], [0,524437956]),
    ([[1,15; 1,65]], [−0,689125], [2,882125], [1,307773698]),
  ),
  alignments: (center, right, right, right),
)

Опорные значения получены делением пополам с точностью $10^(-14)$. Они использованы для вычисления фактической погрешности $|x - x_"оп"|$.

#pagebreak()
= Методы решения

== Деление пополам

После вычисления значения функции в середине сохраняем половину отрезка, на концах которой знаки различаются. Останавливаемся, когда половина длины отрезка не превышает $epsilon$. Ответом служит середина оставшегося отрезка.

== Метод Ньютона

Начинаем с середины отрезка и применяем формулу
$ x_(k+1) = x_k - frac(f(x_k), f'(x_k)). $
На каждом отрезке $f''$ сохраняет знак, а в его середине $f(x_0) f''(x_0) > 0$. Поэтому последовательность сходится к корню внутри отрезка. Останавливаемся при $frac(|f(x_(k+1))|, m) <= epsilon$, где $m = min_(x in [a,b]) |f'(x)|$. По теореме Лагранжа это верхняя оценка ошибки.

== Метод простых итераций

Из той же начальной точки вычисляем
$ x_(k+1) = x_k - tau f(x_k), quad tau = frac("sgn"(f'(a)), M), quad M = max_(x in [a,b]) |f'(x)|. $
Производная функции перехода лежит в пределах от $0$ до $q = 1 - m/M < 1$. Функция перехода возрастает, причём левый конец сдвигается вправо, а правый влево, поэтому приближения остаются внутри отрезка. Критерий остановки $q/(1-q) |x_(k+1) - x_k| <= epsilon$ ограничивает ошибку корня.

#pagebreak()
= Результаты расчётов

#let data = csv("results.csv").slice(1)
#let iterations(index, caption) = results-table(
  caption,
  (1.45fr, 0.6fr, 0.95fr, 0.9fr, 0.7fr),
  ([Метод], [$epsilon$], [Корень], [Погрешность], [Итерации]),
  data.filter(row => row.first() == index).map(row => (
    row.at(1), ..row.slice(2).map(decimal),
  )),
  alignments: (left, right, right, right, center),
)
#iterations("1", [Расчёт на отрезке [−6,10; −5,60]])

#iterations("2", [Расчёт на отрезке [0,25; 0,75]])

#iterations("3", [Расчёт на отрезке [1,15; 1,65]])

= Вывод

Все три метода достигли заданной точности. Деление пополам потребовало 5, 8 и 12 итераций при последовательном уменьшении $epsilon$. Метод Ньютона сходился за 1–3 итерации и при $epsilon = 0.0001$ дал наименьшую фактическую погрешность для всех трёх корней. Метод простых итераций потребовал от 1 до 12 шагов. Дольше всего он сходился на третьем отрезке, где коэффициент сжатия $q$ был наибольшим.

#pagebreak()
= Листинг программы

== Численные методы

#let source = read("solve.py")
#let plot-start = source.match(regex("(?m)^def plot")).start
#raw(source.slice(0, plot-start).trim(), lang: "python", block: true)

#pagebreak()
== График и запись результатов

#raw(source.slice(plot-start).trim(), lang: "python", block: true)
