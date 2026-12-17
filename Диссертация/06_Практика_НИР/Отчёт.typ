#import "Оформление.typ": report, section
#set document(
  title: "Разработка подходов к генерации синтетических обучающих данных для нейронных сетей",
  author: "Чумаков Илья Витальевич",
  description: "Главы 1 и 2 магистерской диссертации. НГТУ, 2026.",
)
#show: report
#include "Титульный_лист.typ"
#outline(title: [Содержание], depth: 2, indent: auto)
#section[Введение]
#include "Введение.typ"
#include "Глава_1.typ"
#include "Глава_2.typ"
#section[Заключение]
#include "Заключение.typ"
#section[Список использованных источников]
#bibliography("references.bib", title: none, style: "gost.csl")
