import org.junit.jupiter.api.Assertions.assertArrayEquals
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.DisplayName
import org.junit.jupiter.api.Test

/** Модульные тесты метода сортировки слиянием MergeSort из л.р.2.
 *
 *  Разделы: структурное тестирование (операторы, условия, пути),
 *  функциональное тестирование (граничные значения свойств данных),
 *  тестирование полупрозрачного ящика (свойства реализации).
 */
class MergeSortTest {

    private val asc = { a: Int, b: Int -> a.compareTo(b) }

    /** Эталон: копия массива, отсортированная библиотечной сортировкой. */
    private fun expected(arr: IntArray): IntArray {
        val copy = arr.copyOf()
        copy.sort()
        return copy
    }

    /** Прогон обеих реализаций (императивной и функциональной)
     *  с проверкой результата против эталона. */
    private fun checkBoth(data: IntArray) {
        val exp = expected(data).toTypedArray()

        val arr = data.toTypedArray()
        MergeSort.imperative(arr, asc)
        assertArrayEquals(exp, arr, "императивная: ${data.toList()}")

        val res = MergeSort.functional(data.toList(), asc)
        assertEquals(exp.toList(), res, "функциональная: ${data.toList()}")
    }

    // ---------- 1. Структурное тестирование ----------
    // Тестовые случаи подобраны так, чтобы исполнить все операторы,
    // оба исхода каждого условия и характерные пути singleMergePass.

    @Test @DisplayName("С1. Пустой набор (цикл слияния не исполняется)")
    fun testEmpty() = checkBoth(intArrayOf())

    @Test @DisplayName("С2. Один элемент (внешний цикл не исполняется)")
    fun testSingle() = checkBoth(intArrayOf(7))

    @Test @DisplayName("С3. Два элемента в прямом порядке (ветвь else)")
    fun testTwoOrdered() = checkBoth(intArrayOf(1, 2))

    @Test @DisplayName("С4. Два элемента в обратном порядке (ветвь if)")
    fun testTwoReversed() = checkBoth(intArrayOf(2, 1))

    @Test @DisplayName("С5. Длина не степень двойки (неполный последний блок)")
    fun testOddLength() = checkBoth(intArrayOf(5, 3, 9, 1, 7))

    @Test @DisplayName("С6. Левый блок исчерпывается первым (докопирование правого)")
    fun testLeftExhaustsFirst() = checkBoth(intArrayOf(1, 2, 7, 8, 3, 4, 5, 6))

    @Test @DisplayName("С7. Правый блок исчерпывается первым (докопирование левого)")
    fun testRightExhaustsFirst() = checkBoth(intArrayOf(5, 6, 7, 8, 1, 2, 3, 4))

    // ---------- 2. Функциональное тестирование ----------
    // Обязательные тестовые случаи по заданию.

    @Test @DisplayName("Ф1. Все значения одинаковые")
    fun testAllEqual() = checkBoth(intArrayOf(4, 4, 4, 4, 4, 4))

    @Test @DisplayName("Ф2. Неупорядоченный набор")
    fun testUnordered() = checkBoth(intArrayOf(8, 2, 6, 1, 9, 3, 7, 5))

    @Test @DisplayName("Ф3. Упорядочен в прямом порядке")
    fun testAscending() = checkBoth(intArrayOf(1, 2, 3, 4, 5, 6, 7, 8))

    @Test @DisplayName("Ф4. Упорядочен в обратном порядке")
    fun testDescending() = checkBoth(intArrayOf(8, 7, 6, 5, 4, 3, 2, 1))

    @Test @DisplayName("Ф5. Есть повторяющиеся элементы")
    fun testDuplicates() = checkBoth(intArrayOf(5, 1, 5, 3, 5, 2))

    @Test @DisplayName("Ф6. Несколько групп повторяющихся элементов")
    fun testDuplicateGroups() = checkBoth(intArrayOf(2, 7, 2, 9, 7, 2, 9, 7))

    @Test @DisplayName("Ф7. Экстремум в середине набора")
    fun testExtremeMiddle() = checkBoth(intArrayOf(5, 3, 99, 4, 6))

    @Test @DisplayName("Ф8. Экстремум в начале набора")
    fun testExtremeFirst() = checkBoth(intArrayOf(99, 5, 3, 4, 6))

    @Test @DisplayName("Ф9. Экстремум в конце набора")
    fun testExtremeLast() = checkBoth(intArrayOf(5, 3, 4, 6, 99))

