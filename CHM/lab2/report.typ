#set document(title: "Лабораторная работа №2. Решение систем линейных алгебраических уравнений", author: "Чумаков Илья")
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

#title-page(2, [Решение систем линейных алгебраических уравнений])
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

Решить систему $A x = b$ методами обратной матрицы и Крамера, а также методами простых итераций и Гаусса — Зейделя. Найти погрешность и число итераций при $epsilon = 0.01$, $0.001$ и $0.0001$. Исходные данные взяты из задания № 9 методички, вариант 8.
$ A = mat(2.86, 0.14, -0.76, -0.96;
  0.14, 2.38, -0.96, -0.28;
  -0.76, -0.96, 3.37, 0.66;
  -0.96, -0.28, 0.66, 2.90), quad b = vec(1, 2, 3, 4). $

= Точные методы

Определитель матрицы $Delta = det A = 48.04275616$, поэтому решение единственно. Расчёты выполнены в рациональных дробях.

== Метод обратной матрицы

Вычислим присоединённую матрицу $C$ как транспонированную матрицу алгебраических дополнений. Тогда $A^(-1) = C / Delta$ и $x = frac(C b, Delta)$, где
$ C = mat(
  19.640980, 0.965756, 3.572128, 5.782120;
  0.965756, 22.887204, 6.533408, 1.042584;
  3.572128, 6.533408, 17.340512, -2.133152;
  5.782120, 1.042584, -2.133152, 19.066688). $

== Метод Крамера

Заменяем $i$-й столбец матрицы $A$ вектором $b$ и находим определитель $Delta_i$ полученной матрицы. Координаты равны $x_i = Delta_i / Delta$.
$ (Delta_1, Delta_2, Delta_3, Delta_4) =
  (55.417356, 70.510724, 60.127872, 77.734584). $

Оба метода дали один и тот же вектор $x^*$.
$ x^* = 1/48.04275616 vec(55.417356, 70.510724, 60.127872, 77.734584)
  approx vec(1.15350077, 1.46766609, 1.25154918, 1.61802924). $
Подстановка точных дробей дала $A x^* = b$ по всем четырём строкам.

#pagebreak()
= Итерационные методы

Общий вид формулы пересчёта координаты
$ x_i^(k+1) = 1/a_(i i) (b_i - sum_(j != i) a_(i j) tilde(x)_j). $
В методе простых итераций все $tilde(x)_j$ берутся из предыдущего приближения. В методе Гаусса — Зейделя при $j < i$ используются уже пересчитанные координаты, при $j > i$ — предыдущие. Начальное приближение одинаково для обоих методов, $x_i^((0)) = b_i / a_(i i)$.

В матрице $A$ есть строгое диагональное преобладание. Максимальное отношение суммы модулей внедиагональных элементов к модулю диагонального равно
$ q = max_i frac(sum_(j != i) |a_(i j)|, |a_(i i)|) = 2.38/3.37 approx 0.70623 < 1. $
Для метода простых итераций это коэффициент сжатия в максимальной норме. Он ограничивает и коэффициент метода Гаусса — Зейделя, поскольку при пересчёте каждой координаты уже обновлённые разности не превосходят максимальной разности на предыдущем шаге.

Критерий остановки для обоих методов
$ q/(1-q) max_i |x_i^(k+1) - x_i^(k)| <= epsilon. $
Столбец $max$ в таблице содержит фактическую ошибку $max_i |x_i - x_i^*|$. За одну итерацию считается пересчёт всех четырёх координат.

#results-table(
  [Приближения, погрешности и число итераций],
  (1.4fr, 1fr, 1fr, 1fr, 1fr, 1fr, 0.7fr, 0.7fr),
  ([Метод], [$x_1$], [$x_2$], [$x_3$], [$x_4$], [$max$], [$epsilon$], [Шаги]),
  csv("results.csv").slice(1).map(row => (
    row.first(),
    ..row.slice(1).map(decimal),
  )),
  alignments: (left + horizon, right, right, right, right, right, right, center),
)

= Вывод

При всех заданных $epsilon$ оба метода достигли требуемой точности. Метод простых итераций потребовал 11, 17 и 22 шага, а метод Гаусса — Зейделя — 4, 5 и 7 шагов. При $epsilon = 0.0001$ максимальная абсолютная погрешность составила соответственно $0.00001425$ и $0.00000252$.

#pagebreak()
= Листинг программы

#raw(read("solve.py"), lang: "python", block: true)
