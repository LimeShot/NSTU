#set document(title: "Лабораторная работа №3. Обнаружение объектов", author: "Чумаков Илья")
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

#let m = json("resnet50/metrics.json")
#let r = json("resnet50/continuation/metrics.json")
#let percent(x) = str(calc.round(x * 100, digits: 1)).replace(".", ",") + "%"
#let decimal(x) = str(calc.round(x, digits: 3)).replace(".", ",")

#{
  set par(first-line-indent: 0pt, justify: false, leading: 0.47em)

  block(width: 100%, height: 100%)[
    #place(top + center, text(size: 11pt)[
      МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ РОССИЙСКОЙ ФЕДЕРАЦИИ
    ])
    #place(top + center, dy: 11mm, text(size: 11pt)[
      «НОВОСИБИРСКИЙ ГОСУДАРСТВЕННЫЙ ТЕХНИЧЕСКИЙ УНИВЕРСИТЕТ»
    ])
    #place(top + center, dy: 20mm, line(length: 100%, stroke: 0.5pt))
    #place(top + center, dy: 29mm, [Кафедра систем сбора и обработки данных])
    #place(top + center, dy: 51mm, image("assets/nstu-logo.svg", width: 26mm, alt: "НГТУ НЭТИ"))

    #place(top + center, dy: 111mm, align(center, stack(
      spacing: 4.5mm,
      text(size: 17pt, weight: "bold")[ОТЧЁТ],
      [*по лабораторной работе № 3*],
      [*по дисциплине:* «Компьютерное зрение»],
      [*Тема:* «Обнаружение объектов»],
    )))

    #place(top + left, dy: 173mm, [
      Выполнил:#linebreak()
      Студент гр. АТМ-25, АВТФ#linebreak()
      _Чумаков И. В._
    ])
    #place(top + right, dy: 173mm, box(width: 65mm, align(left)[
      Преподаватель:#linebreak()
      _Павлова Анна Илларионовна_
    ]))

    #place(top + center, dy: 236mm, [Новосибирск])
    #place(top + center, dy: 247mm, [2026])
  ]
}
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

= Цель и задание

Цель работы — выделить границы объектов классическими методами OpenCV и обучить детектор Faster R-CNN ResNet-50-FPN v2 находить семь классов животных на изображениях Aquarium Combined.

В первой части выполнены разделы примера Kaggle от Image Gradient Detection до конца, за исключением раздела Image Transformation. Для демонстрации выбран кадр с медузами из обучающей выборки. Во второй части заменены выходные слои Faster R-CNN, проведено обучение и измерено качество на тестовой выборке.

= Классические методы OpenCV

== Градиент, Кэнни и контуры

Градиент показывает скорость изменения яркости. Как в исходном примере, производные по горизонтали и вертикали рассчитаны оператором Scharr. Модуль градиента вычисляется как $G = sqrt(G_x^2 + G_y^2)$ и нормируется в диапазон 0–255. Используется тип `float64`, сохраняющий отрицательные производные до вычисления модуля.

```python
gx = cv2.Scharr(gray, cv2.CV_64F, 1, 0)
gy = cv2.Scharr(gray, cv2.CV_64F, 0, 1)
magnitude = cv2.normalize(np.hypot(gx, gy), None,
    0, 255, cv2.NORM_MINMAX, cv2.CV_8U)
edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 100, 200)
```

Кэнни включает вычисление градиента, подавление немаксимумов и связывание границ по двум порогам. Предварительное гауссово сглаживание уменьшает влияние мелкой текстуры. Для поиска контуров изображение бинаризовано с порогом 50, затем вызван `findContours` с `RETR_TREE` и `CHAIN_APPROX_SIMPLE`. Первый параметр сохраняет вложенность контуров, второй сокращает число точек на прямых участках.

#figure(image("assets/edges.png", width: 100%), caption: [Градиенты, границы Кэнни и контуры на кадре с медузами])

Scharr и Кэнни выделяют перепады яркости на границах медуз, их щупальцах и деталях фона. Поиск контуров обводит области, полученные после бинаризации. Для определения класса животного используется детектор из второй части.

== Морфологические операции

После бинаризации с порогом 127 применено квадратное ядро 5 × 5, по одной итерации каждой операции. Дилатация расширяет белые области, эрозия сужает их. Открытие — эрозия с последующей дилатацией — удаляет мелкие белые элементы. Закрытие выполняет операции в обратном порядке и заполняет небольшие тёмные разрывы.

#figure(image("assets/morphology.png", width: 100%), caption: [Бинаризация и четыре операции морфологии])