    @Test @DisplayName("Ф10. Несколько совпадающих экстремумов")
    fun testSeveralExtremes() = checkBoth(intArrayOf(99, 3, 99, 4, 99))

    @Test @DisplayName("Ф11. Отрицательные значения и граничные Int")
    fun testBoundaryValues() =
        checkBoth(intArrayOf(Int.MAX_VALUE, -1, 0, Int.MIN_VALUE, 5, Int.MIN_VALUE))

    @Test @DisplayName("Ф12. Большой случайный набор (1000 элементов)")
    fun testLargeRandom() {
        val rnd = java.util.Random(42)
        checkBoth(IntArray(1000) { rnd.nextInt() })
    }

    @Test @DisplayName("Ф13. Внешняя функция сравнения: сортировка по убыванию")
    fun testExternalComparatorDesc() {
        val arr = arrayOf(3, 1, 4, 1, 5, 9, 2, 6)
        MergeSort.imperative(arr) { a, b -> b.compareTo(a) }
        assertArrayEquals(arrayOf(9, 6, 5, 4, 3, 2, 1, 1), arr)
    }

    @Test @DisplayName("Ф14. Сравнение «в шаблоне» через Comparable")
    fun testComparableVersion() {
        val res = MergeSort.functional(listOf("груша", "яблоко", "арбуз"))
        assertEquals(listOf("арбуз", "груша", "яблоко"), res)
    }

    // ---------- 3. Тестирование полупрозрачного ящика ----------
    // Дополнительные свойства, выявленные инспекцией кода.

    @Test @DisplayName("П1. Исходный набор не искажается: результат — перестановка исходного")
    fun testPermutationProperty() {
        val data = intArrayOf(5, 2, 8, 2, 9, 1)
        val arr = data.toTypedArray()
        MergeSort.imperative(arr, asc)
        assertEquals(data.toList().sorted(), arr.toList(),
            "результат должен содержать те же элементы")
        assertEquals(data.size, arr.size, "размер не должен меняться")
    }

    @Test @DisplayName("П2. Устойчивость: равные элементы сохраняют взаимный порядок")
    fun testStability() {
        // пары (ключ, номер); сравнение только по ключу
        val arr = arrayOf(2 to 0, 1 to 1, 2 to 2, 1 to 3, 2 to 4)
        MergeSort.imperative(arr) { a, b -> a.first.compareTo(b.first) }
        assertEquals(listOf(1 to 1, 1 to 3, 2 to 0, 2 to 2, 2 to 4), arr.toList(),
            "равные ключи должны идти в исходном порядке")
    }

    @Test @DisplayName("П3. Чётное и нечётное число проходов: все размеры 0..17")
    fun testAllSmallSizes() {
        // при размере 2..4 — буфер и массив меняются ролями 1-2 раза,
        // при 5..8 — 3 раза и т.д.; проверяются оба варианта чётности
        val rnd = java.util.Random(7)
        for (n in 0..17)
            checkBoth(IntArray(n) { rnd.nextInt(50) })
    }

    @Test @DisplayName("П4. Однократное слияние блоков шириной больше массива")
    fun testSingleMergePassWideWidth() {
        val src = arrayOf(1, 3, 2)
        val dst = arrayOf(0, 0, 0)
        MergeSort.singleMergePass(src, dst, width = 10, cmp = asc)
        // один блок: данные просто копируются без изменения порядка
        assertArrayEquals(arrayOf(1, 3, 2), dst)
    }

    @Test @DisplayName("П5. Однократное слияние двух соседних блоков ширины 2")
    fun testSingleMergePassPair() {
        val src = arrayOf(2, 5, 1, 4)
        val dst = arrayOf(0, 0, 0, 0)
        MergeSort.singleMergePass(src, dst, width = 2, cmp = asc)
        assertArrayEquals(arrayOf(1, 2, 4, 5), dst)
    }

    @Test @DisplayName("П6. Число сравнений не превышает N*log2(N)+N")
    fun testComparisonCount() {
        val n = 1024
        val rnd = java.util.Random(1)
        val arr = Array(n) { rnd.nextInt() }
        var count = 0
        MergeSort.imperative(arr) { a, b -> count++; a.compareTo(b) }
        val bound = n * 11 // log2(1024) = 10, с запасом на последний проход
        assertTrue(count <= bound, "сравнений $count, ожидалось не более $bound")
    }
}
