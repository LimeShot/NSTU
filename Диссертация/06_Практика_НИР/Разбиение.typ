#set text(size: 12pt)
#set par(justify: false, leading: .35em, first-line-indent: 0pt)
#let node(x, y, w, h, body, shade: false) = place(top+left, dx: x*1mm, dy: y*1mm,
  block(width: w*1mm, height: h*1mm, stroke: 0.6pt,
    fill: if shade {luma(244)} else {white}, inset: 1mm, align(center+horizon, body)))
#let down(x, y, h) = {
  place(top+left, dx: x*1mm, dy: y*1mm, line(end: (0mm,h*1mm), stroke: .65pt))
  place(top+left, dx: (x - 1.1)*1mm, dy: (y + h - 2.1)*1mm,
    polygon((0mm,0mm),(2.2mm,0mm),(1.1mm,2.1mm),fill: black))
}
#block(width: 159mm, height: 64mm)[
  #node(0,0,159,9,[Разбиение 4~164 сообщений на пять частей с сохранением всех записей], shade: true)
  #down(47,9,5)
  #down(130,9,5)
  #node(0,14,94,12,[Из четырёх частей выбираем по 50, 200 или 500 \ записей каждого класса для выборки $R$])
  #node(101,14,58,12,[Из оставшейся части \ получаем выборку $V$])
  #down(47,26,5)
  #down(130,26,29)
  #node(0,31,94,19,[По $R$ определяем окрестности. После \ генерации и отбора получаем выборку $S$. \ Обучаем классификаторы на $R$ и $R union S$])
  #down(47,50,5)
  #node(0,55,159,9,[Сравниваем ответы обоих классификаторов с разметкой одних и тех же записей $V$],shade: true)
]
