import java.awt.{BorderLayout, FlowLayout, Font}
import javax.swing._

/** Оконное приложение — «ручная» генерация разметки в Scala
 *  с использованием Java-классов javax.swing.
 */
class MainWindow extends JFrame {
  private val factory = new UserFactory
  private var currentType: UserType = factory.getBuilderByName("double").get
  private var table = new HashTable(5, currentType)

  private val listModel = new DefaultListModel[String]()
  private val objectList = new JList[String](listModel)
  private val bucketArea = new JTextArea(8, 60)
  private val inputField = new JTextField(40)
  private val indexField = new JTextField(6)

  setTitle("Лабораторная работа №1 (Scala). Хэш-таблица")
  setSize(1000, 700)
  setDefaultCloseOperation(WindowConstants.EXIT_ON_CLOSE)
  setLocationRelativeTo(null)
  setLayout(new BorderLayout(10, 10))

  initComponents()
  updateView()

  private def initComponents(): Unit = {
    // выбор типа данных из фабрики
    val topPanel = new JPanel()
    topPanel.add(new JLabel("Тип данных:"))
    val typeCombo = new JComboBox[String]()
    factory.getTypeNameList.foreach(typeCombo.addItem)
    typeCombo.setSelectedItem(currentType.typeName)
    typeCombo.addActionListener(_ => {
      currentType = factory.getBuilderByName(typeCombo.getSelectedItem.toString).get
      table = new HashTable(5, currentType)
      updateView()
    })
    topPanel.add(typeCombo)

    // ввод значения и операции (два ряда, чтобы кнопки не обрезались)
    val fieldsRow = new JPanel(new FlowLayout(FlowLayout.LEFT, 5, 5))
    fieldsRow.add(new JLabel("Значение:"))
    fieldsRow.add(inputField)
    fieldsRow.add(new JLabel("Индекс:"))
    fieldsRow.add(indexField)

    val buttonsRow = new JPanel(new FlowLayout(FlowLayout.LEFT, 5, 5))
    val inputPanel = new JPanel()
    inputPanel.setLayout(new BoxLayout(inputPanel, BoxLayout.Y_AXIS))
    inputPanel.setBorder(BorderFactory.createTitledBorder("Операции"))
    inputPanel.add(fieldsRow)
    inputPanel.add(buttonsRow)

    def button(text: String, action: () => Unit): Unit = {
      val b = new JButton(text)
      b.addActionListener(_ => guard(action))
      buttonsRow.add(b)
    }

    button("Добавить", () => table.addToEnd(currentType.parseValue(inputField.getText)))
    button("Вставить", () => table.insert(currentType.parseValue(inputField.getText), indexField.getText.trim.toInt))
    button("Получить", () => {
      val v = table.get(indexField.getText.trim.toInt)
      JOptionPane.showMessageDialog(this, s"[${indexField.getText.trim}] = $v")
    })
    button("Удалить", () => table.delete(indexField.getText.trim.toInt))
    button("Сортировка (функц.)", () => table = table.sort())
    button("Сортировка (имп.)", () => table = table.sort(imperative = true))
    button("Сортировка (убыв.)", () => table = table.sort((a, b) => -currentType.comparator(a, b)))

    // сохранение и загрузка
    val filePanel = new JPanel(new FlowLayout(FlowLayout.LEFT, 5, 5))
    filePanel.setBorder(BorderFactory.createTitledBorder("Файл"))
    def fileButton(text: String, action: String => Unit): Unit = {
      val b = new JButton(text)
      b.addActionListener(_ => guard(() => {
        val chooser = new JFileChooser(".")
        if (chooser.showDialog(this, text) == JFileChooser.APPROVE_OPTION)
          action(chooser.getSelectedFile.getAbsolutePath)
      }))
      filePanel.add(b)
    }
    fileButton("Сохранить txt", path => table.saveToText(path))
    fileButton("Загрузить txt", path => table = HashTable.loadFromText(path, 5, currentType))
    fileButton("Сохранить bin", path => table.saveToBin(path))
    fileButton("Загрузить bin", path => table = HashTable.loadFromBin(path, 5, currentType))

    val controls = new JPanel(new BorderLayout())
    controls.add(inputPanel, BorderLayout.NORTH)
    controls.add(filePanel, BorderLayout.SOUTH)

    // отображение состояния
    objectList.setFont(new Font("Monospaced", Font.PLAIN, 12))
    val listScroll = new JScrollPane(objectList)
    listScroll.setBorder(BorderFactory.createTitledBorder("Элементы (логический порядок)"))
    bucketArea.setEditable(false)
    bucketArea.setFont(new Font("Monospaced", Font.PLAIN, 12))
    val bucketScroll = new JScrollPane(bucketArea)
    bucketScroll.setBorder(BorderFactory.createTitledBorder("Структура корзин"))

    val center = new JSplitPane(JSplitPane.VERTICAL_SPLIT, listScroll, bucketScroll)
    center.setResizeWeight(0.6)

    add(topPanel, BorderLayout.NORTH)
    add(controls, BorderLayout.SOUTH)
    add(center, BorderLayout.CENTER)
  }

  /** Общая обработка ошибок операций с выводом диалога. */
  private def guard(action: () => Unit): Unit =
    try { action(); updateView() }
    catch {
      case ex: Exception =>
        JOptionPane.showMessageDialog(this, ex.getMessage, "Ошибка", JOptionPane.ERROR_MESSAGE)
    }

  private def updateView(): Unit = {
    listModel.clear()
    for ((obj, i) <- table.getAllObjects.zipWithIndex)
      listModel.addElement(f"[$i] $obj")
    bucketArea.setText(table.bucketStructure)
  }
}

object MainWindow {
  def main(args: Array[String]): Unit =
    SwingUtilities.invokeLater(() => new MainWindow().setVisible(true))
}
