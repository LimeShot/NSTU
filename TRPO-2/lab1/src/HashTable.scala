import java.io.{BufferedReader, DataInputStream, DataOutputStream, FileInputStream, FileOutputStream, FileReader, PrintWriter}
import scala.collection.mutable.ArrayBuffer

/** Структура данных «вектор, содержащий заголовки списков» (хэш-таблица),
 *  вариант 11 — порт Java-класса HashTable.
 *
 *  Экземпляр хранит объекты одного типа, описанного обёрткой UserType.
 *  Логический номер элемента — порядковый номер при обходе корзин
 *  (корзина 0 от головы к хвосту, затем корзина 1 и т.д.).
 */
class HashTable(val bucketCount: Int, val userType: UserType) {

  def this(userType: UserType) = this(10, userType)

  private class Node(val value: AnyRef) {
    var next: Node = null
  }

  private val heads = new Array[Node](bucketCount)
  private var count = 0

  def size: Int = count

  private def hash(value: AnyRef): Int = {
    val h = value.hashCode()
    (if (h < 0) -h else h) % bucketCount
  }

  /** Добавление в конец цепочки своей корзины. */
  def addToEnd(value: AnyRef): Unit = appendToBucket(hash(value), value)

  private def appendToBucket(b: Int, value: AnyRef): Unit = {
    val newNode = new Node(value)
    if (heads(b) == null) heads(b) = newNode
    else {
      var cur = heads(b)
      while (cur.next != null) cur = cur.next
      cur.next = newNode
    }
    count += 1
  }

  /** Получение по логическому номеру. */
  def get(index: Int): AnyRef = {
    checkIndex(index, count - 1)
    var i = 0
    var result: AnyRef = null
    var b = 0
    while (b < bucketCount && result == null) {
      var cur = heads(b)
      while (cur != null && result == null) {
        if (i == index) result = cur.value
        i += 1
        cur = cur.next
      }
      b += 1
    }
    result
  }

  /** Вставка по логическому номеру. */
  def insert(value: AnyRef, index: Int): Unit = {
    checkIndex(index, count)
    if (index == count) { addToEnd(value); return }
    var i = 0
    for (b <- 0 until bucketCount) {
      var prev: Node = null
      var cur = heads(b)
      while (cur != null) {
        if (i == index) {
          val newNode = new Node(value)
          if (prev == null) { newNode.next = heads(b); heads(b) = newNode }
          else              { newNode.next = cur; prev.next = newNode }
          count += 1
          return
        }
        prev = cur; cur = cur.next; i += 1
      }
    }
  }

  /** Удаление по логическому номеру. */
  def delete(index: Int): Unit = {
    checkIndex(index, count - 1)
    var i = 0
    for (b <- 0 until bucketCount) {
      var prev: Node = null
      var cur = heads(b)
      while (cur != null) {
        if (i == index) {
          if (prev == null) heads(b) = cur.next
          else prev.next = cur.next
          count -= 1
          return
        }
        prev = cur; cur = cur.next; i += 1
      }
    }
  }

  private def checkIndex(index: Int, max: Int): Unit =
    if (index < 0 || index > max)
      throw new IndexOutOfBoundsException(s"Index out of bounds: $index")

  /** Итератор forEach: формальный параметр — функция (вместо Java-интерфейса Callback). */
  def forEach(f: AnyRef => Unit): Unit =
    for (b <- 0 until bucketCount) {
      var cur = heads(b)
      while (cur != null) { f(cur.value); cur = cur.next }
    }

  /** Итератор firstThat: возвращает первый элемент, на котором сработал предикат. */
  def firstThat(p: AnyRef => Boolean): Option[AnyRef] = {
    var result: Option[AnyRef] = None
    forEach(v => if (result.isEmpty && p(v)) result = Some(v))
    result
  }

  def getAllObjects: ArrayBuffer[AnyRef] = {
    val list = ArrayBuffer.empty[AnyRef]
    forEach(list += _)
    list
  }

  /** Сортировка, T = N*log2(N). Возвращает новую сбалансированную таблицу,
   *  обход которой даёт элементы в порядке сортировки.
   *  @param cmp        внешняя функция сравнения; по умолчанию компаратор типа
   *  @param imperative императивная (циклическое слияние на массиве) либо
   *                    функциональная (рекурсивное разделение и слияние списков)
   */
  def sort(cmp: (AnyRef, AnyRef) => Int = userType.comparator,
           imperative: Boolean = false): HashTable = {
    val sorted: Seq[AnyRef] =
      if (imperative) {
        val arr = getAllObjects.toArray
        MergeSort.imperative(arr, cmp)
        arr.toSeq
      } else
        MergeSort.functional(getAllObjects.toList)((a, b) => cmp(a, b) < 0)
    HashTable.buildBalanced(sorted, bucketCount, userType)
  }

  /** Сериализация в текстовый файл: по строке formatted-значения на элемент. */
  def saveToText(filePath: String): Unit = {
    val writer = new PrintWriter(filePath)
    try forEach(v => writer.println(userType.format(v)))
    finally writer.close()
  }

  /** Сериализация в собственный двоичный формат (writeUTF для каждого элемента). */
  def saveToBin(filePath: String): Unit = {
    val dos = new DataOutputStream(new FileOutputStream(filePath))
    try {
      dos.writeInt(count)
      forEach(v => dos.writeUTF(userType.format(v)))
    } finally dos.close()
  }

  /** Текстовое представление состояния корзин. */
  def bucketStructure: String = {
    val sb = new StringBuilder
    for (b <- 0 until bucketCount) {
      sb.append(s"корзина $b: ")
      if (heads(b) == null) sb.append("(пусто)")
      else {
        var cur = heads(b)
        while (cur != null) {
          sb.append(cur.value.toString)
          if (cur.next != null) sb.append(" -> ")
          cur = cur.next
        }
      }
      if (b < bucketCount - 1) sb.append("\n")
    }
    sb.toString
  }
}

object HashTable {

  /** Балансировка: новая таблица, цепочки корзин которой имеют равную длину,
   *  а обход сохраняет порядок последовательности seq.
   */
  def buildBalanced(seq: Seq[AnyRef], bucketCount: Int, userType: UserType): HashTable = {
    val table = new HashTable(bucketCount, userType)
    val perBucket = math.max(1, math.ceil(seq.size.toDouble / bucketCount).toInt)
    for ((v, i) <- seq.zipWithIndex)
      table.appendToBucket(math.min(i / perBucket, bucketCount - 1), v)
    table
  }

  /** Загрузка из текстового файла. */
  def loadFromText(filePath: String, bucketCount: Int, userType: UserType): HashTable = {
    val table = new HashTable(bucketCount, userType)
    val reader = new BufferedReader(new FileReader(filePath))
    try {
      var line = reader.readLine()
      while (line != null) {
        if (line.trim.nonEmpty) table.addToEnd(userType.parseValue(line))
        line = reader.readLine()
      }
    } finally reader.close()
    table
  }

  /** Загрузка из двоичного файла. */
  def loadFromBin(filePath: String, bucketCount: Int, userType: UserType): HashTable = {
    val table = new HashTable(bucketCount, userType)
    val dis = new DataInputStream(new FileInputStream(filePath))
    try {
      val n = dis.readInt()
      for (_ <- 0 until n) table.addToEnd(userType.parseValue(dis.readUTF()))
    } finally dis.close()
    table
  }
}
