#let blank(w) = box(width: w, height: 0.75em, stroke: (bottom: 0.5pt))

#page(numbering: none, footer: none)[
  #set par(justify: false, leading: 0.7em, spacing: 1em, first-line-indent: 0pt)

  #align(center)[
    Федеральное государственное бюджетное образовательное учреждение \
    высшего образования \
    «Новосибирский государственный технический университет»
  ]

  #v(0.6cm)
  #align(center)[Кафедра систем сбора и обработки данных]

  #v(1fr)

  #align(center)[
    #text(weight: "bold", size: 15pt)[ОТЧЁТ ПО ПРАКТИКЕ]

    #v(0.8cm)
    Производственная практика:\
    научно-исследовательская работа
    #v(0.8cm)
    #text(size: 14pt)[Разработка подходов к генерации синтетических\
    обучающих данных для нейронных сетей]
  ]

  #v(1.1fr)

  #grid(
    columns: (1fr, 1fr),
    column-gutter: 1.5cm,
    row-gutter: 1.4cm,
    [
      Выполнил:
      #v(0.7cm)
      Студент Чумаков И. В. \
      Группа АТМ-25 \
      Факультет АВТ
    ],
    [
      Руководитель:
      #v(0.7cm)
      Бакаев М. А. \
      Балл: #blank(1.8cm)
    ],
    [
      #blank(5.5cm) \
      #h(1.9cm)#text(size: 10pt)[подпись]
      #v(0.7cm)
      «#blank(0.7cm)» #blank(3.3cm) 2026 г.
    ],
    [
      #blank(5.5cm) \
      #h(1.9cm)#text(size: 10pt)[подпись]
      #v(0.7cm)
      «#blank(0.7cm)» #blank(3.3cm) 2026 г.
    ],
  )

  #v(1fr)
  #align(center)[Новосибирск 2026]
]
