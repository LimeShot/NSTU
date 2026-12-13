#set document(
  title: "Green-VLA: Staged Vision-Language-Action Model for Generalist Robots",
  author: "Manipulation Team, Sber Robotics Center (перевод)",
)

#set page(
  paper: "a4",
  margin: (x: 2.8cm, y: 3cm),
)

#set text(
  font: "Liberation Serif",
  size: 11.5pt,
  lang: "ru",
  region: "RU",
)

#set par(
  justify: true,
  leading: 0.78em,
  first-line-indent: 1.25em,
)

#set heading(
  numbering: "1.1.1",
)

// Красивые заголовки
#show heading.where(level: 1): it => {
  set text(size: 15pt, weight: "bold", font: "Liberation Sans")
  set block(above: 2.5em, below: 1.6em)
  it
}

#show heading.where(level: 2): it => {
  set text(size: 13pt, weight: "bold", font: "Liberation Sans")
  set block(above: 2em, below: 1.1em)
  it
}

#show heading.where(level: 3): it => {
  set text(size: 12pt, weight: "bold")
  set block(above: 1.8em, below: 0.9em)
  it
}

// Математика
#set math.equation(numbering: "(1)")
#show math.equation: set text(font: "New Computer Modern Math")

// Рисунки
#show figure.caption: set text(size: 10pt, style: "italic")




#set page(margin: 2.5cm)
#set text(font: "Times New Roman", size: 14pt)

#align(center)[
  Министерство науки и высшего образования Российской Федерации \
  Новосибирский государственный технический университет \
  Кафедра вычислительной техники
]

#v(6cm)

#align(center)[
  #text(weight: "bold", size: 16pt)[Отчет по расчетно-графической работе] \
  #v(0.5cm)
  по дисциплине \
  «Автономные роботы и многоагентные системы» \
  #v(1.5cm)
  #text(weight: "bold")[Письменный перевод фрагмента научной статьи]
]

#v(5cm)

#align(right)[
  #table(
    columns: (3.5cm, 6cm),
    align: (right, left),
    stroke: none,

    [Выполнили:], [
      Чумаков И. В. \
      Секачев Г. М.
    ],

    [Группа:], [АТМ-25],

    [Проверила:], [Яковина И. Н.],
  )
]

#v(1fr)

#align(center)[Новосибирск, 2026]
#pagebreak()

#set par(first-line-indent: 0pt)
*Название статьи:* Green-VLA: Staged Vision-Language-Action Model for Generalist Robots

*Авторы:* I. Apanasevich; M. Artemyev; R. Babakyan; P. Fedotova; D. Grankin; E. Kupryashin; A. Misailidi; D. Nerus; A. Nutalapati; G. Sidorov; I. Efremov; M. Gerasyov; D. Pikurov; Y. Senchenko; S. Davidenko; D. Kulikov; M. Sultankin; K. Askarbek; O. Shamanin; D. Statovoy; E. Zalyaev; I. Zorin; A. Letkin; E. Rusakov; A. Silchenko; V. Vorobyov; S. Sobolnikov; A. Postnikov.

*Источник:* arXiv:2602.00919v2, 7 Mar 2026.

*Переведенный фрагмент:* раздел 4 «Green-VLA Model».

#set par(first-line-indent: 1.25em)
#pagebreak()

#counter(heading).update(3)

= Модель Green-VLA

Сначала мы представляем архитектуру Green-VLA на Рисунке 1 и описываем этапы обучения R0 и R1. Концептуально, на этапе R0 мы обучаем модель, используя все доступные робототехнические данные. На этапе R1 мы дообучаем модель аналогичным образом, но с использованием высококачественного датасета, адаптированного под целевое воплощение. Затем мы описываем этап дообучения с подкреплением R2.

== Архитектура

Green-VLA строится на основе унифицированной трансформерной архитектуры, которая отображает богатый мультимодальный контекст в нормализованные действия в $cal(A)_u$. Энкодер зрения-языка сначала объединяет RGB-наблюдения, проприоцептивное состояние и инструкции на естественном языке в общую последовательность токенов, дополненную промптом аппаратной конфигурации/типа управления $c$, который определяет активные эффекторы и параметризацию действий. Поверх этого представления эксперт действий на основе flow-matching предсказывает унифицированные блоки действий в $cal(A)_u$, соблюдая нашу семантическую слотовую разметку и маски для каждого робота, в то время как опциональный механизм наведения направляет траектории к целевым точкам, специфичным для задачи. Мы дополнительно оптимизируем архитектуру для развертывания в реальном времени с помощью эффективного внимания (ядра SDPA), легковесных голов и сокращенного количества шагов денойзинга, что позволяет использовать единую масштабируемую политику, поддерживающую управление несколькими робототехническими платформами с низкой задержкой.

