import java.io.BufferedReader
import java.io.IOException
import java.io.InputStreamReader
import java.util.Locale
import java.util.Scanner

/** Обёртка хранимого типа «разреженная матрица» — порт Java-класса SparseMatrixType. */
class SparseMatrixType : UserType {

    override fun typeName() = "SparseMatrix"

    override fun create(): Any = SparseMatrix()

    override fun cloneOf(obj: Any): Any {
        val original = obj as? SparseMatrix
            ?: throw IllegalArgumentException("Object is not SparseMatrix")
        val copy = SparseMatrix(original.n, original.m)
        for (e in original.elems) copy.elems.add(e.copy())
        return copy
    }

    override fun readValue(input: InputStreamReader): Any {
        val line = BufferedReader(input).readLine() ?: throw IOException("Empty input")
        return parseValue(line)
    }

    /** Ожидается строка вида: "n m x1 y1 v1 x2 y2 v2 ...". */
    override fun parseValue(ss: String): Any {
        val sc = Scanner(ss).useLocale(Locale.US)
        require(sc.hasNextInt()) { "Expected format: n m x1 y1 v1 x2 y2 v2 ..." }
        val matrix = SparseMatrix(sc.nextInt(), sc.nextInt())
        while (sc.hasNextInt()) {
            val x = sc.nextInt()
            val y = sc.nextInt()
            require(sc.hasNextDouble()) { "Missing value for element at ($x, $y)" }
            val v = sc.nextDouble()
            if (v != 0.0) matrix.setElem(x, y, v)
        }
        return matrix
    }

    override fun format(obj: Any): String {
        val mtx = obj as SparseMatrix
        val parts = mtx.elems.joinToString(" ") { "${it.x} ${it.y} ${it.v}" }
        return "${mtx.n} ${mtx.m} $parts".trim()
    }

    /** Сравнение по норме Фробениуса — делегирует compareTo из Comparable. */
    override val comparator: (Any, Any) -> Int =
        { o1, o2 -> (o1 as SparseMatrix).compareTo(o2 as SparseMatrix) }
}
