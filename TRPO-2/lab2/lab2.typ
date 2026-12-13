#import "../template.typ": lab-report, fig

#show: lab-report.with(
  number: 2,
  title: "Kotlin. Разработка класса структуры данных",
)

= Цель работы

Целью лабораторной работы является портирование разработанного в лабораторной работе №1 программного кода на язык Kotlin и изучение особенностей реализации структур данных средствами этого языка.

= Исходные данные

Портируется код лабораторной работы №1, содержащий следующие компоненты.

- Класс `HashTable` — структура данных «вектор, содержащий заголовки списков» (хэш-таблица), вариант 11.
- Интерфейс хранимого типа `UserType` и его реализации `DoubleType` и `SparseMatrixType` (разреженная матрица, вариант 9).
- Фабрику типов `UserFactory`.
- Сортировку слиянием `MergeSort` в функциональном и императивном стиле.
- Сериализацию в текстовый и двоичный файлы.

= Интерфейс хранимого типа

В Kotlin интерфейс может содержать не только методы, но и абстрактные свойства. Функция сравнения объявлена свойством `comparator` функционального типа `(Any, Any) -> Int` — отдельный интерфейс `Comparator`, как в Java, не нужен.

```kotlin
interface UserType {
    fun typeName(): String                       // имя типа
    fun create(): Any                            // создаёт объект по умолчанию
    fun cloneOf(obj: Any): Any                   // клонирует переданный объект
    fun readValue(input: InputStreamReader): Any // создаёт и читает из потока
    fun parseValue(ss: String): Any              // создаёт и парсит из строки
    fun format(obj: Any): String                 // строка, пригодная для parseValue
    val comparator: (Any, Any) -> Int            // функция сравнения
}
```

Тип `Any` — корень иерархии типов Kotlin, аналог `Object`. Существенное отличие от Java состоит в том, что `Any` не допускает значения `null`; для допускающих `null` ссылок используется отдельный тип `Any?`. Это позволило выразить контракт хранения «в таблице нет null-элементов» прямо в сигнатурах.

= Класс структуры данных

== Объявление класса и узла

Параметры первичного конструктора объявляются в заголовке класса и могут иметь значения по умолчанию, поэтому два Java-конструктора (с количеством корзин и без) сворачиваются в один.

```kotlin
class HashTable(val bucketCount: Int = 10, val userType: UserType) {

    private class Node(val value: Any) {
        var next: Node? = null
    }

    private val heads = arrayOfNulls<Node>(bucketCount)

    var size = 0
        private set
    ...
}
```

Поле `next` имеет тип `Node?` — компилятор Kotlin требует явно указать, что ссылка может быть пустой, и далее статически проверяет все обращения к ней. Размер таблицы оформлен свойством с приватным сеттером — читать `size` может кто угодно, изменять только сам класс. В Java для этого понадобились бы приватное поле и геттер.

== Null-безопасность при обходе цепочек

Операции по логическому номеру портированы с сохранением структуры циклов. Проверки `current != null` из Java превратились в условия цикла, после которых компилятор выполняет «умное приведение» (smart cast) типа `Node?` к `Node`.

```kotlin
fun get(index: Int): Any {
    checkIndex(index, size - 1)
    var i = 0
    for (b in 0 until bucketCount) {
        var cur = heads[b]
        while (cur != null) {
            if (i++ == index) return cur.value
            cur = cur.next
        }
    }
    throw IllegalStateException("Unexpected error")
}
```

== Итераторы

Итератор `forEach` принимает лямбду — Java-интерфейс `Callback` с методом `toDo` стал параметром функционального типа `(Any) -> Unit`.

```kotlin
fun forEach(action: (Any) -> Unit) {
    for (b in 0 until bucketCount) {
        var cur = heads[b]
        while (cur != null) {
            action(cur.value)
            cur = cur.next
        }
    }
}

fun firstThat(predicate: (Any) -> Boolean): Any? {
    var result: Any? = null
    forEach { if (result == null && predicate(it)) result = it }
    return result
}
```

Если лямбда — последний аргумент, она выносится за скобки вызова, а её единственный параметр доступен под именем `it`, поэтому вызов выглядит как `table.forEach { println(it) }`. На итераторе построен и метод `getAllObjects`, собирающий элементы в список для отображения.

```kotlin
fun getAllObjects(): List<Any> {
    val list = mutableListOf<Any>()
    forEach { list.add(it) }
    return list
}
```

= Сортировка слиянием

Функциональная версия использует рекурсивное разделение и рекурсивное слияние неизменяемых списков `List<T>`, императивная — циклическое (bottom-up) слияние массива с однократным проходом `singleMergePass`, оба варианта с трудоёмкостью $T = N log_2 N$.

```kotlin
fun <T> functional(list: List<T>, cmp: (T, T) -> Int): List<T> {
    if (list.size <= 1) return list
    val mid = list.size / 2
    return merge(
        functional(list.subList(0, mid), cmp),
        functional(list.subList(mid, list.size), cmp),
        cmp
    )
}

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
```

Разделение списка выполняется рекурсивно методом `subList` без копирования, слияние — простым проходом с двумя индексами. Императивная версия практически дословно повторяет Scala-код с циклами `while` и обменом ролей массива и буфера.

```kotlin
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
```

Операция сравнения задаётся двумя способами — внешней функцией `cmp` либо «в шаблоне» через ограничение обобщённого типа `T : Comparable<T>`.

```kotlin
fun <T : Comparable<T>> functional(list: List<T>): List<T> =
    functional(list) { a, b -> a.compareTo(b) }
```

= Хранимые типы

== Класс разреженной матрицы

Элемент матрицы объявлен data-классом — компилятор генерирует `equals`, `hashCode`, `toString` и метод копирования `copy`, который заменил ручное клонирование элементов.