== Модуль планировщика задач

Наш модуль планировщика задач (левая часть Рисунка 1) представляет собой высокоуровневую модель GigaVision VLM на базе GigaChat [21], которая располагается поверх Green-VLA и решает, когда и как должна действовать низкоуровневая политика. Планировщик сначала анализирует голосовой или текстовый ввод и классифицирует, требует ли запрос физического действия. Если действие не требуется (например, вопрос о состоянии среды или системы), высокоуровневая VLM используется исключительно как языковая модель и отвечает текстом или речью. В противном случае планировщик преобразует высокоуровневую цель пользователя (например, «накрыть стол к обеду», «подготовить заказ для выдачи») в промежуточный символический код: последовательность атомарных подзадач, таких как pick [item] with [left/right] hand, place [item] on [target\], give [item]. Этот код затем переводится в структурированный промпт, который обусловливает Green-VLA.

Во время выполнения Green-VLA предсказывает вероятность завершения эпизода для текущей подзадачи; когда этот показатель превышает высокий порог (например, >0.98), планировщик запрашивает модуль обратной связи для оценки, действительно ли подзадача выполнена. Если VLM считает подзадачу успешной, она предсказывает следующую подзадачу в последовательности; если нет - перепланирует текущую подзадачу и обновляет промпт соответственно. Важно отметить, что GigaVision предобучена и остается замороженной во всех последующих этапах обучения Green-VLA; она используется только на этапе вывода для управления высокоуровневым разложением задач на основе языка, обратной связью и циклом перепланирования.

== Унифицированное пространство действий для управления несколькими воплощениями

Большинство современных систем VLA либо не используют крупномасштабное предобучение с несколькими пространствами действий, либо сводят его к наивному дополнению (padding) разнородных действий до единого вектора. На практике это часто разрушает положительный перенос знаний. Рассмотрим робототехнические платформы $e in E$ с пространствами действий $A_e in bb(R)^(d_e)$, где $d_e$ различается у разных роботов и типов управления, а также датасет $cal(D) = {(x_e^t, a_e^t, e)}$, где $x_e^t$ обозначает мультимодальные наблюдения, а $a_e^t in A_e$ - соответствующее действие. Распространенная стратегия - отобразить все $a_e^t$ в дополненное пространство $tilde(A) = bb(R)^(d_max)$ через $tilde(a)_e^t = P_e(a_e^t)$, где $P_e$ дополняет действия нулями до $d_max$, а затем обучать единую политику $pi_theta$ с функцией потерь

$
cal(L)(theta) = E_((x_e^t, a_e^t)) [ ||pi_theta(x_e^t) - tilde(a)_e^t||_2^2 ].
$

Такая формулировка некорректна для разнообразных пространств управления:

1. Когда две платформы $e_1, e_2$ используют пересекающиеся координаты по-разному, оптимальное решение $cal(L)$ усредняет несовместимые цели. Даже если $pi_theta$ идеально предсказывает $a_(e_1)^t$ в своем родном пространстве управления, она все равно будет штрафоваться за несоответствие $tilde(a)_(e_2)^t$ по общим (но семантически разным) размерностям. Это стимулирует обучение «шорткатов» (например, определение «из какого датасета я сейчас?») и переобучение на ложных сигналах вместо обучения структуры, устойчивой к смене аппаратной конфигурации.

2. Во многих агрегированных датасетах один и тот же робот $e$ записывается с несколькими параметризациями управления (например, моменты в суставах, положения суставов, декартовы приращения конца эффектора и т.д.), каждая из которых отображается в $tilde(A)$ по-своему. При использовании $cal(L)$ политика одновременно обучается соответствовать несовместимым целям для одной и той же аппаратной конфигурации и одного и того же распределения состояний.

Формально пусть $m_e in {0,1}^(d_max)$ - индикатор валидных размерностей для платформы $e$. Тогда:

