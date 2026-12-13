package ru.nstu.sortanimator

import android.app.Activity
import android.graphics.Color
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.ViewGroup
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.SeekBar
import android.widget.TextView
import kotlin.random.Random

/** Аниматор сортировки. Вся разметка создаётся программно: переменное
 *  количество элементов (TextView с числами), их расположение и перемещение,
 *  регулярная обработка событий через Handler.postDelayed.
 */
class MainActivity : Activity() {

    /** Шаг сортировки: сравнение или перестановка соседних элементов. */
    private data class Step(val i: Int, val j: Int, val isSwap: Boolean)

    private lateinit var field: FrameLayout      // поле с ячейками
    private lateinit var status: TextView        // строка состояния
    private lateinit var countLabel: TextView

    private val cells = mutableListOf<TextView>() // ячейки в логическом порядке
    private var elementCount = 6

    private val steps = ArrayDeque<Step>()        // очередь шагов анимации
    private val handler = Handler(Looper.getMainLooper())
    private var running = false

    private val cellGap = 8f     // зазор между ячейками, dp
    private var cellPx = 0       // размер ячейки в пикселях, зависит от ширины поля

    private fun dp(v: Float): Int = (v * resources.displayMetrics.density).toInt()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val root = LinearLayout(this)
        root.orientation = LinearLayout.VERTICAL
        root.setPadding(dp(16f), dp(16f), dp(16f), dp(16f))

        val title = TextView(this)
        title.text = "Аниматор сортировки (пузырёк)"
        title.textSize = 20f
        root.addView(title)

        // регулировка количества элементов
        countLabel = TextView(this)
        root.addView(countLabel)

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
        root.addView(seek)

        // поле, на котором размещаются и перемещаются ячейки
        field = FrameLayout(this)
        root.addView(field, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, dp(88f)))

        // кнопки управления
        val buttons = LinearLayout(this)
        buttons.orientation = LinearLayout.HORIZONTAL
        root.addView(buttons)

        addButton(buttons, "Создать") { createCells() }
        addButton(buttons, "Перемешать") { shuffleCells() }
        addButton(buttons, "Сортировать") { startSort() }

        status = TextView(this)
        status.textSize = 16f
        root.addView(status)

        setContentView(root)
        // ширина поля известна только после раскладки
        field.post { createCells() }
    }

    private fun addButton(parent: LinearLayout, text: String, onClick: () -> Unit) {
        val b = Button(this)
        b.text = text
        b.setOnClickListener { onClick() }
        parent.addView(b)
    }

    /** Координата X ячейки с логическим номером i. */
    private fun xFor(i: Int): Float = (i * (cellPx + dp(cellGap))).toFloat()

    /** Создание переменного количества ячеек со случайными числами.
     *  Размер ячейки вычисляется из ширины поля, чтобы помещались все. */
    private fun createCells() {
        stopAnimation()
        field.removeAllViews()
        cells.clear()
        countLabel.text = "Элементов: $elementCount"
        cellPx = minOf(field.width / elementCount - dp(cellGap), dp(64f))
        for (i in 0 until elementCount) {
            val cell = TextView(this)
            cell.text = Random.nextInt(10, 100).toString()
            cell.textSize = 18f
            cell.gravity = Gravity.CENTER
            cell.setBackgroundColor(Color.rgb(187, 222, 251))
            val lp = FrameLayout.LayoutParams(cellPx, cellPx)
            field.addView(cell, lp)
            cell.x = xFor(i)
            cell.y = dp(12f).toFloat()
            cells.add(cell)
        }
        status.text = "Создано $elementCount элементов"
    }

    /** Перемешивание: значения меняются, ячейки остаются на местах. */
    private fun shuffleCells() {
        stopAnimation()
        val values = cells.map { it.text.toString() }.shuffled()
        for (i in cells.indices) cells[i].text = values[i]
        status.text = "Перемешано"
    }

    /** Пузырьковая сортировка по копии массива: шаги складываются в очередь,
     *  затем исполняются по таймеру. */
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

    /** Регулярная обработка событий: один шаг сортировки на тик таймера. */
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

    private fun resetColors() {
        for (c in cells) c.setBackgroundColor(Color.rgb(187, 222, 251))
    }

    private fun stopAnimation() {
        running = false
        steps.clear()
        handler.removeCallbacks(stepRunnable)
    }

    companion object {
        private const val STEP_DELAY = 600L // период таймера, мс
    }
}
