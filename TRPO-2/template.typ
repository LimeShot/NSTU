// Общий шаблон отчёта по лабораторным ТРПО-2 (НГТУ, кафедра ВТ)
#let lab-report(
  number: 1,
  title: "",
  student: "Чумаков И. В.",
  group: "АТМ-25",
  teacher: "Токарев В. Г.",
  year: 2026,
  body,
) = {
  set page(paper: "a4", margin: (left: 3cm, right: 1.5cm, top: 2cm, bottom: 2cm))
  set text(font: "Liberation Serif", size: 14pt, lang: "ru")
  set par(justify: true, first-line-indent: (amount: 1.25cm, all: true), leading: 0.9em)
  set heading(numbering: "1.1.")
  show heading: it => {
    set par(first-line-indent: 0cm)
    v(0.6em)
    it
    v(0.4em)
  }
  show raw.where(block: true): it => block(
    width: 100%,
    fill: luma(248),
    stroke: 0.5pt + luma(180),
    inset: 6pt,
    radius: 2pt,
    text(size: 10pt, it),
  )
  show raw.where(block: false): set text(size: 12pt)

  // Титульный лист
  {
    set par(first-line-indent: 0cm)
    set align(center)
    text(size: 12pt)[
      МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ РОССИЙСКОЙ ФЕДЕРАЦИИ

      ФЕДЕРАЛЬНОЕ ГОСУДАРСТВЕННОЕ БЮДЖЕТНОЕ ОБРАЗОВАТЕЛЬНОЕ\ УЧРЕЖДЕНИЕ ВЫСШЕГО ОБРАЗОВАНИЯ

      #text(weight: "bold")[«НОВОСИБИРСКИЙ ГОСУДАРСТВЕННЫЙ ТЕХНИЧЕСКИЙ УНИВЕРСИТЕТ»]

      КАФЕДРА ВЫЧИСЛИТЕЛЬНОЙ ТЕХНИКИ
    ]
    v(4cm)
    align(center)[
      #text(size: 16pt, weight: "bold")[Лабораторная работа №#number]

      #text(size: 14pt)[по дисциплине «ТРПО-2»]

      #text(size: 14pt)[на тему]

      #text(size: 14pt, weight: "bold")[«#title»]
    ]
    v(3.5cm)
    align(right)[
      Группа: #group\
      Факультет: АВТФ\
      Студент: #student\
      Преподаватель: #teacher
    ]
    v(1fr)
    align(center)[Новосибирск, #year]
    pagebreak()
  }

  // Оглавление
  {
    show outline.entry: set text(size: 12pt)
    outline(title: [Содержание])
    pagebreak()
  }

  set page(numbering: "1")
  counter(page).update(3)
  body
}

// Подпись под рисунком (img — готовый image, путь резолвится на стороне вызова)
#let fig(img, caption) = figure(img, caption: caption)
