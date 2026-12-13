/** Фабрика хранимых типов — порт Java-класса UserFactory.
 *  Для добавления нового типа достаточно создать класс, реализующий UserType,
 *  и добавить его экземпляр в список types.
 */
class UserFactory {
    private val types: List<UserType> = listOf(DoubleType(), SparseMatrixType())

    fun getTypeNameList(): List<String> = types.map { it.typeName() }

    fun getBuilderByName(name: String): UserType? =
        types.find { it.typeName() == name }
}
