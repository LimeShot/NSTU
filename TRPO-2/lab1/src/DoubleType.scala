import java.io.{BufferedReader, InputStreamReader, IOException}

/** Обёртка хранимого типа «вещественное число» — порт Java-класса DoubleType. */
class DoubleType extends UserType {

  override def typeName: String = "double"

  override def create(): AnyRef = java.lang.Double.valueOf(0.0)

  override def cloneOf(obj: AnyRef): AnyRef = obj match {
    case d: java.lang.Double => java.lang.Double.valueOf(d.doubleValue())
    case _ => throw new IllegalArgumentException("Object is not Double")
  }

  override def readValue(in: InputStreamReader): AnyRef = {
    val line = new BufferedReader(in).readLine()
    if (line == null) throw new IOException("End of stream")
    parseValue(line)
  }

  override def parseValue(ss: String): AnyRef = {
    val trimmed = ss.trim
    require(trimmed.nonEmpty, "Expected a double value, got empty string")
    try java.lang.Double.valueOf(trimmed)
    catch { case _: NumberFormatException =>
      throw new IllegalArgumentException(s"Invalid double value: $ss")
    }
  }

  override def format(obj: AnyRef): String = obj.toString

  override def comparator: (AnyRef, AnyRef) => Int =
    (o1, o2) => java.lang.Double.compare(
      o1.asInstanceOf[java.lang.Double], o2.asInstanceOf[java.lang.Double])
}