$
cal(L)(theta) = E [ ||m_e ⊙ (pi_theta(x_e^t) - tilde(a)_e^t)||_2^2 + ||(1 - m_e) ⊙ (pi_theta(x_e^t) - tilde(a)_e^t)||_2^2 ].
$

где $⊙$ - поэлементное (Хадамардово) произведение. Второй член - чистый артефакт дополнения нулями и напрямую конфликтует с обобщением между платформами. Кроме того, конфликты могут возникать уже в первых валидных координатах разных платформ.

*Унифицированная семантическая разметка.* Green-VLA заменяет наивное дополнение нулями на унифицированное пространство действий $cal(A)_u subset bb(R)^64$ с фиксированной семантической разметкой (правая часть Рисунка 1), где каждый диапазон индексов имеет единый физический смысл для всех роботов, которые его реализуют. Здесь мы отображаем нативные действия (суставы, декартовы координаты, хват, база и т.д.) в соответствующие унифицированные слоты с помощью $Phi_e: A_e -> cal(A)_u$ и используем бинарную маску $m_e in {0,1}^64$, указывающую, какие слоты задействованы воплощением $e$.

Обучение тогда минимизирует замаскированную целевую функцию клонирования поведения (BC):

$
cal(L)_"uni"(theta) = E [ ||m_e ⊙ (pi_theta(x_e^t, c_e) - Phi_e(a_e^t))||_2^2 ].
$

где $c_e$ - промпт аппаратной конфигурации/типа управления. Ключевое преимущество: функция потерь не применяется к $(1 - m_e)$, что полностью устраняет ложные градиенты от дополнения нулями и сохраняет согласованную семантику. Например, модель может одновременно предсказывать действия в пространстве суставов и декартовом пространстве и не штрафоваться за эти предсказания. Это дает модели возможность изучать семантику нескольких аппаратных конфигураций: обучение в одном пространстве действий не разрушает семантику для других.

*Динамический промптинг аппаратной конфигурации и типа управления.* Чтобы отображение действий было явным и управляемым, мы обусловливаем Green-VLA структурированным промптом управления

$c_e = {"#arms", "#hands", "gripper/dex-hand", "joint/cartesian", "mobile/static", "slots used"}.$

сериализованным в токены. Политика предсказывает:

$
hat(u)_t = pi_theta(x_e^t, c_e) in cal(A)_u,
$

а контроллер робота $e$ применяет обратное отображение $Phi_e^(-1)$ только к активным слотам:

$
hat(a)_e^t = Phi_e^(-1) [m_e ⊙ hat(u)_t].
$

Такой дизайн (i) сохраняет идентифицируемость общих навыков и (ii) позволяет явно управлять тем, какие модальности действий генерируются на этапе вывода.

Чтобы уменьшить конфликтующий шум и несовместимые цели на неиспользуемых слотах (они вносят лишнюю дисперсию на этапе вывода для платформы $e$), мы локализуем инъекцию шума:

$
epsilon_e ~ N(0, I_(k_e)), tilde(epsilon) = m_e ⊙ "embed"(epsilon_e).
$

*Ретаргетинг для целевого гуманоидного робота.* Помимо унификации координат действий, Green-VLA выполняет явный ретаргетинг от разнообразных обучающих роботов к выбранной целевой платформе (например, к гуманоидному роботу с ловкими кистями). Интуитивно ретаргетинг означает, что для исходного робота (например, 7-степенной руки с хватом или двухрукой платформы без пальцев) мы преобразуем записанные действия в конфигурационное пространство целевого гуманоидного робота так, чтобы «делать одно и то же» выглядело и ощущалось максимально похоже. Конкретно мы выравниваем семантически соответствующие части - левую руку с левой рукой, правую с правой, открытие/закрытие хвата с хватом ловкой кисти - и отображаем их в подходящие слоты унифицированного пространства действий. Когда степени свободы различаются, мы не делаем наивное дополнение или дублирование, а выбираем ближайшее осмысленное соответствие (например, отображая 6-DoF-позу конца эффектора в ближайшую допустимую конфигурацию суставов). Таким образом, демонстрации от разнородных антропоморфных и неантропоморфных роботов становятся полезным опытом «как если бы им управлял гуманоид». Это усиливает перенос знаний и гарантирует, что каждый добавленный датасет напрямую обогащает репертуар управления развернутой системы.

