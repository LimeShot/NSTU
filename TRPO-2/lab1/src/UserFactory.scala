/** Фабрика хранимых типов — порт Java-класса UserFactory.
 *  Для добавления нового типа достаточно создать класс, реализующий UserType,
 *  и добавить его экземпляр в список types.
 */
class UserFactory {
  private val types: List[UserType] = List(new DoubleType, new SparseMatrixType)

  def getTypeNameList: List[String] = types.map(_.typeName)

  def getBuilderByName(name: String): Option[UserType] =
    types.find(_.typeName == name)
}
