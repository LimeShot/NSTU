#import "../template.typ": lab-report, fig

#show: lab-report.with(
  number: 1,
  title: "Scala. Разработка класса структуры данных",
)

= Цель работы

+ Портировать разработанный в Java класс структуры данных на язык Scala.
+ Реализовать алгоритмы сортировки слиянием в функциональном и императивном стиле, включая рекурсивное разделение, рекурсивное слияние, циклическое слияние, однократное слияние и лексикографическую сортировку.
+ Реализовать два способа задания операции сравнения — переопределённую операцию сравнения в шаблоне и внешнюю функцию сравнения как параметр метода сортировки.
+ Разработать оконное приложение для работы со структурой данных.
+ Реализовать сохранение и загрузку данных в текстовый и двоичный файлы.

= Исходные данные

Исходный код был реализован на языке Java в рамках ТРПО-1 и содержал следующие компоненты.

- Класс `HashTable` — структура данных «вектор, содержащий заголовки списков» (хэш-таблица), вариант 11. Таблица состоит из массива корзин, каждая корзина — односвязный список узлов. Логический номер элемента определяется порядком обхода корзин.
- Интерфейс хранимого типа `UserType` с методами `typeName`, `create`, `clone`, `readValue`, `parseValue`, `getTypeComparator`.
- Обёртки хранимых типов `DoubleType` (вещественное число) и `SparseMatrixType` (разреженная матрица, вариант 9). Класс `SparseMatrix` представляет ненулевые коэффициенты вектором элементов с полями $x, y, v$ и поддерживает сложение, умножение, транспонирование и сериализацию.
- Фабрику `UserFactory`, возвращающую список имён типов и объект-прототип по имени.
- Оконное приложение на Swing.

= Портирование на Scala

== Интерфейс хранимого типа

В Scala интерфейс Java становится трейтом. Java-интерфейс `Comparator` при портировании заменён функциональным типом `(AnyRef, AnyRef) => Int` — в Scala функции являются объектами первого класса, и отдельный интерфейс обратного вызова не нужен. Трейт дополнен методом `format`, который возвращает строковое представление объекта, пригодное для обратного разбора методом `parseValue`. Этот метод используется при сериализации таблицы.

```scala
trait UserType {
  def typeName: String                          // имя типа
  def create(): AnyRef                          // создаёт объект по умолчанию
  def cloneOf(obj: AnyRef): AnyRef              // клонирует переданный объект
  def readValue(in: InputStreamReader): AnyRef  // создаёт и читает объект из потока
  def parseValue(ss: String): AnyRef            // создаёт и парсит объект из строки
  def format(obj: AnyRef): String               // строка, пригодная для parseValue
  def comparator: (AnyRef, AnyRef) => Int       // функция сравнения
}
```

Метод `clone` переименован в `cloneOf`, поскольку `clone` уже определён в `java.lang.Object` с другой сигнатурой.

== Класс структуры данных

Внутренний класс узла объявлен приватным внутри `HashTable`, как и в Java. Поле `next` инициализируется значением `null`, что допустимо, так как структура узлов намеренно сохранена мутабельной — это прямой порт императивного кода.

```scala
class HashTable(val bucketCount: Int, val userType: UserType) {
  def this(userType: UserType) = this(10, userType)

  private class Node(val value: AnyRef) {
    var next: Node = null
  }

  private val heads = new Array[Node](bucketCount)
  private var count = 0
  ...
}
```

Дополнительный конструктор Java (`public HashTable(UserType userType)`) превратился во вспомогательный конструктор `def this(userType: UserType)`. Операции добавления в конец, получения, вставки и удаления по логическому номеру портированы практически дословно с заменой циклов `for(;;)` на `while` и `for (b <- 0 until bucketCount)`.

== Итератор forEach

В Java итератор принимал ссылку на интерфейсный объект обратного вызова.

```java
public interface Callback { void toDo(Object v); }
public void forEach(Callback callback) { ... }
```

В Scala, согласно заданию, формальным параметром является функция.

```scala
/** Итератор forEach: формальный параметр — функция. */
def forEach(f: AnyRef => Unit): Unit =
  for (b <- 0 until bucketCount) {
    var cur = heads(b)
    while (cur != null) { f(cur.value); cur = cur.next }
  }

/** Итератор firstThat: первый элемент, на котором сработал предикат. */
def firstThat(p: AnyRef => Boolean): Option[AnyRef] = {
  var result: Option[AnyRef] = None
  forEach(v => if (result.isEmpty && p(v)) result = Some(v))
  result
}
```

Вызов итератора при этом сокращается до передачи лямбды `table.forEach(v => println(v))`. Метод `firstThat` возвращает `Option[AnyRef]` вместо `null` — идиоматичная для Scala замена проверок на `null`.

== Хранимые типы

Обёртка `DoubleType` портирована без изменений логики. В обёртке `SparseMatrixType` компаратор делегирует сравнение самому классу матрицы.

```scala
override def comparator: (AnyRef, AnyRef) => Int =
  (o1, o2) => o1.asInstanceOf[SparseMatrix].compare(o2.asInstanceOf[SparseMatrix])
```

