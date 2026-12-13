import java.io.{BufferedReader, InputStreamReader, IOException}
import java.util.{Locale, Scanner}

/** Обёртка хранимого типа «разреженная матрица» — порт Java-класса SparseMatrixType. */
class SparseMatrixType extends UserType {

  override def typeName: String = "SparseMatrix"

  override def create(): AnyRef = new SparseMatrix()

  override def cloneOf(obj: AnyRef): AnyRef = obj match {
    case original: SparseMatrix =>
      val copy = new SparseMatrix(original.n, original.m)
      for (e <- original.elems) copy.elems += SparseMatrix.Elem(e.x, e.y, e.v)
      copy
    case _ => throw new IllegalArgumentException("Object is not SparseMatrix")
  }

  override def readValue(in: InputStreamReader): AnyRef = {
    val line = new BufferedReader(in).readLine()
    if (line == null) throw new IOException("Empty input")
    parseValue(line)
  }

  /** Ожидается строка вида: "n m x1 y1 v1 x2 y2 v2 ...". */
  override def parseValue(ss: String): AnyRef = {
    val scanner = new Scanner(ss).useLocale(Locale.US)
    require(scanner.hasNextInt, "Expected format: n m x1 y1 v1 x2 y2 v2 ...")
    val matrix = new SparseMatrix(scanner.nextInt(), scanner.nextInt())
    while (scanner.hasNextInt) {
      val x = scanner.nextInt(); val y = scanner.nextInt()
      require(scanner.hasNextDouble, s"Missing value for element at ($x, $y)")
      val v = scanner.nextDouble()
      if (v != 0) matrix.setElem(x, y, v)
    }
    matrix
  }

  override def format(obj: AnyRef): String = {
    val mtx = obj.asInstanceOf[SparseMatrix]
    val parts = mtx.elems.map(e => s"${e.x} ${e.y} ${e.v}").mkString(" ")
    s"${mtx.n} ${mtx.m} $parts".trim
  }

  /** Сравнение по норме Фробениуса — делегирует compare из Ordered[SparseMatrix]. */
  override def comparator: (AnyRef, AnyRef) => Int =
    (o1, o2) => o1.asInstanceOf[SparseMatrix].compare(o2.asInstanceOf[SparseMatrix])
}