```kotlin
class SparseMatrix(var n: Int = 0, var m: Int = 0) : Comparable<SparseMatrix> {

    data class Elem(val x: Int, val y: Int, var v: Double)

    val elems = mutableListOf<Elem>()

    /** Норма Фробениуса — критерий сравнения матриц. */
    val frobeniusNorm: Double
        get() = sqrt(elems.sumOf { it.v * it.v })

    /** Переопределённая операция сравнения «в шаблоне». */
    override fun compareTo(other: SparseMatrix): Int =
        frobeniusNorm.compareTo(other.frobeniusNorm)
    ...
}
```

Реализация `Comparable` даёт перегруженные операторы сравнения — выражение `m1 < m2` компилируется в `m1.compareTo(m2) < 0`. Поиск и модификация элементов выполняются функциями-расширениями стандартной библиотеки.

```kotlin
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
```

Проверка попадания индекса в диапазон записывается оператором `in` по диапазону `0 until n`. Лексикографический порядок задан отдельным компаратором `LEXICOGRAPHIC` в объекте-компаньоне — сравниваются размерности, затем последовательности элементов покомпонентно.

== Обёртки типов

В `DoubleType` разбор строки использует `toDoubleOrNull` и оператор «элвис» `?:` — значение по умолчанию для null-случая заменяет перехват `NumberFormatException`.

```kotlin
override fun parseValue(ss: String): Any {
    val trimmed = ss.trim()
    require(trimmed.isNotEmpty()) { "Expected a double value, got empty string" }
    return trimmed.toDoubleOrNull()
        ?: throw IllegalArgumentException("Invalid double value: $ss")
}
```

Безопасное приведение `as?` возвращает `null` вместо исключения, что сокращает проверки типа в `cloneOf`.

```kotlin
override fun cloneOf(obj: Any): Any =
    obj as? Double ?: throw IllegalArgumentException("Object is not Double")
```

= Сериализация и работа с файлами

Java-конструкция try-with-resources заменяется функцией-расширением `use`, закрывающей поток при любом исходе. Статические методы загрузки помещены в `companion object` — объект-компаньон, единственный носитель «статических» членов в Kotlin.

```kotlin
fun saveToBin(filePath: String) =
    DataOutputStream(FileOutputStream(filePath)).use { dos ->
        dos.writeInt(size)
        forEach { dos.writeUTF(userType.format(it)) }
    }

companion object {
    fun loadFromBin(filePath: String, bucketCount: Int,
                    userType: UserType): HashTable {
        val table = HashTable(bucketCount, userType)
        DataInputStream(FileInputStream(filePath)).use { dis ->
            repeat(dis.readInt()) {
                table.addToEnd(userType.parseValue(dis.readUTF()))
            }
        }
        return table
    }
}
```

= Результаты тестирования

Функция `main` выполняет одинаковый набор операций для обоих типов из фабрики. Фрагмент вывода для типа `double` приведён ниже.

```
=== Тип данных: double ===
-- Добавление в конец --
корзина 0: 3.14
корзина 1: 0.577 -> -99.9
корзина 2: -1.5 -> 2.718
корзина 3: 42.0
корзина 4: (пусто)
-- Получение по индексу: get(0) = 3.14, get(5) = 42.0
-- Сортировка (функциональная, компаратор типа) --
[-99.9, -1.5, 0.577, 2.718, 3.14, 42.0]
-- Сортировка (императивная, внешняя функция сравнения, по убыванию) --
[42.0, 3.14, 2.718, 0.577, -1.5, -99.9]
-- Состояние корзин после сортировки (балансировка) --
корзина 0: -99.9 -> -1.5
корзина 1: 0.577 -> 2.718
корзина 2: 3.14 -> 42.0
корзина 3: (пусто)
корзина 4: (пусто)
-- Сериализация: текстовый и двоичный файлы --
загружено из текста: 6 элементов, из bin: 6 элементов
```

Для матриц сортировка по компаратору типа упорядочивает таблицу по норме Фробениуса, демонстрируются операторы сравнения `m1 < m2` и лексикографический порядок.

= Выводы

Код лабораторной работы №1 портирован на Kotlin в полном объёме — структура данных, обёртки хранимых типов, фабрика, сортировка слиянием в двух стилях и сериализация. При портировании проявились следующие особенности языка.

- Null-безопасность встроена в систему типов; ссылки `Node?` требуют явных проверок, после которых работает умное приведение типов.
- Первичный конструктор с параметрами по умолчанию заменяет перегруженные конструкторы Java.
- Интерфейсы обратного вызова заменяются функциональными типами, лямбда выносится за скобки вызова.
- Data-классы автоматически дают `equals`, `hashCode` и `copy`.
- Реализация `Comparable` подключает перегруженные операторы сравнения.
- `companion object` заменяет `static`, функция `use` — try-with-resources, `require` — ручные проверки аргументов.

= Приложение. Текст программы

== UserType.kt
#raw(read("src/UserType.kt"), lang: "kotlin", block: true)

== HashTable.kt
#raw(read("src/HashTable.kt"), lang: "kotlin", block: true)

== MergeSort.kt
#raw(read("src/MergeSort.kt"), lang: "kotlin", block: true)

== SparseMatrix.kt
#raw(read("src/SparseMatrix.kt"), lang: "kotlin", block: true)

== SparseMatrixType.kt
#raw(read("src/SparseMatrixType.kt"), lang: "kotlin", block: true)

== DoubleType.kt
#raw(read("src/DoubleType.kt"), lang: "kotlin", block: true)

== UserFactory.kt
#raw(read("src/UserFactory.kt"), lang: "kotlin", block: true)

== Main.kt
#raw(read("src/Main.kt"), lang: "kotlin", block: true)
