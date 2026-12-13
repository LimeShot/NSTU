import java.io.DataInputStream
import java.io.DataOutputStream
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.io.PrintWriter
import java.util.Locale
import java.util.Scanner
import kotlin.math.sqrt

/** Разреженная матрица переменной размерности — порт Java-класса SparseMatrix.
 *  Ненулевые коэффициенты представлены списком элементов (x, y, v).
 *  Сравнение «в шаблоне» — реализация Comparable (по норме Фробениуса).
 */
class SparseMatrix(var n: Int = 0, var m: Int = 0) : Comparable<SparseMatrix> {

    /** Элемент матрицы: координаты и значение. */
    data class Elem(val x: Int, val y: Int, var v: Double)

    val elems = mutableListOf<Elem>()

    constructor(dense: Array<DoubleArray>) : this(dense.size, dense[0].size) {
        for (i in 0 until n)
            for (j in 0 until m)
                if (dense[i][j] != 0.0) elems.add(Elem(i, j, dense[i][j]))
    }

    /** Сложение матриц. */
    fun add(b: SparseMatrix): SparseMatrix {
        require(n == b.n && m == b.m) { "Размерности матриц не совпадают" }
        val res = SparseMatrix(n, m)
        for (ea in elems) {
            val eb = b.elems.find { it.x == ea.x && it.y == ea.y }
            if (eb == null) res.elems.add(ea.copy())
            else if (ea.v + eb.v != 0.0) res.elems.add(Elem(ea.x, ea.y, ea.v + eb.v))
        }
        for (eb in b.elems)
            if (elems.none { it.x == eb.x && it.y == eb.y }) res.elems.add(eb.copy())
        return res
    }

    /** Умножение матриц. */
    fun multiply(b: SparseMatrix): SparseMatrix {
        require(m == b.n) { "Размерности матриц не совпадают" }
        val res = SparseMatrix(n, b.m)
        for (ea in elems)
            for (eb in b.elems)
                if (ea.y == eb.x) {
                    val er = res.elems.find { it.x == ea.x && it.y == eb.y }
                    if (er != null) er.v += ea.v * eb.v
                    else res.elems.add(Elem(ea.x, eb.y, ea.v * eb.v))
                }
        res.elems.removeAll { it.v == 0.0 }
        return res
    }

    /** Умножение на скаляр. */
    fun multiply(b: Double): SparseMatrix {
        val res = SparseMatrix(n, m)
        for (e in elems) res.elems.add(Elem(e.x, e.y, e.v * b))
        return res
    }

    fun transpose(): SparseMatrix {
        val res = SparseMatrix(m, n)
        for (e in elems) res.elems.add(Elem(e.y, e.x, e.v))
        return res
    }

    fun setElem(x: Int, y: Int, v: Double): SparseMatrix {
        if (x !in 0 until n || y !in 0 until m)
            throw IndexOutOfBoundsException("Индексы вне границ матрицы")
        val e = elems.find { it.x == x && it.y == y }
        when {
            e == null -> if (v != 0.0) elems.add(Elem(x, y, v))
            v == 0.0  -> elems.remove(e)
            else      -> e.v = v
        }
        return this
    }

    /** Норма Фробениуса — критерий сравнения матриц. */
    val frobeniusNorm: Double
        get() = sqrt(elems.sumOf { it.v * it.v })

    /** Переопределённая операция сравнения «в шаблоне». */
    override fun compareTo(other: SparseMatrix): Int =
        frobeniusNorm.compareTo(other.frobeniusNorm)

    fun saveToText(filePath: String) =
        PrintWriter(filePath).use { writer ->
            writer.println("$n $m")
            for (e in elems) writer.println("${e.x} ${e.y} ${e.v}")
        }

    fun saveToBin(fileName: String) =
        DataOutputStream(FileOutputStream(fileName)).use { dos ->
            dos.writeInt(n); dos.writeInt(m); dos.writeInt(elems.size)
            for (e in elems) { dos.writeInt(e.x); dos.writeInt(e.y); dos.writeDouble(e.v) }
        }

    fun matricesEqual(other: SparseMatrix): Boolean =
        n == other.n && m == other.m && elems == other.elems

    override fun toString(): String {
        val body = elems.joinToString(", ") { "(${it.x},${it.y})=%.1f".format(Locale.US, it.v) }
        return "SparseMatrix[${n}x$m, ${elems.size} элементов: ($body)]"
    }

    companion object {
        /** Лексикографический порядок: размерности, затем элементы. */
        val LEXICOGRAPHIC: Comparator<SparseMatrix> = Comparator { a, b ->
            var r = a.n.compareTo(b.n)
            if (r == 0) r = a.m.compareTo(b.m)
            var i = 0
            while (r == 0 && i < a.elems.size && i < b.elems.size) {
                val ea = a.elems[i]
                val eb = b.elems[i]
                r = ea.x.compareTo(eb.x)
                if (r == 0) r = ea.y.compareTo(eb.y)
                if (r == 0) r = ea.v.compareTo(eb.v)
                i++
            }
            if (r == 0) a.elems.size.compareTo(b.elems.size) else r
        }

        fun loadFromTxt(filePath: String): SparseMatrix =
            Scanner(File(filePath)).useLocale(Locale.US).use { sc ->
                val res = SparseMatrix(sc.nextInt(), sc.nextInt())
                while (sc.hasNextInt()) res.setElem(sc.nextInt(), sc.nextInt(), sc.nextDouble())
                res
            }

        fun loadFromBin(filePath: String): SparseMatrix =
            DataInputStream(FileInputStream(filePath)).use { dis ->
                val res = SparseMatrix(dis.readInt(), dis.readInt())
                repeat(dis.readInt()) {
                    res.setElem(dis.readInt(), dis.readInt(), dis.readDouble())
                }
                res
            }
    }
}
