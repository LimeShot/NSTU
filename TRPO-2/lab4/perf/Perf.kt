import java.io.File
import java.util.Random

/** Тестирование производительности и профилирование памяти сортировки слиянием.
 *
 *  Замеряются: «грязное» (среднее по прогонам, со сборкой мусора и JIT)
 *  и минимальное время работы, число сравнений (трудоёмкость),
 *  объём кучи, занимаемый структурой данных, от размерности N.
 */
object Perf {

    private const val REPS = 7

    private fun randomArray(n: Int, rnd: Random): Array<Any> =
        Array(n) { rnd.nextDouble() as Any }

    private val cmp = { a: Any, b: Any -> (a as Double).compareTo(b as Double) }

    /** Время одного прогона, мс. */
    private fun timeOf(action: () -> Unit): Double {
        val t0 = System.nanoTime()
        action()
        return (System.nanoTime() - t0) / 1e6
    }

    private fun usedMemory(): Long {
        val rt = Runtime.getRuntime()
        repeat(5) { System.gc(); Thread.sleep(50) }
        return rt.totalMemory() - rt.freeMemory()
    }

    private fun timing() {
        val rnd = Random(42)
        File("perf_time.csv").printWriter().use { out ->
            out.println("n,imp_min_ms,imp_avg_ms,fun_min_ms,fun_avg_ms,comparisons")
            var n = 1000
            while (n <= 512000) {
                val impTimes = mutableListOf<Double>()
                val funTimes = mutableListOf<Double>()
                var comparisons = 0L
                repeat(REPS) {
                    val data = randomArray(n, rnd)

                    val arr = data.copyOf()
                    impTimes.add(timeOf { MergeSort.imperative(arr, cmp) })

                    val list = data.toList()
                    funTimes.add(timeOf { MergeSort.functional(list, cmp) })

                    // трудоёмкость: подсчёт сравнений счётчиком в функции сравнения
                    var c = 0L
                    val arr2 = data.copyOf()
                    MergeSort.imperative(arr2) { a, b -> c++; (a as Double).compareTo(b as Double) }
                    comparisons = c
                }
                out.println("%d,%.3f,%.3f,%.3f,%.3f,%d".format(
                    n, impTimes.min(), impTimes.average(),
                    funTimes.min(), funTimes.average(), comparisons))
                println("N=$n: имп. ${"%.1f".format(impTimes.min())} мс, " +
                    "функц. ${"%.1f".format(funTimes.min())} мс, сравнений $comparisons")
                n *= 2
            }
        }
    }

    private fun memory() {
        val ut = DoubleType()
        File("perf_memory.csv").printWriter().use { out ->
            out.println("n,bytes,bytes_per_element,nodes")
            var n = 10000
            while (n <= 640000) {
                val before = usedMemory()
                val table = HashTable(1000, ut)
                val rnd = Random(1)
                for (i in 0 until n) table.addToEnd(rnd.nextDouble())
                val after = usedMemory()
                val bytes = after - before
                // вспомогательные объекты: по одному узлу Node на элемент
                out.println("%d,%d,%.1f,%d".format(n, bytes, bytes.toDouble() / n, table.size))
                println("N=$n: ${bytes / 1024} КБ, ${"%.1f".format(bytes.toDouble() / n)} Б/элемент, узлов ${table.size}")
                if (table.size < 0) println(table.get(0)) // защита от выбрасывания table оптимизатором
                n *= 2
            }
        }
    }

    @JvmStatic
    fun main(args: Array<String>) {
        println("-- Прогрев JIT --")
        repeat(3) {
            val a = randomArray(50000, Random(7))
            MergeSort.imperative(a, cmp)
            MergeSort.functional(a.toList(), cmp)
        }
        println("-- Замер времени --")
        timing()
        println("-- Замер памяти --")
        memory()
    }
}
