import java.awt.image.BufferedImage
import java.io.File
import javax.imageio.ImageIO
import javax.swing.SwingUtilities

/** Служебный класс: отрисовка главного окна с демо-данными в PNG для отчёта. */
object Screenshot {
  def main(args: Array[String]): Unit = {
    SwingUtilities.invokeAndWait(() => {
      val w = new MainWindow
      // демо-данные
      val factory = new UserFactory
      val ut = factory.getBuilderByName("double").get
      val field = classOf[MainWindow].getDeclaredField("table")
      field.setAccessible(true)
      val t = new HashTable(5, ut)
      Seq("3.14", "-1.5", "42", "0.577", "2.718", "-99.9").foreach(s => t.addToEnd(ut.parseValue(s)))
      field.set(w, t)
      val upd = classOf[MainWindow].getDeclaredMethod("updateView")
      upd.setAccessible(true)
      upd.invoke(w)

      w.setVisible(true)
    })
    Thread.sleep(700) // дать окну отрисоваться
    SwingUtilities.invokeAndWait(() => {
      val w = java.awt.Frame.getFrames.collectFirst { case f: MainWindow => f }.get
      val cp = w.getContentPane
      val img = new BufferedImage(cp.getWidth, cp.getHeight, BufferedImage.TYPE_INT_RGB)
      val g = img.createGraphics()
      cp.printAll(g)
      g.dispose()
      ImageIO.write(img, "png", new File(args.headOption.getOrElse("mainwindow.png")))
      w.dispose()
    })
    System.exit(0)
  }
}