*Стабилизация обучения.* Чтобы стабилизировать обучение с flow-matching при работе с несколькими платформами, мы рассматриваем выборку датасетов и аппаратных конфигураций как запланированную смесь: у каждого датасета $i$ есть целевой вес $w_i$ (с учётом релевантности платформы, размера и качества по DataQA), но во время обучения мы сэмплируем согласно
$  W^(t)_i = (w_i^(a_t)) / (sum_j w_j^(a_t)), a_t in [0,1], a_0 = 0, a_T = 1,  $
Таким образом, обучение начинается с равномерной смеси ($alpha = 0$) и постепенно сходится к желаемому смещённому распределению ($alpha = 1$). Интуитивно это предотвращает ранний коллапс на несколько доминирующих платформ и позволяет модели сначала выучить общую структуру, а уже потом специализироваться. Такой curriculum особенно важен при использовании оптимизатора с высоким моментом (например, $beta_1 = 0.95$–0.98) и больших батчах. Эффективное обновление представляет собой долгосрочное скользящее среднее, поэтому при изначально сильно смещенных весах $w_i$ градиенты крупных или целевых датасетов быстро начинают доминировать в буфере момента, а редкие платформы «вымываются» даже при ненулевых весах. Это приводит к забыванию режимов и слабому переносу между роботами. Сбалансированный старт гарантирует вклад всех платформ в раннее представление; по мере роста $alpha$ момент отслеживает более плавный и хорошо обусловленный сдвиг к целевому распределению, а не фиксируется на одном режиме.

*Выравнивание действий (Action alignment).* Для дальнейшей стандартизации разнородных демонстраций Green-VLA выполняет выравнивание действий, чтобы уравнять различающиеся скорости исполнения в разных датасетах. Разные роботы и операторы двигаются с разной внутренней скоростью - одни выполняют траектории быстро и плавно, другие медленно из-за сложности задачи или свойств системы телеуправления. Наивное смешивание таких датасетов сбивает модель относительно ожидаемой величины динамики. Мы решаем эту проблему путём ресемплирования траекторий и интерполяции действий с помощью монотонных кубических сплайнов, нормализуя эффективное движение за шаг. Чтобы определить подходящую частоту ресемплирования для каждого датасета, мы оцениваем скорость исполнения по средней величине оптического потока с камер на запястьях, используя ее как приближение визуального движения (см. Рисунок 6). Например, датасеты с низкой частотой съёмки (Bridge, Fractal) обычно имеют большой межкадровый оптический поток, поэтому мы уплотняем их действия дополнительными интерполированными промежуточными точками. Напротив, датасеты с высокой частотой съёмки и медленным движением (AgiBot DexHand) мы ускоряем путём даунсэмплинга. Такое ресемплирование на основе оптического потока создаёт временно согласованные траектории в унифицированном пространстве действий, где похожие визуальные и геометрические изменения соответствуют похожим приращениям действий, повышая устойчивость обобщения между датасетами. На практике мы применяем это выравнивание как к открытым датасетам, так и к собственным данным телеуправления.

*Модуляция временного масштаба для управления на коротких и длинных горизонтах (Temporal Scale Conditioning for Long-Short Horizon Control).* Поверх выровненных по времени траекторий мы вводим аугментацию с обусловливанием по скорости, которая позволяет Green-VLA представлять как мелкозернистую манипуляцию, так и более быстрые грубые движения в рамках одной модели. Для каждого обучающего сэмпла мы выбираем скалярный коэффициент «скорости действия» $v tilde.op p(v)$ и с помощью процедуры интерполяции/ресемплирования деформируем целевую траекторию: значения $v > 1$ фактически замедляют последовательность (больше промежуточных точек), а $v < 1$ сжимают её (меньше, более грубых шагов). Это меняет эффективное временное разрешение надзора и аугментирует целевое распределение, не нарушая согласованности между датасетами.

