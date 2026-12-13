import java.io.BufferedReader
import java.io.IOException
import java.io.InputStreamReader

/** Обёртка хранимого типа «вещественное число» — порт Java-класса DoubleType. */
class DoubleType : UserType {

    override fun typeName() = "double"

    override fun create(): Any = 0.0

    override fun cloneOf(obj: Any): Any =
        obj as? Double ?: throw IllegalArgumentException("Object is not Double")

    override fun readValue(input: InputStreamReader): Any {
        val line = BufferedReader(input).readLine() ?: throw IOException("End of stream")
        return parseValue(line)
    }

    override fun parseValue(ss: String): Any {
        val trimmed = ss.trim()
        require(trimmed.isNotEmpty()) { "Expected a double value, got empty string" }
        return trimmed.toDoubleOrNull()
            ?: throw IllegalArgumentException("Invalid double value: $ss")
    }

    override fun format(obj: Any): String = obj.toString()

    override val comparator: (Any, Any) -> Int =
        { o1, o2 -> (o1 as Double).compareTo(o2 as Double) }
}
