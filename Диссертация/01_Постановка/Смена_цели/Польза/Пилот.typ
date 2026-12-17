#set document(title: "Помогает ли подбор сочетаний тональностей в синтетических текстах?")
#set page(paper: "a4", margin: (x: 17mm, y: 14mm))
#let ink = rgb("#172f43")
#let teal = rgb("#006b64")
#let rule = rgb("#c7d7dc")
#let mist = rgb("#edf5f4")
#let quiet = rgb("#405867")
#set text(font: "Noto Sans", lang: "ru", size: 10.5pt, fill: ink)
#set par(leading: 0.5em)
#let head(t) = block(above: 10pt, below: 5.5pt, text(size: 12.2pt, weight: "bold", fill: teal, t))
#let note(t) = block(above: 4.5pt, below: 4.5pt, text(size: 8.8pt, fill: quiet, t))
#let means = csv("means.csv", row-type: dictionary).filter(r => r.split == "control")
#let effects = csv("contrasts.csv", row-type: dictionary).filter(r => r.reference=="uniform" and r.metric=="diff")
#let delta(key) = effects.find(r => r.method == key)
#let fmt(x, signed: false) = {
  let n = int(calc.round(float(x) * 100))
  let a = calc.abs(n)
  let prefix = if n < 0 {"−"} else if signed and n > 0 {"+"} else {""}
  prefix + str(calc.quo(a,100)) + "," + str(calc.rem(a,100)+100).slice(1)
}
#let items = (("uniform", "Равномерная смесь"), ("chosen","Подбор по валидации"),
              ("weak","Усиление слабой группы"), ("transfer","Выбор по другой серии"),
              ("single","Одиночные фрагменты"), ("repeat","Повтор реальных данных"))
#let rows = items.map(pair => {
  let (key,title) = pair
  let data = means.find(r => r.method == key)
  let values = (title,) + ("diff","false_diff","both","macro").map(k => fmt(data.at(k)))
  values.map(v => text(weight: if key=="chosen" {"bold"} else {"regular"}, v))
}).flatten()
#let comparisons = (("chosen","Подбор по валидации"), ("weak","Усиление слабой группы"),
                    ("transfer","Выбор по другой серии"), ("different","Только разные оценки"))
#let limit = calc.ceil(calc.max(..comparisons.map(p => {
  let d = delta(p.first())
  calc.max(calc.abs(float(d.low)),calc.abs(float(d.high)))
}))) + 1
#let bars(d, color) = {
  let cx = 33mm
  let at(v) = (1 + float(v) / limit)*cx
  block(width: 2*cx, height: 15pt)[
    #place(top + left, dy: 7.5pt, line(length: 2*cx, stroke: 0.45pt + rule))
    #place(top + left, dx: cx, line(angle: 90deg, length: 15pt, stroke: .8pt + ink))
    #place(top + left, dx: at(d.low), dy: 7.5pt, line(length: at(d.high) - at(d.low), stroke: 2pt + color))
    #place(top + left, dx: at(d.delta)-3.4pt, dy: 4.1pt, circle(radius: 3.4pt, fill: color, stroke: .6pt + white))
  ]
}
#let panel = comparisons.map(p => {
  let (key,name) = p
  let d = delta(key)
  let color = if key=="chosen" {teal} else {rgb("#527387")}
  (text(weight: if key=="chosen" {"bold"} else {"regular"},name),
   bars(d,color),text(weight:"bold",fill:color,fmt(d.delta,signed:true)),
   [#fmt(d.low) … #fmt(d.high)])
}).flatten()
#text(size: 8.5pt, weight: "bold", fill: teal)[НГТУ НЭТИ   /   МАГИСТЕРСКАЯ ДИССЕРТАЦИЯ]
#h(1fr)
#text(size: 8.5pt, fill: quiet)[Илья Чумаков   ·   АТМ-25   ·   14 декабря 2026]
#v(2pt)
#line(length: 100%, stroke: 0.8pt + teal)
#v(1pt)
#block(below: 6pt)[
  #set par(leading: 0.28em)
  #text(size: 17pt, weight: "bold")[Помогает ли подбор сочетаний тональностей в синтетических текстах?]
]
#block(width: 100%, fill: mist, inset: (x: 10pt, y: 7pt))[
  *Результат подбора относительно равномерной смеси* #linebreak()
  #text(weight:"bold",fill:teal)[#fmt(delta("chosen").delta,signed:true) п. п.] по доле текстов с двумя верными ответами при разных оценках. Выигрыш в двух повторах из шести. В остальных выбрана равномерная смесь. Для успеха нужно было выиграть хотя бы в четырёх повторах.
]
#head[Как выбирали состав]
К 150 реальным примерам добавляли 225 текстов с двумя сущностями. Из одних и тех же 450 фрагментов собирали четыре набора. В каждом было 150 текстов с разными оценками. В равномерном наборе пары «0/+», «0/−», «+/−» встречались по 50 раз. В остальных одну пару включали 90 раз, две другие — по 30. Ноль обозначает нейтральную оценку.