Конкретно, пусть $h_t$ — скрытое состояние эксперта действий. Мы применяем RMS-нормализацию с модуляцией, обусловленной $v$:
$  tilde(h)_t = "RMSNorm"(h_t), hat(h)_t = gamma(v) tilde(h)_t + beta(v),  $
и предсказываем действия из $hat(h)_t$, где $gamma(v), beta(v)$ - небольшие обучаемые функции от $v$. Таким образом, каждый сэмпл в батче обучается на разной эффективной скорости, и модель явно знает, в каком режиме ей следует работать. Поскольку все датасеты уже нормализованы к общему масштабу движения с помощью выравнивания на основе оптического потока, смысл $v$ остаётся согласованным для всех платформ: большие значения подчёркивают медленные, высокоточные корректировки, малые - ускоряют продвижение по траектории. На этапе вывода $v$ становится простым гиперпараметром, позволяющим балансировать локальную точность и эффективность на длинном горизонте.

Такая модуляция по скорости фактически обучает Green-VLA работать на нескольких временных «уровнях масштаба», что необходимо для баланса между краткосрочными и долгосрочными возможностями. При низком $v$ модель поощряется выполнять небольшие пошаговые изменения, захватывая тонкую контактную динамику. При высоком $v$ то же внутреннее представление вынуждено покрывать больший прогресс за шаг, обучаясь устойчивым сокращенным траекториям на простых участках, таких как достижение цели, подъем объекта или движение базы. На этапе вывода это дает управляемый континуум: одна и та же Green-VLA может работать как осторожный локальный контроллер в деликатных фазах и как эффективный исполнитель на длинном горизонте без переобучения или отдельных планировщиков. Сейчас $v$ выступает гиперпараметром вывода, однако в будущей работе им может управлять высокоуровневый робототехнический VLA-планировщик.

*Предсказание прогресса эпизода.* Эксперт действий на основе flow-matching совместно предсказывает нормализованный сигнал прогресса эпизода $hat(rho)_t in [0,1]$, обучаемый на демонстрациях с целевым значением $rho_t = t/T$, где $t$ - текущий шаг, а $T$ - длина эпизода. Этот скаляр передаётся последующим планировщикам, позволяя им запрашивать обновлённые инструкции или подцели по мере развития долгосрочных задач.

*Детектор OOD.* Вдохновлённые работой [27], мы дополнительно оснащаем архитектуру онлайн-детектором выхода за пределы распределения (Out-of-Distribution, OOD), работающим по предсказанной траектории. Плотность распределения состояний моделируется смесью гауссиан, обученной на состояниях робота из обучающего набора Green-VLA:
$p_("train")(s) = sum_k phi_k cal(N)(s | mu_k, Sigma_k)$
На этапе вывода, если предсказанные действия приводят робота в состояние $s$ такое, что $p_("train")(s) < tau_("ood")$, мы пересчитываем действия так, чтобы достичь скорректированного состояния $s + alpha nabla p_("train")(s)$, где $alpha = 0.2$ — размер шага градиента (см. Рисунок 7). В целом этот модуль подталкивает политику обратно к распределению состояний обучающего набора, повышая безопасность и стабильность на длинных задачах.

(Рисунок 7: Плотность состояний робота моделируется смесью гауссиан (GMM). Действия, которые могли бы привести робота в состояние вне распределения с низкой плотностью GMM, корректируются на основе градиента плотности GMM.)


== Руководство с модулем совместного предсказания

В динамичных условиях, таких как полки в электронной коммерции, могут появляться новые или редко встречающиеся товары, которые не распознаются моделью VLA, однако явно указаны в инструкции (например, «возьми синюю бутылку 500 мл X»). Чтобы справиться с этим, Green-VLA дополняет свою политику легковесным модулем наведения, не требующим дообучения. Сначала головка совместного предсказания принимает текущее наблюдение и языковую инструкцию и предсказывает целевую точку $p^star$ в рабочем пространстве робота, соответствующую описанному предмету. Затем, во время генерации действий, мы применяем наведение на основе flow-matching: вместо сэмплирования из безусловного поля скоростей $v_theta(x)$ мы смещаем это поле в сторону траекторий, которые перемещают конец эффектора к $p^star$.

*Модуль совместного предсказания* Для оценки целевой точки $p^star$, требуемой механизмом наведения, мы предлагаем Модуль совместного предсказания (Joint Prediction Module, JPM). Ключевая идея заключается в разложении инструкции по манипуляции на подзадачи и прямом выводе целевой конфигурации робота из текстового описания каждой подзадачи.