На фотографии дилатация соединяет соседние светлые участки, эрозия делает тонкие светлые элементы менее выраженными. Открытие подавляет мелкие светлые детали, закрытие уплотняет светлые области.

== Побитовые операции

Создана прямоугольная маска от (100, 100) до (300, 300). AND с маской оставляет внутреннюю область, AND с инверсией — внешнюю. NOT меняет значения маски 0 и 255 местами.

#figure(image("assets/bitwise.png", width: 100%), caption: [Побитовые операции по схеме исходного примера])

AND, OR и XOR применены к двум одинаковым изображениям (`img, img`), поэтому AND и OR дают одинаковый результат, а XOR — чёрное изображение. Маска задаёт область обработки. OR внутренней и внешней областей возвращает исходный кадр.

= Нейросетевая детекция животных

== Данные и разметка

Aquarium Combined — набор Roboflow с фотографиями из двух аквариумов США. Использован экспорт v2 raw-1024 с исходным разбиением. Семь классов набора включают рыбу (`fish`), медузу (`jellyfish`), пингвина (`penguin`), тупика (`puffin`), акулу (`shark`), морскую звезду (`starfish`) и ската (`stingray`).

#results-table(
  [Состав выборок Aquarium Combined],
  (1fr, 1fr, 1fr),
  ([Выборка], [Изображения], [Рамки]),
  (
    ([Обучение], [#m.splits.train.images], [#m.splits.train.boxes]),
    ([Валидация], [#m.splits.valid.images], [#m.splits.valid.boxes]),
    ([Тест], [#m.splits.test.images], [#m.splits.test.boxes]),
  ),
  alignments: (left, right, right),
)

В аннотациях YOLO координаты центра, ширина и высота рамки нормированы на размеры изображения. Для TorchVision они переведены в пиксельные координаты углов `[x1, y1, x2, y2]`. Метки сдвинуты с 0–6 на 1–7, чтобы индекс 0 обозначал фон. В тесте исключены #m.splits.test.skipped_boxes рамки акул нулевого размера. Точные дубликаты JPEG между выборками проверены по SHA-256. Оценка относится к разбиению этого набора.

== Архитектура Faster R-CNN ResNet-50-FPN v2

Использован готовый `fasterrcnn_resnet50_fpn_v2` из TorchVision с исходными весами COCO. Полное дерево модулей выводится строкой `print(model)` после установки нового предиктора.

+ *ResNet-50* извлекает карты признаков из RGB-изображения. FPN объединяет признаки разных масштабов. При входе 320 × 448 пикселей самая подробная карта имеет размер 80 × 112.
+ *RPN* оценивает наличие объектов у опорных рамок и предсказывает смещения. После подавления дубликатов остаются предложения областей.
+ *RoI Align* извлекает для каждого предложения сетку признаков 7 × 7. Четыре свёртки и полносвязный слой формируют представление из 1024 признаков.
+ *FastRCNNPredictor* содержит `cls_score` с восемью логитами (фон и семь классов Aquarium) и `bbox_pred` с 32 поправками рамок (по четыре на индекс). Оба слоя инициализируются заново.
+ *Постобработка* отбирает ответы по уверенности и выполняет NMS внутри каждого класса. Модель возвращает рамки, метки и уверенности.

На вход подаётся тензор $3 times H times W$ со значениями от 0 до 1. Внутри модели выполняются нормализация и изменение размера. Целевая короткая сторона — #m.min_size пикселей, длинная ограничена #m.max_size пикселями. Рамки возвращаются в координатах исходного кадра.

== Обучение и функция потерь

Заморожены ResNet-50 и FPN. Обучаются RPN и RoI-голова с новым предиктором. Всего в модели #m.total_parameters параметров, обновляются #m.trainable_parameters. Батч содержит #m.batch_size изображения. Обучение выполнено на NVIDIA GeForce RTX 5060 Ti.

Цикл реализован вручную на PyTorch. `DataLoader` формирует батчи, TorchVision вычисляет четыре составляющие потерь, затем вызываются `backward()` и `optimizer.step()`.

```python
def detection_loss(losses):
    return (losses["loss_classifier"] + losses["loss_box_reg"]
            + losses["loss_objectness"] + losses["loss_rpn_box_reg"])

optimizer.zero_grad(set_to_none=True)
loss = detection_loss(model(images, targets))
loss.backward()
optimizer.step()
```

`loss_classifier` — перекрёстная энтропия для классов предложенных областей. `loss_objectness` — бинарная перекрёстная энтропия с логитами для оценки наличия объекта в RPN. `loss_box_reg` и `loss_rpn_box_reg` — Smooth L1 для поправок координат положительных примеров. Ноутбук выводит реализации `fastrcnn_loss` и `RegionProposalNetwork.compute_loss` из установленной TorchVision.

== Ход обучения и выбор весов

В первом запуске проведено #m.epochs эпох с SGD, начальной скоростью #decimal(m.lr), momentum #decimal(m.momentum) и weight decay 0,0005. После 6-й и 8-й эпох скорость уменьшалась в 0,3 раза от предыдущего значения. Средний обучающий лосс снизился с #decimal(m.loss_history.first().total) до #decimal(m.loss_history.last().total). Максимальный mAP\@50 на валидации составил #percent(m.best_valid_map50) на эпохе №#m.best_epoch.

#figure(
  image("resnet50/assets/learning_curves.png", width: 87%),
  caption: [Лосс и валидационный mAP\@50 на первом этапе обучения],
)

Затем с весов эпохи №#r.baseline.epoch проведено ещё #r.epochs эпох. Создан новый SGD с начальной скоростью #decimal(r.lr). Нумерация на графике продолжена с точки возобновления. В качестве кандидата при выборе весов также учтён исходный чекпойнт.

#figure(
  image("resnet50/continuation/assets/learning_curves.png", width: 87%),
  caption: [Лосс и валидационный mAP\@50 после возобновления обучения],
)

За дополнительные эпохи средний лосс снизился с #decimal(r.loss_history.first().total) до #decimal(r.loss_history.last().total). Максимальный валидационный mAP\@50 за эти эпохи составил #percent(calc.max(..r.loss_history.map(row => row.valid_map50))). Для теста выбраны веса эпохи №#r.best_epoch с валидационным mAP\@50 #percent(r.best_valid_map50).

== Оценка на тестовой выборке

Предсказания каждого класса сортируются по уверенности. Рамка считается правильной, если её IoU с ещё свободной рамкой разметки того же класса составляет не менее 0,5. IoU равен отношению площади пересечения к площади объединения. Повторные и ошибочные ответы считаются FP.

AP\@50 рассчитывается для каждого класса по огибающей Precision–Recall с интерполяцией в 101 точке. mAP\@50 — среднее по семи классам. Для расчёта AP используются ответы детектора с уверенностью выше 0,01. Для общих Precision, Recall и F1 введён отдельный порог уверенности 0,5, а TP, FP и FN суммируются по классам.

На #r.splits.test.images тестовых изображениях mAP\@50 составил #percent(r.test.map50). При уверенности от 0,5 Precision равна #percent(r.test.precision), Recall — #percent(r.test.recall), F1 — #percent(r.test.f1). Найдено #r.test.tp объектов из #r.splits.test.boxes.

#results-table(
  [Результаты детекции на тестовой выборке по классам],
  (1.7fr, 1fr, 1fr, 0.65fr, 0.65fr, 0.65fr),
  ([Класс], [Рамки], [AP\@50], [TP], [FP], [FN]),
  r.test.per_class.pairs().map(((name, row)) => (
    [#name], [#row.targets], [#percent(row.ap50)], [#row.tp], [#row.fp], [#row.fn],
  )),
  alignments: (left, right, right, right, right, right),
)

#figure(
  image("resnet50/continuation/assets/detection.png", width: 77%),
  caption: [На трёх тестовых кадрах слева показана разметка, справа — ответы ResNet-50-FPN v2 при уверенности от 0,5],
)

= Вывод

Классические методы OpenCV выделили границы и области на кадре с медузами. Faster R-CNN ResNet-50-FPN v2 адаптирована к семи классам Aquarium Combined. Веса выбраны по валидационной выборке. На тесте модель получила mAP\@50 #percent(r.test.map50) и F1 #percent(r.test.f1) при уверенности от 0,5.

= Использованные материалы

+ #link("https://www.kaggle.com/code/talhabu/opencv-tutorial-from-basic-to-advanced")[Пример OpenCV из задания].
+ #link("https://universe.roboflow.com/brad-dwyer/aquarium-combined")[Roboflow, Aquarium Combined, CC BY 4.0]. Использован #link("https://www.kaggle.com/datasets/slavkoprytula/aquarium-data-cots")[экспорт v2 raw-1024 с зеркала Kaggle].
+ #link("https://docs.pytorch.org/vision/0.22/models/generated/torchvision.models.detection.fasterrcnn_resnet50_fpn_v2.html")[TorchVision, Faster R-CNN ResNet-50-FPN v2].
+ Исходный код TorchVision 0.22.1. #link("https://github.com/pytorch/vision/blob/v0.22.1/torchvision/models/detection/roi_heads.py")[Потери RoI Heads], #link("https://github.com/pytorch/vision/blob/v0.22.1/torchvision/models/detection/rpn.py")[потери RPN].
