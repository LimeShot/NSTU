import java.io.InputStreamReader

/** Интерфейс хранимого типа данных — порт Java-интерфейса UserType.
 *  Дополнен методом format: строковое представление, разбираемое parseValue
 *  (нужен для сериализации структуры данных в текстовый и двоичный файл).
 */
trait UserType {
  def typeName: String                          // имя типа
  def create(): AnyRef                          // создаёт объект по умолчанию
  def cloneOf(obj: AnyRef): AnyRef              // клонирует переданный объект
  def readValue(in: InputStreamReader): AnyRef  // создаёт и читает объект из потока
  def parseValue(ss: String): AnyRef            // создаёт и парсит объект из строки
  def format(obj: AnyRef): String               // строка, пригодная для parseValue
  def comparator: (AnyRef, AnyRef) => Int       // функция сравнения (вместо Java-интерфейса Comparator)
}
