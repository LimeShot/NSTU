import java.io.BufferedReader
import java.io.DataInputStream
import java.io.DataOutputStream
import java.io.FileInputStream
import java.io.FileOutputStream
import java.io.FileReader
import java.io.PrintWriter
import kotlin.math.ceil

/** Структура данных «вектор, содержащий заголовки списков» (хэш-таблица),
 *  вариант 11 — порт Java-класса HashTable.
 *
 *  Экземпляр хранит объекты одного типа, описанного обёрткой UserType.
 *  Логический номер элемента — порядковый номер при обходе корзин.
 */
class HashTable(val bucketCount: Int = 10, val userType: UserType) {

    private class Node(val value: Any) {
        var next: Node? = null
    }

    private val heads = arrayOfNulls<Node>(bucketCount)

    var size = 0
        private set

    private fun hash(value: Any): Int {
        val h = value.hashCode()
        return (if (h < 0) -h else h) % bucketCount
    }

    /** Добавление в конец цепочки своей корзины. */
    fun addToEnd(value: Any) = appendToBucket(hash(value), value)

    private fun appendToBucket(b: Int, value: Any) {
        val newNode = Node(value)
        val head = heads[b]
        if (head == null) heads[b] = newNode
        else {
            var cur = head
            while (cur!!.next != null) cur = cur.next
            cur.next = newNode
        }
        size++
    }

    /** Получение по логическому номеру. */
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

    /** Вставка по логическому номеру. */
    fun insert(value: Any, index: Int) {
        checkIndex(index, size)
        if (index == size) { addToEnd(value); return }
        var i = 0
        for (b in 0 until bucketCount) {
            var prev: Node? = null
            var cur = heads[b]
            while (cur != null) {
                if (i == index) {
                    val newNode = Node(value)
                    if (prev == null) { newNode.next = heads[b]; heads[b] = newNode }
                    else { newNode.next = cur; prev.next = newNode }
                    size++
                    return
                }
                prev = cur; cur = cur.next; i++
            }
        }
    }

    /** Удаление по логическому номеру. */
    fun delete(index: Int) {
        checkIndex(index, size - 1)
        var i = 0
        for (b in 0 until bucketCount) {
            var prev: Node? = null
            var cur = heads[b]
            while (cur != null) {
                if (i == index) {
                    if (prev == null) heads[b] = cur.next
                    else prev.next = cur.next
                    size--
                    return
                }
                prev = cur; cur = cur.next; i++
            }
        }
    }

    private fun checkIndex(index: Int, max: Int) {
        if (index < 0 || index > max)
            throw IndexOutOfBoundsException("Index out of bounds: $index")
    }

    /** Итератор forEach: формальный параметр — лямбда. */
    fun forEach(action: (Any) -> Unit) {
        for (b in 0 until bucketCount) {
            var cur = heads[b]
            while (cur != null) {
                action(cur.value)
                cur = cur.next
            }
        }
    }

    /** Итератор firstThat: первый элемент, на котором сработал предикат. */
    fun firstThat(predicate: (Any) -> Boolean): Any? {
        var result: Any? = null
        forEach { if (result == null && predicate(it)) result = it }
        return result
    }

    fun getAllObjects(): List<Any> {
        val list = mutableListOf<Any>()
        forEach { list.add(it) }
        return list
    }

    /** Сортировка, T = N*log2(N). Возвращает новую сбалансированную таблицу,
     *  обход которой даёт элементы в порядке сортировки. */
    fun sort(cmp: (Any, Any) -> Int = userType.comparator,
             imperative: Boolean = false): HashTable {
        val sorted: List<Any> =
            if (imperative) {
                val arr = getAllObjects().toTypedArray()
                MergeSort.imperative(arr, cmp)
                arr.toList()
            } else
                MergeSort.functional(getAllObjects(), cmp)
        return buildBalanced(sorted, bucketCount, userType)
    }

    /** Сериализация в текстовый файл. */
    fun saveToText(filePath: String) =
        PrintWriter(filePath).use { writer ->
            forEach { writer.println(userType.format(it)) }
        }

    /** Сериализация в собственный двоичный формат. */
    fun saveToBin(filePath: String) =
        DataOutputStream(FileOutputStream(filePath)).use { dos ->
            dos.writeInt(size)
            forEach { dos.writeUTF(userType.format(it)) }
        }

    /** Текстовое представление состояния корзин. */
    fun bucketStructure(): String {
        val sb = StringBuilder()
        for (b in 0 until bucketCount) {
            sb.append("корзина $b: ")
            var cur = heads[b]
            if (cur == null) sb.append("(пусто)")
            while (cur != null) {
                sb.append(cur.value)
                if (cur.next != null) sb.append(" -> ")
                cur = cur.next
            }
            if (b < bucketCount - 1) sb.append("\n")
        }
        return sb.toString()
    }

    companion object {

        /** Балансировка: новая таблица с цепочками равной длины,
         *  обход которой сохраняет порядок последовательности seq. */
        fun buildBalanced(seq: List<Any>, bucketCount: Int, userType: UserType): HashTable {
            val table = HashTable(bucketCount, userType)
            val perBucket = maxOf(1, ceil(seq.size.toDouble() / bucketCount).toInt())
            seq.forEachIndexed { i, v ->
                table.appendToBucket(minOf(i / perBucket, bucketCount - 1), v)
            }
            return table
        }

        /** Загрузка из текстового файла. */
        fun loadFromText(filePath: String, bucketCount: Int, userType: UserType): HashTable {
            val table = HashTable(bucketCount, userType)
            BufferedReader(FileReader(filePath)).use { reader ->
                reader.lineSequence()
                    .filter { it.isNotBlank() }
                    .forEach { table.addToEnd(userType.parseValue(it)) }
            }
            return table
        }

        /** Загрузка из двоичного файла. */
        fun loadFromBin(filePath: String, bucketCount: Int, userType: UserType): HashTable {
            val table = HashTable(bucketCount, userType)
            DataInputStream(FileInputStream(filePath)).use { dis ->
                repeat(dis.readInt()) {
                    table.addToEnd(userType.parseValue(dis.readUTF()))
                }
            }
            return table
        }
    }
}
