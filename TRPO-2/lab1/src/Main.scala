/** Консольная демонстрация: один и тот же набор операций над структурой
 *  данных с разными хранимыми типами, полученными из фабрики.
 */
object Main {

  private def runTest(userType: UserType, values: Seq[String]): Unit = {
    println(s"=== Тип данных: ${userType.typeName} ===")
    val table = new HashTable(5, userType)

    println("-- Добавление в конец --")
    values.foreach(s => table.addToEnd(userType.parseValue(s)))
    println(table.bucketStructure)

    println(s"-- Получение по индексу: get(0) = ${table.get(0)}, get(${table.size - 1}) = ${table.get(table.size - 1)}")

    println("-- Вставка по индексу 1 --")
    table.insert(userType.cloneOf(table.get(0)), 1)
    println(table.getAllObjects.mkString("[", ", ", "]"))

    println("-- Удаление по индексу 1 --")
    table.delete(1)
    println(table.getAllObjects.mkString("[", ", ", "]"))

    println("-- Итератор forEach --")
    table.forEach(v => println(s"  элемент: $v"))

    println("-- Сортировка (функциональная, компаратор типа) --")
    val sortedF = table.sort()
    println(sortedF.getAllObjects.mkString("[", ", ", "]"))

    println("-- Сортировка (императивная, внешняя функция сравнения, по убыванию) --")
    val sortedI = table.sort((a, b) => -userType.comparator(a, b), imperative = true)
    println(sortedI.getAllObjects.mkString("[", ", ", "]"))

    println("-- Состояние корзин после сортировки (балансировка) --")
    println(sortedF.bucketStructure)

    println("-- Сериализация: текстовый и двоичный файлы --")
    val base = s"table_${userType.typeName}"
    sortedF.saveToText(s"$base.txt")
    sortedF.saveToBin(s"$base.bin")
    val fromTxt = HashTable.loadFromText(s"$base.txt", 5, userType)
    val fromBin = HashTable.loadFromBin(s"$base.bin", 5, userType)
    println(s"загружено из текста: ${fromTxt.size} элементов, из bin: ${fromBin.size} элементов")
    println(fromTxt.getAllObjects.mkString("[", ", ", "]"))
    println()
  }

  def main(args: Array[String]): Unit = {
    val factory = new UserFactory

    println(s"Типы в фабрике: ${factory.getTypeNameList.mkString(", ")}\n")

    runTest(factory.getBuilderByName("double").get,
      Seq("3.14", "-1.5", "42", "0.577", "2.718", "-99.9"))

    runTest(factory.getBuilderByName("SparseMatrix").get,
      Seq(
        "2 2 0 0 5",
        "2 2 0 0 1  1 1 2",
        "3 3 0 0 9  1 1 9  2 2 9",
        "2 3 0 1 4  1 2 -4"))

    println("=== Демонстрация сравнения «в шаблоне» (Ordered/Ordering) ===")
    val m1 = new SparseMatrix(2, 2).setElem(0, 0, 1)
    val m2 = new SparseMatrix(2, 2).setElem(0, 0, 5)
    println(s"m1 < m2 (по норме Фробениуса): ${m1 < m2}")
    val ms = List(m2, m1)
    println("функциональная сортировка по Ordering: " +
      MergeSort.functionalOrd(ms).map(_.frobeniusNorm).mkString(", "))
    println("лексикографическая сортировка: " +
      MergeSort.functionalOrd(ms)(using SparseMatrix.LexicographicOrdering).map(_.toString).mkString("; "))
  }
}
