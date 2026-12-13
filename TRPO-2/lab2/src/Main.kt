/** Консольная демонстрация: один и тот же набор операций над структурой
 *  данных с разными хранимыми типами, полученными из фабрики.
 */
fun runTest(userType: UserType, values: List<String>) {
    println("=== Тип данных: ${userType.typeName()} ===")
    val table = HashTable(5, userType)

    println("-- Добавление в конец --")
    values.forEach { table.addToEnd(userType.parseValue(it)) }
    println(table.bucketStructure())

    println("-- Получение по индексу: get(0) = ${table.get(0)}, get(${table.size - 1}) = ${table.get(table.size - 1)}")

    println("-- Вставка по индексу 1 --")
    table.insert(userType.cloneOf(table.get(0)), 1)
    println(table.getAllObjects())

    println("-- Удаление по индексу 1 --")
    table.delete(1)
    println(table.getAllObjects())

    println("-- Итератор forEach --")
    table.forEach { println("  элемент: $it") }

    println("-- Итератор firstThat (первый меньше нулевого) --")
    val first = table.get(0)
    println("  найдено: ${table.firstThat { userType.comparator(it, first) < 0 }}")

    println("-- Сортировка (функциональная, компаратор типа) --")
    val sortedF = table.sort()
    println(sortedF.getAllObjects())

    println("-- Сортировка (императивная, внешняя функция сравнения, по убыванию) --")
    val sortedI = table.sort({ a, b -> -userType.comparator(a, b) }, imperative = true)
    println(sortedI.getAllObjects())

    println("-- Состояние корзин после сортировки (балансировка) --")
    println(sortedF.bucketStructure())

    println("-- Сериализация: текстовый и двоичный файлы --")
    val base = "table_${userType.typeName()}"
    sortedF.saveToText("$base.txt")
    sortedF.saveToBin("$base.bin")
    val fromTxt = HashTable.loadFromText("$base.txt", 5, userType)
    val fromBin = HashTable.loadFromBin("$base.bin", 5, userType)
    println("загружено из текста: ${fromTxt.size} элементов, из bin: ${fromBin.size} элементов")
    println(fromTxt.getAllObjects())
    println()
}

fun main() {
    val factory = UserFactory()

    println("Типы в фабрике: ${factory.getTypeNameList()}\n")

    runTest(factory.getBuilderByName("double")!!,
        listOf("3.14", "-1.5", "42", "0.577", "2.718", "-99.9"))

    runTest(factory.getBuilderByName("SparseMatrix")!!,
        listOf(
            "2 2 0 0 5",
            "2 2 0 0 1  1 1 2",
            "3 3 0 0 9  1 1 9  2 2 9",
            "2 3 0 1 4  1 2 -4"))

    println("=== Демонстрация сравнения «в шаблоне» (Comparable) ===")
    val m1 = SparseMatrix(2, 2).setElem(0, 0, 1.0)
    val m2 = SparseMatrix(2, 2).setElem(0, 0, 5.0)
    println("m1 < m2 (по норме Фробениуса): ${m1 < m2}")
    println("функциональная сортировка по Comparable: " +
        MergeSort.functional(listOf(m2, m1)).map { it.frobeniusNorm })
    println("лексикографическая сортировка: " +
        MergeSort.functional(listOf(m2, m1)) { a, b -> SparseMatrix.LEXICOGRAPHIC.compare(a, b) })
}