Класс `SparseMatrix` при портировании получил ряд особенностей Scala. Элемент матрицы стал case-классом, проверки размерностей выполняются через `require`, а вектор элементов хранится в `ArrayBuffer` вместо `ArrayList`.

```scala
class SparseMatrix(var n: Int, var m: Int) extends Ordered[SparseMatrix] {
  val elems: ArrayBuffer[SparseMatrix.Elem] = ArrayBuffer.empty
  ...
  /** Норма Фробениуса — критерий сравнения матриц. */
  def frobeniusNorm: Double = math.sqrt(elems.map(e => e.v * e.v).sum)

  /** Переопределённая операция сравнения «в шаблоне». */
  override def compare(that: SparseMatrix): Int =
    java.lang.Double.compare(this.frobeniusNorm, that.frobeniusNorm)
}

object SparseMatrix {
  case class Elem(x: Int, y: Int, var v: Double)
  ...
}
```

Статические методы Java (`loadFromTxt`, `loadFromBin`) перенесены в объект-компаньон `object SparseMatrix` — в Scala отсутствует ключевое слово `static`.

== Фабрика типов

Фабрика возвращает `Option[UserType]` вместо `null` при отсутствии типа. Для добавления нового типа достаточно реализовать `UserType` и добавить экземпляр в список `types`; других изменений в коде не требуется.

```scala
class UserFactory {
  private val types: List[UserType] = List(new DoubleType, new SparseMatrixType)

  def getTypeNameList: List[String] = types.map(_.typeName)

  def getBuilderByName(name: String): Option[UserType] =
    types.find(_.typeName == name)
}
```

= Алгоритмы сортировки

Сортировка реализована методом слияния с трудоёмкостью $T = N log_2 N$ в двух стилях.

== Функциональный стиль

Функциональная версия работает на неизменяемых списках `List[T]`. Список рекурсивно делится пополам (`splitAt`), затем упорядоченные половины рекурсивно сливаются. Изменяемое состояние не используется.

```scala
/** Рекурсивное разделение: список делится пополам до тривиальных. */
def functional[T](list: List[T])(less: (T, T) => Boolean): List[T] =
  if (list.length <= 1) list
  else {
    val (left, right) = list.splitAt(list.length / 2)
    merge(functional(left)(less), functional(right)(less), Nil)(less)
  }

/** Рекурсивное слияние двух упорядоченных списков (хвостовая рекурсия). */
@tailrec
private def merge[T](a: List[T], b: List[T], acc: List[T])
                    (less: (T, T) => Boolean): List[T] =
  (a, b) match {
    case (Nil, _) => acc.reverse ::: b
    case (_, Nil) => acc.reverse ::: a
    case (x :: xs, y :: ys) =>
      if (less(y, x)) merge(a, ys, y :: acc)(less)
      else merge(xs, b, x :: acc)(less)
  }
```

Слияние оформлено с аккумулятором и аннотацией `@tailrec` — компилятор гарантирует, что рекурсия преобразуется в цикл и не переполнит стек. Разбор списков выполняется сопоставлением с образцом по конструкторам `Nil` и `::`.

== Императивный стиль

Императивная версия сортирует массив на месте. Однократное слияние выполняет один проход по массиву, сливая соседние упорядоченные блоки ширины `width` в буфер.

```scala
/** Однократное слияние: один проход, слияние соседних блоков длины width. */
def singleMergePass[T](src: Array[T], dst: Array[T], width: Int,
                       cmp: (T, T) => Int): Unit = {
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
```

Циклическое (bottom-up) слияние удваивает ширину блока на каждом шаге, а исходный массив и буфер меняются ролями, что исключает лишнее копирование.

```scala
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
```

Контекстная граница `T: ClassTag` нужна для создания массива обобщённого типа `new Array[T]` — информация о типе при стирании сохраняется в неявном параметре.

== Способы задания операции сравнения

Внешняя функция сравнения передаётся параметром метода (`less` и `cmp` в листингах выше). Сравнение «в шаблоне» реализовано двумя механизмами Scala. Класс `SparseMatrix` наследует `Ordered[SparseMatrix]` и переопределяет `compare`, что даёт операции `<`, `>`, `<=`. Перегрузки сортировок принимают неявный `Ordering[T]`.

```scala
def functionalOrd[T](list: List[T])(using ord: Ordering[T]): List[T] =
  functional(list)(ord.lt)

def imperativeOrd[T: ClassTag](arr: Array[T])(using ord: Ordering[T]): Unit =
  imperative(arr, ord.compare)
```

Лексикографический порядок матриц задан отдельным значением `Ordering` в объекте-компаньоне — сравниваются размерности, затем последовательности элементов покомпонентно.

```scala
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
```

== Сортировка таблицы и балансировка

Метод `sort` собирает элементы таблицы, сортирует их выбранным способом и строит новую сбалансированную таблицу — цепочки корзин получают равную длину, а обход новой таблицы даёт элементы в порядке сортировки.

