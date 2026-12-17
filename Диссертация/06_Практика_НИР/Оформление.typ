// Оформление отчёта. Все параметры заданы локально, без сетевых пакетов.
#let report(body) = {
  set text(font: "Libertinus Serif", lang: "ru", size: 14pt, hyphenate: true)
  set page(paper: "a4", margin: (left: 30mm, right: 15mm, top: 20mm, bottom: 20mm),
    numbering: "1", number-align: center + bottom)
  set par(first-line-indent: (amount: 1.25cm, all: true), leading: 0.69em, spacing: 0.69em, justify: true)
  set heading(numbering: "1.1")
  set enum(numbering: "1)", indent: 1.25cm, body-indent: .5em, spacing: .69em)
  set figure(gap: .6em)
  set figure.caption(separator: [ – ])
  show figure.where(kind: table): set figure.caption(position: top)
  show figure: set par(first-line-indent: 0pt, leading: .5em, spacing: .6em, justify: false)
  show figure.caption: set text(size: 13pt)
  show figure.caption: set par(hanging-indent: 0pt, first-line-indent: 0pt, leading: .5em)
  show figure.caption.where(kind: table): it => align(left, it)
  show heading: set block(sticky: true, above: 1.3em, below: 1.1em)
  show heading: set text(size: 14pt, weight: "bold", hyphenate: false)
  show heading: set par(first-line-indent: 0pt, leading: 0.57em, justify: false)
  show heading: it => {
    if it.numbering == none {
      align(center, upper(it.body))
    } else {
      block(width: 100%, inset: (left: 1.25cm), it)
    }
  }
  show outline: set par(first-line-indent: 0pt, leading: .54em, spacing: .58em, justify: false)
  show outline.entry: set text(hyphenate: false)
  show bibliography: set par(first-line-indent: 0pt, leading: .64em, spacing: .69em, justify: false)
  show bibliography: set text(size: 13pt)
  show math.equation.where(block: true): set block(above: .88em, below: .88em)
  set math.equation(numbering: n => numbering("(1.1)", counter(heading).get().first(), n))
  body
}
#let tab(cols, heads, ..cells, size: 12pt, alignments: auto, pad: 4.5pt) = {
  set text(size: size)
  set par(leading: .45em, first-line-indent: 0pt, justify: false)
  table(
    columns: cols,
    stroke: .5pt,
    align: if alignments == auto { (x, y) => if y == 0 {center + horizon} else {left + horizon} } else {alignments},
    inset: (x: 5pt, y: pad),
    table.header(..heads.map(x => table.cell(align: center + horizon, fill: luma(244), x))),
    ..cells,
  )
}
#let chapter-start() = {
  pagebreak(weak: true)
  counter(math.equation).update(0)
}
#let section(t) = {
  pagebreak(weak: true)
  heading(level: 1, numbering: none, t)
}
#let why(body) = block(above: 0.69em, below: .69em)[
  #set par(first-line-indent: 0pt)
  #body
]
#let num(target) = ref(target, supplement: none)
