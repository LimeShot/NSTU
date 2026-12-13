#set document(title: "Лабораторная работа №3. Численное интегрирование", author: "Чумаков Илья")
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

#title-page(3, [Численное интегрирование])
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

Вычислить интеграл аналитически и по четырём составным квадратурным формулам при $N = 10$, $20$ и $40$. Сравнить погрешности и определить порядок сходимости. Исходные данные взяты из задания № 11 методички, вариант 8.
$ f(x) = 3 / sqrt(1 - x^2), quad [a, b] = [-pi/4, pi/4]. $

= Точное значение

Первообразная функции равна $3 arcsin x$. Подставим пределы интегрирования.
$ I = integral_(-pi/4)^(pi/4) 3 / sqrt(1 - x^2) dif x
    = 6 arcsin(pi/4) approx 5.420034664599076. $

= Квадратурные формулы

Разобьём отрезок на $N$ равных частей с шагом $h = (b-a)/N$ и узлами $x_i = a + i h$. Запишем формулы для каждого метода.

== Правые прямоугольники

$ R_N = h sum_(i=1)^N f(x_i). $

== Средние прямоугольники

$ M_N = h sum_(i=0)^(N-1) f(x_i + h/2). $

== Трапеции

$ T_N = h ( (f(x_0) + f(x_N))/2 + sum_(i=1)^(N-1) f(x_i) ). $

== Формула Симпсона

Для чётного $N$ используем формулу
$ S_N = h/3 ( f(x_0) + f(x_N)
    + 4 sum_(j=1)^(N/2) f(x_(2j-1))
    + 2 sum_(j=1)^(N/2-1) f(x_(2j)) ). $

#pagebreak()
= Результаты расчётов

Для каждого метода вычислена абсолютная погрешность $E_N = |I_N - I|$. При удвоении числа отрезков наблюдаемый порядок оценён по формуле $p approx log_2(E_N / E_(2N))$. В таблице он указан в строке с более мелким шагом.

#results-table(
  [Приближённые значения интеграла и их погрешности],
  (1.8fr, 0.4fr, 1fr, 1fr, 0.45fr),
  ([Метод], [$N$], [$I_N$], [$E_N$], [$p$]),
  csv("results.csv").slice(1).map(row => (
    row.first(),
    ..row.slice(1).map(decimal),
  )),
  alignments: (left, center, right, right, right),
)

= Вывод

При уменьшении шага вдвое погрешности средних прямоугольников и трапеций уменьшались примерно в четыре раза, что соответствует второму порядку. Формула правых прямоугольников в общем случае имеет первый порядок. Здесь из-за чётности функции $f(a) = f(b)$, поэтому разность $R_N - T_N = frac(h (f(b) - f(a)), 2)$ равна нулю, а результаты и порядок совпадают с методом трапеций.

Для формулы Симпсона наблюдаемый порядок вырос с 3,496 до 3,801 и приблизился к теоретическому четвёртому. При $N = 40$ формула Симпсона дала наименьшую абсолютную погрешность, примерно $2.14 dot 10^(-5)$.

#pagebreak()
= Листинг программы

#raw(read("solve.py"), lang: "python", block: true)
