import scala.annotation.tailrec
import scala.reflect.ClassTag

/** Сортировка слиянием, T = N*log2(N).
 *
 *  Два стиля реализации:
 *   - функциональный: рекурсивное разделение списка и рекурсивное слияние,
 *     без изменяемого состояния;
 *   - императивный: циклическое (bottom-up) слияние на массиве с однократным
 *     проходом слияния, изменение на месте.
 *
 *  Два способа задания операции сравнения:
 *   - внешняя функция сравнения как параметр метода (less / cmp);
 *   - переопределённая операция сравнения «в шаблоне» — перегрузки,
 *     использующие Ordering[T] (для Ordered[T] он выводится автоматически).
 */
object MergeSort {

  // ----- функциональный стиль -----

  /** Рекурсивное разделение: список делится пополам до тривиальных. */
  def functional[T](list: List[T])(less: (T, T) => Boolean): List[T] =
    if (list.length <= 1) list
    else {
      val (left, right) = list.splitAt(list.length / 2)
      merge(functional(left)(less), functional(right)(less), Nil)(less)
    }

  /** Рекурсивное слияние двух упорядоченных списков (хвостовая рекурсия). */
  @tailrec
  private def merge[T](a: List[T], b: List[T], acc: List[T])(less: (T, T) => Boolean): List[T] =
    (a, b) match {
      case (Nil, _) => acc.reverse ::: b
      case (_, Nil) => acc.reverse ::: a
      case (x :: xs, y :: ys) =>
        if (less(y, x)) merge(a, ys, y :: acc)(less)
        else merge(xs, b, x :: acc)(less)
    }

  /** Сравнение «в шаблоне»: неявный Ordering[T] вместо внешней функции. */
  def functionalOrd[T](list: List[T])(using ord: Ordering[T]): List[T] =
    functional(list)(ord.lt)

  // ----- императивный стиль -----

  /** Однократное слияние: один проход по массиву src, слияние соседних
   *  упорядоченных блоков длины width в массив dst.
   */
  def singleMergePass[T](src: Array[T], dst: Array[T], width: Int, cmp: (T, T) => Int): Unit = {
    var lo = 0
    while (lo < src.length) {
      val mid = math.min(lo + width, src.length)
      val hi  = math.min(lo + 2 * width, src.length)
      var i = lo; var j = mid; var k = lo
      while (i < mid && j < hi) {
        if (cmp(src(j), src(i)) < 0) { dst(k) = src(j); j += 1 }
        else                         { dst(k) = src(i); i += 1 }
        k += 1
      }
      while (i < mid) { dst(k) = src(i); i += 1; k += 1 }
      while (j < hi)  { dst(k) = src(j); j += 1; k += 1 }
      lo = hi
    }
  }

  /** Циклическое слияние (bottom-up): ширина блока удваивается,
   *  src и буфер меняются ролями; сортировка на месте.
   */
  def imperative[T: ClassTag](arr: Array[T], cmp: (T, T) => Int): Unit = {
    val buf = new Array[T](arr.length)
    var src = arr; var dst = buf
    var width = 1
    while (width < arr.length) {
      singleMergePass(src, dst, width, cmp)
      val t = src; src = dst; dst = t
      width *= 2
    }
    if (src ne arr) System.arraycopy(src, 0, arr, 0, arr.length)
  }

  /** Императивная сортировка со сравнением «в шаблоне» (Ordering[T]). */
  def imperativeOrd[T: ClassTag](arr: Array[T])(using ord: Ordering[T]): Unit =
    imperative(arr, ord.compare)
}