```scala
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

def buildBalanced(seq: Seq[AnyRef], bucketCount: Int,
                  userType: UserType): HashTable = {
  val table = new HashTable(bucketCount, userType)
  val perBucket = math.max(1, math.ceil(seq.size.toDouble / bucketCount).toInt)
  for ((v, i) <- seq.zipWithIndex)
    table.appendToBucket(math.min(i / perBucket, bucketCount - 1), v)
  table
}
```

В исходной Java-версии отсортированные элементы повторно добавлялись по хэшу, из-за чего порядок обхода новой таблицы не совпадал с порядком сортировки. При портировании это исправлено — элементы раскладываются по корзинам последовательными блоками равной длины.

= Сериализация

Таблица сохраняется в текстовый файл по одной строке `format`-представления на элемент и в собственный двоичный формат — количество элементов `writeInt`, затем строки `writeUTF`. Загрузка восстанавливает объекты методом `parseValue` выбранного типа.

```scala
def saveToText(filePath: String): Unit = {
  val writer = new PrintWriter(filePath)
  try forEach(v => writer.println(userType.format(v)))
  finally writer.close()
}

def loadFromBin(filePath: String, bucketCount: Int,
                userType: UserType): HashTable = {
  val table = new HashTable(bucketCount, userType)
  val dis = new DataInputStream(new FileInputStream(filePath))
  try {
    val n = dis.readInt()
    for (_ <- 0 until n) table.addToEnd(userType.parseValue(dis.readUTF()))
  } finally dis.close()
  table
}
```

= Оконное приложение

Разметка генерируется «вручную» из Scala-кода Java-классами `javax.swing` — третий вариант реализации по заданию. Окно содержит выпадающий список типов данных, построенный по списку имён из фабрики, поля ввода значения и индекса, кнопки операций (добавление, вставка, получение и удаление по индексу, три варианта сортировки), кнопки сохранения и загрузки, а также два представления состояния — список элементов в логическом порядке и структуру корзин.

Передача обработчиков событий выполняется лямбдами Scala напрямую в Java-метод `addActionListener`, поскольку `ActionListener` — функциональный интерфейс.

```scala
def button(text: String, action: () => Unit): Unit = {
  val b = new JButton(text)
  b.addActionListener(_ => guard(action))
  buttonsRow.add(b)
}

button("Добавить", () => table.addToEnd(currentType.parseValue(inputField.getText)))
button("Сортировка (функц.)", () => table = table.sort())
button("Сортировка (имп.)", () => table = table.sort(imperative = true))
```

Действие кнопки передаётся функцией без аргументов `() => Unit` и вычисляется при нажатии, а обёртка `guard` единообразно перехватывает исключения операций и показывает диалог с сообщением об ошибке.

#fig(image("screenshot_lab1.png", width: 95%), [Главное окно приложения])

= Результаты тестирования

Метод `main` демонстрирует один и тот же набор операций с разными типами из фабрики. Фрагмент вывода для типа `double` приведён ниже.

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

Аналогичный набор операций выполняется для типа `SparseMatrix`, где сортировка ведётся по норме Фробениуса, а также демонстрируются операции сравнения `m1 < m2` через `Ordered` и лексикографическая сортировка через отдельный `Ordering`.

= Выводы

В ходе работы Java-код структуры данных «хэш-таблица» с хранимыми типами `double` и `SparseMatrix` портирован на Scala. Реализованы сортировки слиянием в функциональном стиле (рекурсивное разделение и рекурсивное хвостовое слияние неизменяемых списков) и в императивном стиле (циклическое слияние с однократным проходом по массиву), а также лексикографическая сортировка матриц. Операция сравнения задаётся как внешней функцией-параметром, так и переопределением в шаблоне через `Ordered`/`Ordering`. Разработано оконное приложение на классах `javax.swing`, вызываемых из Scala.

При портировании проявились следующие особенности языка.

- Интерфейсы обратного вызова Java заменяются функциональными типами, лямбды передаются напрямую.
- Вместо `static` используются объекты-компаньоны.
- `Option` заменяет `null` в возвращаемых значениях.
- Сопоставление с образцом и хвостовая рекурсия делают функциональную сортировку компактной и безопасной по стеку.
- Контекстные границы (`ClassTag`, `Ordering`) решают проблему стирания типов при работе с обобщёнными массивами.

= Приложение. Текст программы

== UserType.scala
#raw(read("src/UserType.scala"), lang: "scala", block: true)

== HashTable.scala
#raw(read("src/HashTable.scala"), lang: "scala", block: true)

== MergeSort.scala
#raw(read("src/MergeSort.scala"), lang: "scala", block: true)

== SparseMatrix.scala
#raw(read("src/SparseMatrix.scala"), lang: "scala", block: true)

== SparseMatrixType.scala
#raw(read("src/SparseMatrixType.scala"), lang: "scala", block: true)

== DoubleType.scala
#raw(read("src/DoubleType.scala"), lang: "scala", block: true)

== UserFactory.scala
#raw(read("src/UserFactory.scala"), lang: "scala", block: true)

== MainWindow.scala
#raw(read("src/MainWindow.scala"), lang: "scala", block: true)

== Main.scala
#raw(read("src/Main.scala"), lang: "scala", block: true)
