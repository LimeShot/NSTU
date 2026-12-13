import java.io.{DataInputStream, DataOutputStream, File, FileInputStream, FileOutputStream, PrintWriter}
import java.util.{Locale, Scanner}
import scala.collection.mutable.ArrayBuffer

/** Разреженная матрица переменной размерности — порт Java-класса SparseMatrix.
 *  Ненулевые коэффициенты представлены вектором элементов (x, y, v).
 *  Сравнение «в шаблоне» — наследование Ordered[SparseMatrix] (по норме Фробениуса).
 */
class SparseMatrix(var n: Int, var m: Int) extends Ordered[SparseMatrix] {

  def this() = this(0, 0)

  val elems: ArrayBuffer[SparseMatrix.Elem] = ArrayBuffer.empty

  def this(dense: Array[Array[Double]]) = {
    this(dense.length, dense(0).length)
    for (i <- 0 until n; j <- 0 until m if dense(i)(j) != 0)
      elems += SparseMatrix.Elem(i, j, dense(i)(j))
  }

  /** Сложение матриц. */
  def add(b: SparseMatrix): SparseMatrix = {
    require(n == b.n && m == b.m, "Размерности матриц не совпадают")
    val res = new SparseMatrix(n, m)
    for (ea <- elems) {
      b.elems.find(eb => eb.x == ea.x && eb.y == ea.y) match {
        case Some(eb) => if (ea.v + eb.v != 0) res.elems += SparseMatrix.Elem(ea.x, ea.y, ea.v + eb.v)
        case None     => res.elems += SparseMatrix.Elem(ea.x, ea.y, ea.v)
      }
    }
    for (eb <- b.elems if !elems.exists(ea => ea.x == eb.x && ea.y == eb.y))
      res.elems += SparseMatrix.Elem(eb.x, eb.y, eb.v)
    res
  }

  /** Умножение матриц. */
  def multiply(b: SparseMatrix): SparseMatrix = {
    require(m == b.n, "Размерности матриц не совпадают")
    val res = new SparseMatrix(n, b.m)
    for (ea <- elems; eb <- b.elems if ea.y == eb.x) {
      res.elems.find(er => er.x == ea.x && er.y == eb.y) match {
        case Some(er) => er.v += ea.v * eb.v
        case None     => res.elems += SparseMatrix.Elem(ea.x, eb.y, ea.v * eb.v)
      }
    }
    res.elems.filterInPlace(_.v != 0)
    res
  }

  /** Умножение на скаляр. */
  def multiply(b: Double): SparseMatrix = {
    val res = new SparseMatrix(n, m)
    for (e <- elems) res.elems += SparseMatrix.Elem(e.x, e.y, e.v * b)
    res
  }

  def transpose(): SparseMatrix = {
    val res = new SparseMatrix(m, n)
    for (e <- elems) res.elems += SparseMatrix.Elem(e.y, e.x, e.v)
    res
  }

  def setElem(x: Int, y: Int, v: Double): SparseMatrix = {
    if (x < 0 || x >= n || y < 0 || y >= m)
      throw new IndexOutOfBoundsException("Индексы вне границ матрицы")
    elems.find(e => e.x == x && e.y == y) match {
      case Some(e) => if (v == 0) elems -= e else e.v = v
      case None    => if (v != 0) elems += SparseMatrix.Elem(x, y, v)
    }
    this
  }

  /** Норма Фробениуса — критерий сравнения матриц. */
  def frobeniusNorm: Double = math.sqrt(elems.map(e => e.v * e.v).sum)

  /** Переопределённая операция сравнения «в шаблоне». */
  override def compare(that: SparseMatrix): Int =
    java.lang.Double.compare(this.frobeniusNorm, that.frobeniusNorm)

  def saveToText(filePath: String): Unit = {
    val writer = new PrintWriter(filePath)
    try {
      writer.println(s"$n $m")
      for (e <- elems) writer.println(s"${e.x} ${e.y} ${e.v}")
    } finally writer.close()
  }

  def saveToBin(fileName: String): Unit = {
    val dos = new DataOutputStream(new FileOutputStream(fileName))
    try {
      dos.writeInt(n); dos.writeInt(m); dos.writeInt(elems.size)
      for (e <- elems) { dos.writeInt(e.x); dos.writeInt(e.y); dos.writeDouble(e.v) }
    } finally dos.close()
  }

  def matricesEqual(other: SparseMatrix): Boolean =
    n == other.n && m == other.m && elems.size == other.elems.size &&
      elems.zip(other.elems).forall { case (a, b) => a.x == b.x && a.y == b.y && a.v == b.v }

  def denseString: String = {
    val dense = Array.ofDim[Double](n, m)
    for (e <- elems) dense(e.x)(e.y) = e.v
    dense.map(row => row.map(v => f"$v%6.1f").mkString("[", " ", "]")).mkString("\n")
  }

  override def toString: String = {
    val body = elems.map(e => f"(${e.x},${e.y})=${e.v}%.1f").mkString(", ")
    s"SparseMatrix[${n}x$m, ${elems.size} элементов: ($body)]"
  }
}

object SparseMatrix {
  /** Элемент матрицы: координаты и значение. */
  case class Elem(x: Int, y: Int, var v: Double)

  /** Лексикографический порядок: размерности, затем последовательность элементов. */
  val LexicographicOrdering: Ordering[SparseMatrix] = new Ordering[SparseMatrix] {
    override def compare(a: SparseMatrix, b: SparseMatrix): Int = {
      var r = Integer.compare(a.n, b.n)
      if (r == 0) r = Integer.compare(a.m, b.m)
      var i = 0
      while (r == 0 && i < a.elems.size && i < b.elems.size) {
        val ea = a.elems(i)
        val eb = b.elems(i)
        r = Integer.compare(ea.x, eb.x)
        if (r == 0) r = Integer.compare(ea.y, eb.y)
        if (r == 0) r = java.lang.Double.compare(ea.v, eb.v)
        i += 1
      }
      if (r == 0) Integer.compare(a.elems.size, b.elems.size) else r
    }
  }

  def loadFromTxt(filePath: String): SparseMatrix = {
    val scanner = new Scanner(new File(filePath)).useLocale(Locale.US)
    try {
      val res = new SparseMatrix(scanner.nextInt(), scanner.nextInt())
      while (scanner.hasNextInt)
        res.setElem(scanner.nextInt(), scanner.nextInt(), scanner.nextDouble())
      res
    } finally scanner.close()
  }

  def loadFromBin(filePath: String): SparseMatrix = {
    val dis = new DataInputStream(new FileInputStream(filePath))
    try {
      val res = new SparseMatrix(dis.readInt(), dis.readInt())
      val count = dis.readInt()
      for (_ <- 0 until count)
        res.setElem(dis.readInt(), dis.readInt(), dis.readDouble())
      res
    } finally dis.close()
  }
}
