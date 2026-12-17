#set text(size: 12pt)
#set par(first-line-indent: 0pt, justify: false)
#let panel(first) = block(width: 72mm, height: 54mm)[
  #let x = if first {26} else {42}
  #let r = if first {12} else {20}
  #place(top + left, dx: (x - r)*1mm, dy: (22 - r)*1mm,
    circle(radius: r*1mm, stroke: 0.65pt, fill: luma(244)))
  #place(top + left, dx: (x - r)*1mm, dy: 22mm,
    line(length: r*1mm, stroke: (paint: luma(105), thickness: 0.6pt, dash: "dashed")))
  #for (px, py) in ((14,22), (22,22), (26,14), (26,22)) {
    place(top + left, dx: (px - .86)*1mm, dy: (py - .86)*1mm,
      circle(radius: .86mm, fill: black))
  }
  #place(top + left, dx: 40.94mm, dy: 20.94mm,
    square(size: 2.12mm, fill: white, stroke: .8pt))
  #place(top + left, dx: 24.7mm, dy: 24mm, [$x$])
  #place(top + left, dx: 41.1mm, dy: 24mm, [$tilde(x)$])
  #place(bottom + center, dy: -2mm,
    if first {[а) Окрестность образца $x$]} else {[б) Окрестность ответа $tilde(x)$]})
]
#grid(columns: (72mm,72mm), column-gutter: 3mm, panel(true), panel(false))