Получив изображение наблюдения и инструкцию, указывающую, каким объектом нужно манипулировать, JPM сначала запрашивает специализированную модель зрения-языка для предсказания 2D-точки аффорданса $(u, v)$ на изображении с помощью механизма указывания. Эта точка соответствует месту, наиболее релевантному для захвата или взаимодействия.

Затем мы проецируем эту 2D-точку аффорданса в трехмерное рабочее пространство робота. Для пикселя $(u, v)$ с глубиной $d(u, v)$, матрицей внутренних параметров камеры $K$ и позой камеры $T_c^w$ в группе SE(3) соответствующая 3D-точка в мировой системе координат (относительно базы робота) вычисляется как

$
mat(p^star; 1) = T_c^w mat(d(u, v) K^(-1) [u, v, 1]^T; 1).
$

Полученная точка $p^star in bb(R)^3$ представляет собой желаемое целевое местоположение в рабочем пространстве робота и полностью согласуется с геометрией сцены и языковым запросом.

Наконец, JPM вычисляет допустимую конфигурацию суставов $q^star$, которая позиционирует конец эффектора в точке $p^star$, решая задачу обратной кинематики (IK) с типичными ограничениями на ориентацию, достижимость и избежание столкновений. Полученная $q^star$ затем инжектируется в политику и используется во время наведения flow-matching для смещения поля скоростей $v_theta(x)$ в сторону траекторий, перемещающих конец эффектора к $p^star$.

*Модуль наведения* Для обусловливания мы применяем схему наведения на основе псевдообратной матрицы (Pseudoinverse Guidance Scheme, ΠGDM; \[34\]) поверх обученной flow-matching политики. На каждом шаге денойзинга мы модифицируем поле скоростей $v$ дополнительным членом наведения, который подталкивает траекторию к желаемому целевому значению $Y$ (например, предсказанной точке захвата или действию, специфичному для объекта). Конкретно, ΠGDM оценивает, как изменения текущего зашумленного действия $A_tau^t$ влияют на финальное чистое действие, и вводит градиентную коррекцию в этом направлении, в результате чего получается направляемое поле $v_"PiGDM"$, которое сохраняет априорное распределение и одновременно направляет генерацию так, чтобы конечный результат соответствовал выведенному целевому ограничению.

#pagebreak()
#counter(heading).update(0)

= Основные термины

#set par(first-line-indent: 0pt)
#table(
  columns: (1.2fr, 2fr),
  inset: 6pt,
  align: (left, left),
  table.header[*Термин на английском*][*Перевод на русский*],
  [Vision-Language-Action model (VLA)], [модель «зрение-язык-действие»],
  [Embodiment], [воплощение робота, аппаратная конфигурация],
  [Unified action space], [унифицированное пространство действий],
  [Flow matching], [сопоставление потоков],
  [Behavior cloning (BC)], [клонирование поведения],
  [Out-of-distribution detector (OOD detector)], [детектор выхода за пределы распределения],
  [Retargeting], [ретаргетинг, перенос действий на целевое воплощение],
  [Action alignment], [выравнивание действий],
  [Joint Prediction Module (JPM)], [модуль совместного предсказания],
  [Inverse kinematics (IK)], [обратная кинематика],
)

= Список литературы

