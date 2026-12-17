#let diagram(h, body) = block(width: 158mm, height: h*1mm)[
  #set text(size: 12pt, hyphenate: false)
  #set par(justify: false, leading: .36em, first-line-indent: 0pt)
  #body
]
#let boxat(x, y, w, h, body, shade: false) = place(top+left, dx: x*1mm, dy: y*1mm,
  block(width: w*1mm, height: h*1mm, stroke: 0.6pt,
    fill: if shade {luma(242)} else {white}, inset: .6mm, align(center+horizon, body)))
#let stroke(x1,y1,x2,y2) = place(top+left,dx: x1*1mm,dy: y1*1mm,
  line(end: ((x2 - x1)*1mm,(y2 - y1)*1mm),stroke:.65pt))
#let down(x,y,h) = {
  stroke(x,y,x,y+h)
  place(top+left, dx: (x - 1.1)*1mm, dy: (y+h - 2.2)*1mm,
    polygon((0mm,0mm),(2.2mm,0mm),(1.1mm,2.2mm),fill:black))
}
#let fork(y) = {
  stroke(79,y,79,y+3)
  stroke(38,y+3,120,y+3)
  for x in (38,120) {down(x,y+3,5)}
}
#let network = diagram(91, {
  boxat(16,0,126,9,[Сообщение и наименование сущности])
  down(79,9,5)
  boxat(16,14,126,9,[Векторы токенов с учётом их положения в тексте])
  down(79,23,5)
  boxat(16,28,126,15,[24 блока кодировщика RuRoBERTa-large \ Векторы последнего слоя $h_1, h_2, ..., h_L$],shade:true)
  fork(43)
  boxat(0,51,76,13,[Усреднение векторов \ по позициям последовательности])
  boxat(82,51,76,13,[Вектор первого \ служебного токена $h_1$])
  for x in (38,120) {down(x,64,5)}
  boxat(0,69,76,9,[Центрирование и нормировка])
  boxat(82,69,76,9,[Полносвязные слои])
  for x in (38,120) {down(x,78,5)}
  boxat(0,83,76,8,[Вектор для поиска соседей],shade:true)
  boxat(82,83,76,8,[Оценки трёх классов],shade:true)
})
#let density = diagram(56, {
  for (j, scale, mixed, label) in (
    (0,.48,false,[а) Плотная]),(1,1,false,[б) Разреженная]),(2,1,true,[в) Разреженная])) {
    let cx = 26+53*j
    let r = 19*scale
    place(top+left, dx:(cx - r)*1mm,dy:(22 - r)*1mm,
       circle(radius:r*1mm,stroke:.65pt,fill:luma(246)))
    stroke(cx,22,cx+r,22)
    place(top+left, dx:(cx - 1.2)*1mm,dy:20.8mm, circle(radius:1.2mm,fill:black))
    place(top+left,dx:(cx - 1.1)*1mm,dy:23mm,[$x$])
    for (i,p) in ((19,0),(-9,6),(4,-11),(-8,-10),(7,10),(0,-5)).enumerate() {
      let x = cx + p.first()*scale
      let y = 22 + p.last()*scale
      place(top+left,dx:(x - 1)*1mm,dy:(y - 1)*1mm, if mixed and i>=3 {
        square(size:2mm,fill:white,stroke:.75pt)
      } else {circle(radius:1mm,fill:black)})
    }
    place(top+left,dx:(cx - 25)*1mm,dy:44mm,block(width:50mm,align(center)[#label \ $G_6 = #if mixed [0,5] else [0]$]))
  }
})
#let algorithm = diagram(127, {
  boxat(8,0,142,10,[Реальные обучающие примеры $R$ и число добавляемых примеров $b_c$],shade:true)
  down(79,10,5)
  boxat(8,15,142,13,[Вычисление векторов $z(x)$, сходства $s_k (x)$ и порога $tau_k$ \ Выделение разреженных окрестностей $A_k$])
  fork(28)
  boxat(0,36,76,13,[Случайный выбор образцов \ внутри каждого класса])
  boxat(82,36,76,13,[Выбор образцов из $A_k$ \ внутри каждого класса])
  for x in (38,120) {down(x,49,5)}
  boxat(0,54,76,13,[Генерация и проверка меток \ Множество $B_c^(1)$])
  boxat(82,54,76,13,[Генерация и проверка меток \ Множество $B_c^(2)$])
  for x in (38,120) {
    stroke(x,67,x,71)
    stroke(x - 19,71,x+19,71)
    for dx in (-19,19) {down(x+dx,71,5)}
  }
  for (i, label) in ([А],[Б],[В],[Г]).enumerate() {
    let x = (19,57,101,139).at(i)
    let method = if calc.even(i) [Случайный \ отбор] else [Отбор по \ разреженности]
    boxat(x - 18,76,36,14,method)
    down(x,90,5)
    boxat(x - 18,95,36,9,[Вариант #label],shade:true)
    down(x,104,6)
  }
  boxat(1,110,156,15,[Оценка покрытия одних и тех же окрестностей $A_k$ \ Обучение на $R union S$ и оценка качества на общей проверочной выборке $V$])
})
