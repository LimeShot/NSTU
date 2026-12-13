#import "../template.typ": lab-report, fig

#show: lab-report.with(
  number: 3,
  title: "Android. Разработка приложения с динамической разметкой",
)

= Цель работы

Целью лабораторной работы является разработка Android-приложения с программируемой (динамической) разметкой, в котором количество элементов интерфейса переменно, их расположение и перемещение задаются в коде, а обработка событий выполняется регулярно по таймеру.

По варианту задания реализуется «Аниматор сортировки» — элементами сортировки являются текстовые поля с числами, графически отображается процесс перестановки элементов в массиве.

= Выбор технологии реализации

Приложение реализовано на языке Kotlin для платформы Android. Использованы следующие средства.

- `Activity` — главное окно приложения; весь интерфейс создаётся программно в `onCreate`, XML-разметка не используется.
- Стандартные виджеты `LinearLayout`, `FrameLayout`, `TextView`, `Button`, `SeekBar`.
- `ViewPropertyAnimator` (метод `View.animate()`) — плавное перемещение ячеек при перестановке.
- `Handler` с `postDelayed` — регулярная обработка событий, один шаг сортировки на тик таймера.

Сборка выполняется системой Gradle, проект совместим с Android Studio (minSdk 24, targetSdk 34).

= Общая структура приложения

Приложение состоит из одного класса `MainActivity`. Состояние хранится в следующих полях.

```kotlin
private val cells = mutableListOf<TextView>() // ячейки в логическом порядке
private var elementCount = 6

private val steps = ArrayDeque<Step>()        // очередь шагов анимации
private val handler = Handler(Looper.getMainLooper())
private var running = false
```

Список `cells` хранит ячейки-`TextView` в логическом порядке массива; при перестановке элементы списка меняются местами вместе с анимацией перемещения на экране. Шаг сортировки описывается небольшим data-классом.

```kotlin
/** Шаг сортировки: сравнение или перестановка соседних элементов. */
private data class Step(val i: Int, val j: Int, val isSwap: Boolean)
```

= Реализация динамической разметки

Корневой контейнер и все элементы управления создаются в коде. Размеры в пикселях вычисляются из dp с учётом плотности экрана.

```kotlin
private fun dp(v: Float): Int = (v * resources.displayMetrics.density).toInt()

override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)

    val root = LinearLayout(this)
    root.orientation = LinearLayout.VERTICAL
    root.setPadding(dp(16f), dp(16f), dp(16f), dp(16f))
    ...
    field = FrameLayout(this)
    root.addView(field, LinearLayout.LayoutParams(
        ViewGroup.LayoutParams.MATCH_PARENT, dp(cellSize + 32f)))
    ...
    setContentView(root)
    createCells()
}
```

Контейнером для ячеек служит `FrameLayout` — он не управляет позициями детей, поэтому координаты ячеек задаются и анимируются свободно через свойства `x` и `y`.

= Переменное количество элементов

Количество ячеек регулируется ползунком `SeekBar` в диапазоне от 3 до 10; при изменении значения поле пересоздаётся.

```kotlin
val seek = SeekBar(this)
seek.max = 7 // 3..10 элементов
seek.progress = elementCount - 3
seek.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
    override fun onProgressChanged(sb: SeekBar?, value: Int, fromUser: Boolean) {
        elementCount = value + 3
        createCells()
    }
    override fun onStartTrackingTouch(sb: SeekBar?) {}
    override fun onStopTrackingTouch(sb: SeekBar?) {}
})
```

= Программное расположение элементов

Ячейки создаются в цикле, получают случайные двузначные числа и размещаются вдоль горизонтали. Координата X вычисляется по логическому номеру.

```kotlin
/** Координата X ячейки с логическим номером i. */
private fun xFor(i: Int): Float = (i * dp(cellSize + cellGap)).toFloat()

private fun createCells() {
    stopAnimation()
    field.removeAllViews()
    cells.clear()
    countLabel.text = "Элементов: $elementCount"
    for (i in 0 until elementCount) {
        val cell = TextView(this)
        cell.text = Random.nextInt(10, 100).toString()
        cell.textSize = 18f
        cell.gravity = Gravity.CENTER
        cell.setBackgroundColor(Color.rgb(187, 222, 251))
        val lp = FrameLayout.LayoutParams(dp(cellSize), dp(cellSize))
        field.addView(cell, lp)
        cell.x = xFor(i)
        cell.y = dp(16f).toFloat()
        cells.add(cell)
    }
    status.text = "Создано $elementCount элементов"
}
```

= Построение очереди шагов сортировки

