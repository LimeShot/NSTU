// Оформление по образцу TRPO-2/template.typ и титульных листов отчётов ML.
#let lab-report(number: 1, title: "", body) = {
  set document(title: "Лабораторная работа №" + str(number) + ". " + title, author: "Чумаков Илья")
  set page(paper: "a4", margin: (left: 30mm, right: 15mm, top: 20mm, bottom: 20mm))
  set text(font: "Liberation Serif", size: 14pt, lang: "ru")
  set par(justify: true, first-line-indent: 1.25cm, leading: 0.5em, spacing: 0.7em)
  set heading(numbering: "1.1.")
  set figure(gap: 8pt)
  set table(inset: 5pt, stroke: 0.5pt + luma(150))
  show heading: it => block(above: 1em, below: 0.6em, {
    set par(first-line-indent: 0pt)
    text(size: 14pt, weight: "bold", it)
  })
  show raw.where(block: true): it => block(
    width: 100%, breakable: false,
    fill: luma(248), stroke: 0.4pt + luma(200), inset: 7pt,
    {
      set text(font: "JetBrains Mono", size: 9pt)
      set par(first-line-indent: 0pt, leading: 0.3em, justify: false)
      it
    },
  )
  show raw.where(block: false): set text(font: "JetBrains Mono", size: 10.5pt)
  show figure.caption: it => {
    set text(size: 12pt)
    set par(first-line-indent: 0pt, leading: 0.3em)
    it
  }
  show table: it => {
    set text(size: 11pt)
    set par(first-line-indent: 0pt, leading: 0.3em, justify: false)
    it
  }

  {
    set par(first-line-indent: 0pt, justify: false)
    set align(center)
    text(size: 12pt)[
      МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ\
      РОССИЙСКОЙ ФЕДЕРАЦИИ

      Федеральное государственное бюджетное образовательное\
      учреждение высшего образования

      *«НОВОСИБИРСКИЙ ГОСУДАРСТВЕННЫЙ\
      ТЕХНИЧЕСКИЙ УНИВЕРСИТЕТ»*

      Кафедра систем сбора и обработки данных
    ]
    v(35mm)
    align(center)[
      #text(size: 16pt, weight: "bold")[ОТЧЁТ]

      по лабораторной работе №#number

      по дисциплине «Компьютерное зрение»

      #text(weight: "bold")[#title]
    ]
    v(30mm)
    align(right)[
      Студент: Чумаков Илья\
      Группа: АТМ-25\
      Факультет: АВТФ\
      Преподаватель: Павлова Анна Илларионовна
    ]
    v(1fr)
    [Новосибирск, 2026]
    pagebreak()
  }

  set page(numbering: "1", number-align: center)
  {
    set par(first-line-indent: 0pt)
    show outline.entry: set text(size: 12pt)
    outline(title: [Содержание], depth: 2)
    pagebreak()
  }
  body
}

// Изображения передаются как content: путь разрешается в самом отчёте.
#let panel(img, label) = align(center, block({
  set par(first-line-indent: 0pt, justify: false, leading: 0.2em, spacing: 4pt)
  img
  linebreak()
  text(size: 10pt, label)
}))

#let environment = [
  Python 3.12.14, OpenCV 5.0.0, NumPy 2.3.5, Matplotlib 3.10.8
]