По валидации выбирали модель, которая чаще давала оба верных ответа при разных метках. Относительно равномерной смеси допускали снижение макро-F1 до 0,5 п. п. и рост ложных различий до 1 п. п. Выбор делали один раз на весь контроль.
#head[Результаты на отложенных текстах CABSAR, %]
#block[
  #set text(size: 9.85pt)
  #table(columns: (1fr, 78pt, 71pt, 67pt, 62pt), align: (left, center, center, center, center),
    inset: (x: 5pt, y: 4.5pt), stroke: (x,y) => (bottom: 0.42pt + rule),
    fill: (_,y) => if y==0 {rgb("#e5edf1")} else if y==2 {mist},
    [*Способ обучения*],[*Обе верны* #linebreak() *при разных*],[*Ложные* #linebreak() *различия*],[*Обе верны* #linebreak() *по всем*],[*Макро-F1*], ..rows)
]
#note[В контроле 117 текстов с разными метками и 177 с одинаковыми. Ложное различие возникает, когда при равных метках ответы расходятся. Макро-F1 рассчитан по 2 628 целям. Усиление слабой группы означает, что чаще включали более трудную на валидации пару «0/+» или «0/−».]
#head[Изменение доли двух верных ответов при разных оценках]
#block[
  #set text(size: 9.35pt)
  #grid(columns: (1fr,66mm,42pt,84pt), align: (left+horizon,center+horizon,right+horizon,right+horizon),
    column-gutter: 3pt, row-gutter: 1.5pt,
    text(fill:quiet)[Относительно равномерной], grid(columns:(1fr,1fr,1fr),align:(left,center,right), [−#limit],[0],[+#limit]),
    text(fill:quiet)[п. п.],text(fill:quiet)[95%-й интервал], ..panel)
]
#note[Интервалы получены на 5 000 повторных выборках целых контрольных текстов при фиксированных моделях. Они не учитывают вариацию от повторного обучения и новой генерации.]
#head[Практический вывод]
Для текстов с разными оценками разумная отправная точка — равномерная смесь. Подбор не дал устойчивого выигрыша. При сокращении валидации до 150 меток осталось всего *+0,10 п. п.* в среднем по 5 000 подвыборкам. Усиление слабой группы снизило точность на самой этой группе на 2,31 п. п.
#head[Почему сдвига в нужную сторону бывает мало]
При равномерной смеси при смене цели разность баллов двух нужных классов сдвигалась в верную сторону в 74,22% случаев. Только в 11,97% случаев обе цели оказывались по нужные стороны границы этих классов. С учётом третьего класса обе оценки верны в 10,83% случаев. Это дополнительный анализ 117 текстов с разными метками.
#v(3pt)
#line(length: 100%, stroke: 0.5pt + rule)
#note[48 полных дообучений RuRoBERTa-large по 60 шагов. Две серии готовых фрагментов, по три повтора. Для подбора нужны четыре обучения и 1 319 валидационных меток. Реальные тексты взяты из train, могли попасть в старые подсказки. Связность и метки после объединения требуют проверки.]