1. AgiBot-World-Contributors, Q. Bu, J. Cai, L. Chen, X. Cui, Y. Ding, S. Feng, et al. Agibot world colosseo: A large-scale manipulation platform for scalable and intelligent embodied systems, 2025.
2. AgileX Robotics. Cobot magic. https://global.agilex.ai/products/cobot-magic, 2024.
3. Anonymous. Discrete diffusion vla: Bringing discrete diffusion to action decoding in vision-language-action policies. https://openreview.net/attachment?id=YWeNCMxdhM&name=pdf, 2026.
4. J. Bjorck, F. Castañeda, N. Cherniadev, X. Da, R. Ding, L. J. Fan, et al. Gr00t n1: An open foundation model for generalist humanoid robots, 2025.
5. K. Black, N. Brown, D. Driess, A. Esmail, M. Equi, C. Finn, N. Fusai, L. Groom, K. Hausman, B. Ichter, et al. $pi_0$: A vision-language-action flow model for general robot control, 2024.
6. K. Black et al. $pi_0.5$: a vision-language-action model with open-world generalization, 2025.
7. A. Brohan, N. Brown, J. Carbajal, Y. Chebotar, X. Chen, K. Choromanski, T. Ding, D. Driess, A. Dubey, C. Finn, et al. Rt-2: Vision-language-action models transfer web knowledge to robotic control. In arXiv preprint arXiv:2307.15818, 2023.
8. K. Chen, S. Xie, Z. Ma, P. R. Sanketi, and K. Goldberg. Robo2vlm: Visual question answering from large-scale in-the-wild robot manipulation datasets. arXiv preprint arXiv:2505.15517, 2025.
9. D. Contributors. Dexbotic: Open-source vision-language-action toolbox, 2025.
10. S. Dasari, O. Mees, S. Zhao, M. K. Srirama, and S. Levine. The ingredients for robotic diffusion transformers. In Proceedings of the IEEE International Conference on Robotics and Automation (ICRA), Atlanta, USA, 2025.
11. M. Deitke, C. Clark, S. Lee, R. Tripathi, Y. Yang, et al. Molmo and pixmo: Open weights and open data for state-of-the-art multimodal models. arXiv preprint arXiv:2409.17146, 2024.
12. Dexbotic Contributors. Db-memvla (dexbotic implementation / variant of memoryvla). https://arxiv.org/abs/2510.23511, 2025.
13. Y. M. Fourier ActionNet Team. Actionnet: A dataset for dexterous bimanual manipulation. 2025.
14. A. Khazatsky, K. Pertsch, S. Nair, A. Balakrishna, S. Dasari, S. Karamcheti, S. Nasiriany, M. K. Srirama, L. Y. Chen, K. Ellis, et al. Droid: A large-scale in-the-wild robot manipulation dataset. 2024.
15. M. J. Kim, K. Pertsch, S. Karamcheti, T. Xiao, A. Balakrishna, S. Nair, R. Rafailov, E. Foster, G. Lam, P. Sanketi, et al. Openvla: An open-source vision-language-action model, 2024.
16. I. Kostrikov, A. Nair, and S. Levine. Offline reinforcement learning with implicit q-learning, 2021.
17. T.-Y. Lin, M. Maire, S. Belongie, L. Bourdev, R. Girshick, J. Hays, P. Perona, D. Ramanan, C. L. Zitnick, and P. Dollár. Microsoft COCO: Common objects in context. In European Conference on Computer Vision (ECCV), 2014.
18. Y. Lipman, M. Havasi, P. Holderrieth, N. Shaul, M. Le, B. Karrer, R. T. Q. Chen, D. Lopez-Paz, H. Ben-Hamu, and I. Gat. Flow matching guide and code, 2024.
19. E. Litman. Scaled-dot-product attention as one-sided entropic optimal transport, 2025. URL https://arxiv.org/abs/2508.08369.
20. S. Liu, L. Wu, B. Li, H. Tan, H. Chen, Z. Wang, K. Xu, H. Su, and J. Zhu. Rdt-1b: a diffusion foundation model for bimanual manipulation. arXiv preprint arXiv:2410.07864, 2024.
21. V. Mamedov, E. Kosarev, G. Leleytner, I. Shchuckin, V. Berezovskiy, D. Smirnov, D. Kozlov, S. Averkiev, L. Ivan, A. Proshunin, et al. Gigachat family: Efficient russian language modeling through mixture of experts architecture. In Proceedings of the 63rd Annual Meeting of the Association for Computational Linguistics (Volume 3: System Demonstrations), pages 93-106, 2025.
22. M. S. Mark, T. Gao, G. G. Sampaio, M. K. Srirama, A. Sharma, C. Finn, and A. Kumar. Policy agnostic rl: Offline rl and online rl fine-tuning of any class and backbone, 2024.
23. O. Mees, L. Hermann, E. Rosete-Beas, and W. Burgard. Calvin: A benchmark for language-conditioned policy learning for long-horizon robot manipulation tasks. IEEE Robotics and Automation Letters (RA-L), 7(3):7327-7334, 2022.
24. NVIDIA. Nvidia isaac gr00t n1.6. https://github.com/NVIDIA/Isaac-GR00T, 2025.
25. Open X-Embodiment Collaboration et al. Open x-embodiment: Robotic learning datasets and rt-x models, 2023.
26. D. Qu et al. Eo-1: Interleaved vision-text-action pretraining for general robot control, 2025.
27. A. Reichlin, G. L. Marchetti, H. Yin, A. Ghadirzadeh, and D. Kragic. Back to the manifold: Recovering from out-of-distribution states. In 2022 IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS), pages 8660-8666, 2022.
28. RemyxAI. Openspaces: Synthetic spatial vqa dataset. https://huggingface.co/datasets/remyxai/OpenSpaces, 2024.
29. M. Reuss, H. Zhou, M. Rühle, Ö. E. Yağmurlu, F. Otto, and R. Lioutikov. Flower: Democratizing generalist robot policies with efficient vision-language-action flow policies, 2025.
30. D. Schwenk, A. Khandelwal, C. Clark, K. Marino, and R. Mottaghi. A-okvqa: A benchmark for visual question answering using world knowledge. arXiv preprint arXiv:2206.01718, 2022.
31. N. Shazeer, A. Mirhoseini, K. Maziarz, A. Davis, Q. Le, G. Hinton, and J. Dean. Outrageously large neural networks: The sparsely-gated mixture-of-experts layer, 2017.
32. H. Shi, B. Xie, Y. Liu, L. Sun, F. Liu, T. Wang, E. Zhou, H. Fan, X. Zhang, and G. Huang. Memoryvla: Perceptual-cognitive memory in vision-language-action models for robotic manipulation, 2025.
33. O. Siméoni, H. V. Vo, M. Seitzer, F. Baldassarre, M. Oquab, C. Jose, V. Khalidov, M. Szafraniec, S. Yi, M. Ramamonjisoa, et al. DINOv3, 2025.
34. J. Song, A. Vahdat, M. Mardani, and J. Kautz. Pseudoinverse-guided diffusion models for inverse problems. In International Conference on Learning Representations, 2023.
35. S. Song, S. P. Lichtenberg, and J. Xiao. SUN RGB-D: A RGB-D scene understanding benchmark suite. In Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition (CVPR), 2015.
36. G. Team. Galaxea g0: Open-world dataset and dual-system vla model. arXiv preprint arXiv:2509.00576v1, 2025.
37. G. R. Team et al. Gemini robotics 1.5: Pushing the frontier of generalist robots with advanced embodied reasoning, thinking, and motion transfer, 2025.
38. G. R. Team et al. Gemini robotics 1.5: Pushing the frontier of generalist robots with advanced embodied reasoning, thinking, and motion transfer, 2025.
39. A. Wagenmaker, M. Nakamoto, Y. Zhang, S. Park, W. Yagoub, A. Nagabandi, A. Gupta, and S. Levine. Steering your diffusion policy with latent space reinforcement learning, 2025.
40. H. Walke, K. Black, A. Lee, M. J. Kim, M. Du, C. Zheng, T. Zhao, P. Hansen-Estruch, Q. Vuong, A. He, et al. Bridgedata v2: A dataset for robot learning at scale. In Conference on Robot Learning (CoRL), 2023.
41. K. Wu, C. Hou, J. Liu, Z. Che, X. Ju, Z. Yang, M. Li, Y. Zhao, Z. Xu, G. Yang, et al. Robomind: Benchmark on multi-embodiment intelligence normative data for robot manipulation. In Robotics: Science and Systems (RSS), 2025.
42. J. Yang, R. Tan, Q. Wu, R. Zheng, B. Peng, Y. Liang, Y. Gu, M. Cai, S. Ye, J. Jang, et al. Magma: A foundation model for multimodal ai agents, 2025.
43. W. Yuan, J. Duan, V. Blukis, W. Pumacay, R. Krishna, A. Murali, A. Mousavian, and D. Fox. Robopoint: A vision-language model for spatial affordance prediction for robotics. arXiv preprint arXiv:2406.10721, 2024.
44. A. Zhai et al. Igniting vlms toward the embodied space, 2025.
45. J. Zheng, J. Li, Z. Wang, D. Liu, X. Kang, Y. Feng, Y. Zheng, J. Zou, Y. Chen, J. Zeng, et al. X-vla: Soft-prompted transformer as scalable cross-embodiment vision-language-action model, 2025.
46. E. Zhou, J. An, C. Chi, Y. Han, S. Rong, C. Zhang, P. Wang, Z. Wang, T. Huang, L. Sheng, et al. Roborefer: Towards spatial referring with reasoning in vision-language models for robotics. arXiv preprint arXiv:2506.04308, 2025.
