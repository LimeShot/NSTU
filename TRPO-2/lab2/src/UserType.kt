import java.io.InputStreamReader

/** Интерфейс хранимого типа данных — порт Java-интерфейса UserType.
 *  Java-интерфейс Comparator заменён функциональным типом Kotlin.
 *  Метод format возвращает строку, разбираемую parseValue (для сериализации).
 */
interface UserType {
    fun typeName(): String                       // имя типа
    fun create(): Any                            // создаёт объект по умолчанию
    fun cloneOf(obj: Any): Any                   // клонирует переданный объект
    fun readValue(input: InputStreamReader): Any // создаёт и читает объект из потока
    fun parseValue(ss: String): Any              // создаёт и парсит объект из строки
    fun format(obj: Any): String                 // строка, пригодная для parseValue
    val comparator: (Any, Any) -> Int            // функция сравнения
}