По нажатию кнопки «Сортировать» пузырьковая сортировка прогоняется по копии массива значений, а каждое сравнение и каждая перестановка записываются в очередь шагов. Такое разделение упрощает анимацию — алгоритм выполняется мгновенно, а его шаги воспроизводятся затем по таймеру.

```kotlin
private fun startSort() {
    if (running) return
    steps.clear()
    val a = cells.map { it.text.toString().toInt() }.toIntArray()
    for (pass in 0 until a.size - 1)
        for (i in 0 until a.size - 1 - pass) {
            steps.addLast(Step(i, i + 1, isSwap = false))
            if (a[i] > a[i + 1]) {
                val t = a[i]; a[i] = a[i + 1]; a[i + 1] = t
                steps.addLast(Step(i, i + 1, isSwap = true))
            }
        }
    running = true
    status.text = "Сортировка..."
    handler.postDelayed(stepRunnable, STEP_DELAY)
}
```

= Регулярная обработка событий и анимация перемещения

Шаги исполняются объектом `Runnable`, который в конце каждого тика планирует сам себя через `handler.postDelayed` — это и есть регулярная обработка событий. Сравниваемая пара подсвечивается жёлтым, переставляемая — красным; перестановка выполняется встречной анимацией свойства `x` двух ячеек с одновременным обменом их позиций в списке `cells`.

```kotlin
private val stepRunnable = object : Runnable {
    override fun run() {
        resetColors()
        if (steps.isEmpty()) {
            running = false
            for (c in cells) c.setBackgroundColor(Color.rgb(200, 230, 201))
            status.text = "Отсортировано"
            return
        }
        val step = steps.removeFirst()
        val a = cells[step.i]
        val b = cells[step.j]
        if (step.isSwap) {
            a.setBackgroundColor(Color.rgb(255, 205, 210))
            b.setBackgroundColor(Color.rgb(255, 205, 210))
            // анимация обмена местами
            a.animate().x(xFor(step.j)).setDuration(STEP_DELAY * 3 / 4)
            b.animate().x(xFor(step.i)).setDuration(STEP_DELAY * 3 / 4)
            cells[step.i] = b
            cells[step.j] = a
            status.text = "Перестановка ${a.text} и ${b.text}"
        } else {
            a.setBackgroundColor(Color.rgb(255, 249, 196))
            b.setBackgroundColor(Color.rgb(255, 249, 196))
            status.text = "Сравнение ${a.text} и ${b.text}"
        }
        handler.postDelayed(this, STEP_DELAY)
    }
}
```

Кнопка «Перемешать» случайно переставляет значения ячеек, после чего сортировку можно запускать повторно. При пересоздании поля или повторном запуске таймер останавливается методом `handler.removeCallbacks`.

= Результат работы программы

После запуска приложение отображает ряд ячеек со случайными числами, ползунок количества элементов, кнопки «Создать», «Перемешать», «Сортировать» и строку состояния. При сортировке пары ячеек поочерёдно подсвечиваются, ячейки с большими значениями плавно «всплывают» вправо, по завершении все ячейки окрашиваются зелёным и выводится сообщение «Отсортировано». Приложение проверено на эмуляторе Android 14 (API 34); снимки экрана приведены ниже.

#grid(
  columns: (1fr, 1fr, 1fr),
  gutter: 8pt,
  fig(image("screen1_start.png"), [Начальное состояние]),
  fig(image("screen2_sorting.png"), [Анимация перестановки]),
  fig(image("screen3_done.png"), [Сортировка завершена]),
)

На втором снимке зафиксирован момент перестановки — ячейки «95» и «36» подсвечены красным и движутся навстречу друг другу, строка состояния показывает текущую операцию.

Проект собирается в Android Studio стандартной командой `gradlew assembleDebug`.

= AndroidManifest.xml

#raw(read("SortAnimator/app/src/main/AndroidManifest.xml"), lang: "xml", block: true)

= Выводы

Разработано Android-приложение «Аниматор сортировки» с полностью программируемой разметкой. Количество элементов изменяется ползунком во время работы, расположение ячеек вычисляется в коде, перестановки отображаются плавной анимацией свойств, а шаги алгоритма исполняются регулярно по таймеру `Handler.postDelayed`. Разделение алгоритма и анимации через очередь шагов позволило сохранить код простым — сортировка выполняется на копии массива, а интерфейс лишь воспроизводит записанные шаги.

= Приложение. Текст программы

== MainActivity.kt
#raw(read("SortAnimator/app/src/main/java/ru/nstu/sortanimator/MainActivity.kt"), lang: "kotlin", block: true)

== app/build.gradle.kts
#raw(read("SortAnimator/app/build.gradle.kts"), lang: "kotlin", block: true)
