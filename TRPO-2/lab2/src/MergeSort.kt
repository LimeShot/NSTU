/** Сортировка слиянием, T = N*log2(N) — порт Scala-реализации из л.р.1.
 *
 *  Функциональный стиль: рекурсивное разделение и рекурсивное слияние
 *  неизменяемых списков. Императивный стиль: циклическое (bottom-up)
 *  слияние на массиве с однократным проходом слияния.
 *
 *  Операция сравнения задаётся внешней функцией-параметром cmp либо
 *  «в шаблоне» — через ограничение T : Comparable<T>.
 */
object MergeSort {

    // ----- функциональный стиль -----

    /** Рекурсивное разделение: список делится пополам до тривиальных. */
    fun <T> functional(list: List<T>, cmp: (T, T) -> Int): List<T> {
        if (list.size <= 1) return list
        val mid = list.size / 2
        return merge(
            functional(list.subList(0, mid), cmp),
            functional(list.subList(mid, list.size), cmp),
            cmp
        )
    }

    /** Слияние двух упорядоченных списков в новый список. */
    private fun <T> merge(a: List<T>, b: List<T>, cmp: (T, T) -> Int): List<T> {
        val res = mutableListOf<T>()
        var i = 0
        var j = 0
        while (i < a.size && j < b.size)
            if (cmp(b[j], a[i]) < 0) res.add(b[j++]) else res.add(a[i++])
        while (i < a.size) res.add(a[i++])
        while (j < b.size) res.add(b[j++])
        return res
    }

    /** Сравнение «в шаблоне»: ограничение типа Comparable. */
    fun <T : Comparable<T>> functional(list: List<T>): List<T> =
        functional(list) { a, b -> a.compareTo(b) }

    // ----- императивный стиль -----

    /** Однократное слияние: один проход по массиву src, слияние соседних
     *  упорядоченных блоков длины width в массив dst. */
    fun <T> singleMergePass(src: Array<T>, dst: Array<T>, width: Int, cmp: (T, T) -> Int) {
        var lo = 0
        while (lo < src.size) {
            val mid = minOf(lo + width, src.size)
            val hi = minOf(lo + 2 * width, src.size)
            var i = lo; var j = mid; var k = lo
            while (i < mid && j < hi)
                dst[k++] = if (cmp(src[j], src[i]) < 0) src[j++] else src[i++]
            while (i < mid) dst[k++] = src[i++]
            while (j < hi) dst[k++] = src[j++]
            lo = hi
        }
    }

    /** Циклическое слияние (bottom-up): ширина блока удваивается,
     *  src и буфер меняются ролями; сортировка на месте. */
    fun <T> imperative(arr: Array<T>, cmp: (T, T) -> Int) {
        val buf = arr.copyOf()
        var src = arr
        var dst = buf
        var width = 1
        while (width < arr.size) {
            singleMergePass(src, dst, width, cmp)
            val t = src; src = dst; dst = t
            width *= 2
        }
        if (src !== arr) System.arraycopy(src, 0, arr, 0, arr.size)
    }

    /** Императивная сортировка со сравнением «в шаблоне» (Comparable). */
    fun <T : Comparable<T>> imperative(arr: Array<T>) =
        imperative(arr) { a, b -> a.compareTo(b) }
}
