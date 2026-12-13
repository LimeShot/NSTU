#set page(
  paper: "a4",
  margin: (x: 3cm, y: 2cm, top: 2cm, bottom: 2cm),
  numbering: "1",
)

#set text(
  font: ("Liberation Serif", "DejaVu Serif", "serif"),
  size: 12pt,
  lang: "ru",
)

#set par(
  justify: true,
  leading: 0.65em,
  first-line-indent: 1.25cm,
)

#show heading: set block(above: 1.5em, below: 1em)
#show heading.where(level: 1): set text(size: 14pt)
#show heading: it => {
  it
  v(0.5em)
}

// Титульный лист
#align(center)[
  #text(size: 14pt, weight: "bold")[
    МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ РОССИЙСКОЙ ФЕДЕРАЦИИ \
    ФЕДЕРАЛЬНОЕ ГОСУДАРСТВЕННОЕ БЮДЖЕТНОЕ ОБРАЗОВАТЕЛЬНОЕ УЧРЕЖДЕНИЕ \
    ВЫСШЕГО ОБРАЗОВАНИЯ \
    «НОВОСИБИРСКИЙ ГОСУДАРСТВЕННЫЙ ТЕХНИЧЕСКИЙ УНИВЕРСИТЕТ»
  ]

  #v(1cm)
  #line(length: 100%, stroke: 0.5pt)
  #text(size: 12pt)[Кафедра Вычислительной техники]

  #v(3cm)
  #text(size: 16pt, weight: "bold")[ОТЧЕТ] \
  #text(size: 12pt)[по лабораторной работе №3] \
  #text(size: 14pt, weight: "bold")[«Управление мобильным двухколесным роботом»] \
  #text(size: 12pt)[по дисциплине: «Автономные роботы и многоагентные системы»]

  #v(3cm)
  #align(right)[
    #block(width: 8cm)[
      #set align(left)
      Выполнили: \
      Студенты гр. АТМ-25: \
      Чумаков И. В. \
      Секачев Г. В. \
      \
      Проверил: \
      Яковина И. Н.
    ]
  ]

  #v(1fr)
  #text(size: 12pt)[Новосибирск, 2026]
]

#pagebreak()

#outline(indent: 2em, depth: 3)

#pagebreak()

= Цель работы
Реализовать модуль управления направлением движения двухколесным мобильным роботом в среде CoppeliaSim.

= Задание
1. Получить и разместить модели SteeringDial.ttm, Hushy/Husky, клетки трассы и MazeWall+Floor_40x40.ttm.
2. Настроить режим отображения главного окна 1+5 и привязать камеры/визуальные сенсоры к секторам.
3. Реализовать управление угловой скоростью колес через `sim.setJointTargetVelocity`.
4. Получить траектории движения при разных соотношениях скоростей $V_L$ и $V_R$.
5. Добавить индикатор направления SteeringDial и реализовать функцию `setWheelSpeedForDir`.
6. Рассчитать коэффициенты $k_"Left"$, $k_"Right"$, $b$ и применить их для моторов колес.
7. Собрать замкнутую трассу, получить значения яркости визуальных датчиков и заполнить таблицу.
8. Реализовать П-регулятор, затем ПД-регулятор; сравнить поведение робота при разных коэффициентах.

= Используемые материалы и ПО
#table(
  columns: (1fr, 2fr),
  align: left,
  [*Параметр*], [*Значение*],
  [Версия CoppeliaSim], [V4.6.0 rev18],
  [Модель робота], [Husky 2x4],
  [Язык скрипта], [Python 3, Threaded child script],
  [Файлы моделей], [SteeringDial.ttm, Husky.ttm, MazeWall+Floor_40x40.ttm],
)

= Ход работы

== Настройка отображения камер
Была произведена настройка раскладки 1+5. К дополнительным окнам привязаны следующие камеры и сенсоры:
- DefaultCamera
- CameraTop
- CameraFollow
- vis_sensor_L1
- vis_sensor_R1

#v(1em)
#align(center)[
  #block(stroke: 1pt, inset: 10pt, width: 80%)[
    *[Рисунок 1 — Вид окна CoppeliaSim после настройки раскладки 1+5]*
  ]
]

== Управление колесным роботом
Для управления роботом использовалась функция `sim.setJointTargetVelocity`. Результаты наблюдения за траекторией при различных скоростях приведены в таблице.

#table(
  columns: (0.5fr, 1fr, 1fr, 3fr),
  align: center + horizon,
  [*№*], [*$V_L$, рад/с*], [*$V_R$, рад/с*], [*Описание результата / радиус поворота*],
  [1], [1], [1], [Машинка двигается по прямой],
  [2], [1], [0.5], [Машинка выполняет круговое движение с большим радиусом],
  [3], [1], [0.0], [Машинка выполняет круговое движение с малым радиусом],
  [4], [1], [-1], [Машинка крутится на месте],
)

== Индикатор направления SteeringDial
Модель `SteeringDial.ttm` была добавлена как дочерний элемент робота. Проверка работы индикатора показала корректное отображение направления в диапазоне $[-100; 100]$ с ограничением при выходе за пределы.

== Расчет коэффициентов kLeft, kRight, b
Для перевода абстрактного направления $"Dir"$ в диапазоне $[-100; 100]$ в коэффициенты мощности моторов используется линейная функция $y(x) = k dot x + b$.

#table(
  columns: (1fr, 2fr, 2fr, 1fr),
  align: center + horizon,
  [*Коэффициент*], [*Формула/точки*], [*Расчет*], [*Значение*],
  [$k_"Left"$], [(-50;0), (0;1)], [$(1-0)/(0-(-50))$], [0.02],
  [$k_"Right"$], [(0;1), (50;0)], [$(0-1)/(50-0)$], [-0.02],
  [$b$], [$x=0, y=1$], [$1 = k dot 0 + b$], [1.0],
)

== Подготовка трассы
Собрано поле размером от 5x5 до 10x10 клеток с замкнутой линией трассы.

== Визуальные датчики и значения яркости
Значения яркости считываются через `sim.readVisionSensor`. Средняя яркость — `sensParamArray[10]`.

#table(
  columns: (2fr, 1fr, 1.5fr, 1fr, 2fr),
  align: center + horizon,
  [*ЛЕВЫЙ (вид)*], [*Числ. знач.*], [*Действие*], [*Числ. знач.*], [*ПРАВЫЙ (вид)*],
  [БЕЛЫЙ], [1.00], [Прямо], [1.00], [БЕЛЫЙ],
  [БЕЛЫЙ], [1.00], [Вправо], [0.05], [ЧЕРНЫЙ],
  [ЧЕРНЫЙ], [0.05], [Влево], [1.00], [БЕЛЫЙ],
  [ЧЕРНЫЙ], [0.05], [Прямо], [0.05], [ЧЕРНЫЙ],
  [СМЕЩЕНИЕ], [0.54], [Влево], [0.70], [СМЕЩЕНИЕ],
)

== П-регулятор
Реализован П-регулятор с ошибкой $e = "right"_"avg" - "left"_"avg"$.

#table(
  columns: (2fr, 1fr, 1.5fr, 2.5fr),
  align: center + horizon,
  [*Вариант $K_P$*], [*Значение*], [*Характер*], [*Описание поведения*],
  [Подобранное $K_P$], [300], [Оптимальное], [Достаточное воздействие, уверенное следование],
  [Подобранное $K_P times 3$], [900], [Избыточное], [Сильное перерегулирование, раскачка],
  [Подобранное $K_P / 3$], [100], [Недостаточное], [Слабая реакция, сход с трассы],
)

== ПД-регулятор
Добавлена дифференциальная часть для демпфирования колебаний.

#table(
  columns: (1.5fr, 1fr, 1fr, 2fr),
  align: center + horizon,
  [*Параметр*], [*Обозначение*], [*Значение*], [*Комментарий*],
  [Пропорц. коэф.], [$K_P$], [250], [Основное воздействие],
  [Дифф. коэф.], [$K_D$], [18], [Снижение колебаний],
  [Базовая скорость], [$v_"base"$], [4.0], [Рад/с],
)

= Полный текст программы

== П-регулятор (p.py)
```python
def sysCall_init():
    sim = require('sim')

def setWheelSpeedForDir(direction, speed_RadPerSec):
    if direction > 100: direction = 100
    if direction < -100: direction = -100
    
    alpha, beta, gamma = sim.getObjectOrientation(steeringWheelBaseID, sim.handle_parent)
    gamma = direction * 0.0236
    
    sim.setObjectOrientation(steeringWheelBaseID, sim.handle_parent, [alpha, beta, gamma])

    kLeft, kRight, b = 0.02, -0.02, 1.0
    if direction >= 0:
        powerL = 1.0
        powerR = direction * kRight + b
    else:
        powerL = direction * kLeft + b
        powerR = 1.0

    leftSpeed  = speed_RadPerSec * powerL
    rightSpeed = speed_RadPerSec * powerR

    sim.setJointTargetVelocity(frontLeftID,  leftSpeed)
    sim.setJointTargetVelocity(frontRightID, rightSpeed)


def sysCall_thread():
    sim.setStepping(True)
    sim.handleVisionSensor(sim.handle_all)

    global frontLeftID, frontRightID, steeringWheelBaseID

    frontLeftID  = sim.getObject("/Husky2x4/front_left_wheel")
    frontRightID = sim.getObject("/Husky2x4/front_right_wheel")
    steeringWheelBaseID = sim.getObject("/Husky2x4/SteeringDial/SteeringWheelBase")

    L1 = sim.getObject("/Husky2x4/visSensors/vis_sensor_L1")
    L2 = sim.getObject("/Husky2x4/visSensors/vis_sensor_L2")
    L3 = sim.getObject("/Husky2x4/visSensors/vis_sensor_L3")
    L4 = sim.getObject("/Husky2x4/visSensors/vis_sensor_L4")
    R1 = sim.getObject("/Husky2x4/visSensors/vis_sensor_R1")
    R2 = sim.getObject("/Husky2x4/visSensors/vis_sensor_R2")
    R3 = sim.getObject("/Husky2x4/visSensors/vis_sensor_R3")
    R4 = sim.getObject("/Husky2x4/visSensors/vis_sensor_R4")

    baseSpeed = 4
    KP = 300
    maxDir = 100
    INVERT_ERROR = True

    while True:
        arrL1 = sim.readVisionSensor(L1)[1]
        arrL2 = sim.readVisionSensor(L2)[1]
        arrL3 = sim.readVisionSensor(L3)[1]
        arrL4 = sim.readVisionSensor(L4)[1]
        arrR1 = sim.readVisionSensor(R1)[1]
        arrR2 = sim.readVisionSensor(R2)[1]
        arrR3 = sim.readVisionSensor(R3)[1]
        arrR4 = sim.readVisionSensor(R4)[1]

        left_avg  = (arrL1[10] + arrL2[10] + arrL3[10] + arrL4[10]) / 4.0
        right_avg = (arrR1[10] + arrR2[10] + arrR3[10] + arrR4[10]) / 4.0

        error = right_avg - left_avg
        if INVERT_ERROR:
            error = -error

        newDir = error * KP
        if newDir > maxDir: newDir = maxDir
        if newDir < -maxDir: newDir = -maxDir

        setWheelSpeedForDir(newDir, baseSpeed)
        sim.step()
```

== ПД-регулятор (pd.py)
```python
def sysCall_init():
    sim = require('sim')

def setWheelSpeedForDir(direction, speed_RadPerSec):
    if direction > 100: direction = 100
    if direction < -100: direction = -100
    
    alpha, beta, gamma = sim.getObjectOrientation(steeringWheelBaseID, sim.handle_parent)
    gamma = direction * 0.0236
    
    sim.setObjectOrientation(steeringWheelBaseID, sim.handle_parent, [alpha, beta, gamma])

    kLeft, kRight, b = 0.02, -0.02, 1.0
    if direction >= 0:
        powerL = 1.0
        powerR = direction * kRight + b
    else:
        powerL = direction * kLeft + b
        powerR = 1.0

    leftSpeed  = speed_RadPerSec * powerL
    rightSpeed = speed_RadPerSec * powerR

    sim.setJointTargetVelocity(frontLeftID,  leftSpeed)
    sim.setJointTargetVelocity(frontRightID, rightSpeed)

def sysCall_thread():
    sim.setStepping(True)
    sim.handleVisionSensor(sim.handle_all)

    global frontLeftID, frontRightID, steeringWheelBaseID

    frontLeftID  = sim.getObject("/Husky2x4/front_left_wheel")
    frontRightID = sim.getObject("/Husky2x4/front_right_wheel")
    steeringWheelBaseID = sim.getObject("/Husky2x4/SteeringDial/SteeringWheelBase")

    L1 = sim.getObject("/Husky2x4/visSensors/vis_sensor_L1")
    L2 = sim.getObject("/Husky2x4/visSensors/vis_sensor_L2")
    L3 = sim.getObject("/Husky2x4/visSensors/vis_sensor_L3")
    L4 = sim.getObject("/Husky2x4/visSensors/vis_sensor_L4")
    R1 = sim.getObject("/Husky2x4/visSensors/vis_sensor_R1")
    R2 = sim.getObject("/Husky2x4/visSensors/vis_sensor_R2")
    R3 = sim.getObject("/Husky2x4/visSensors/vis_sensor_R3")
    R4 = sim.getObject("/Husky2x4/visSensors/vis_sensor_R4")

    baseSpeed = 4
    KP = 250
    KD = 18
    maxDir = 100
    INVERT_ERROR = True

    previous_error = 0
    previousTime = 0
    first_step = True

    while True:
        arrL1 = sim.readVisionSensor(L1)[1]
        arrL2 = sim.readVisionSensor(L2)[1]
        arrL3 = sim.readVisionSensor(L3)[1]
        arrL4 = sim.readVisionSensor(L4)[1]
        arrR1 = sim.readVisionSensor(R1)[1]
        arrR2 = sim.readVisionSensor(R2)[1]
        arrR3 = sim.readVisionSensor(R3)[1]
        arrR4 = sim.readVisionSensor(R4)[1]

        left_avg  = (arrL1[10] + arrL2[10] + arrL3[10] + arrL4[10]) / 4.0
        right_avg = (arrR1[10] + arrR2[10] + arrR3[10] + arrR4[10]) / 4.0

        error = right_avg - left_avg
        if INVERT_ERROR:
            error = -error

        currentTime = sim.getSimulationTime()
        deltaTime = currentTime - previousTime if previousTime > 0 else 0.05
        
        if first_step:
            diffPart = 0
            first_step = False
        else:
            diffPart = ((error - previous_error) / deltaTime) * KD

        newDir = error * KP + diffPart
        if newDir > maxDir: newDir = maxDir
        if newDir < -maxDir: newDir = -maxDir

        setWheelSpeedForDir(newDir, baseSpeed)

        previous_error = error
        previousTime = currentTime
        sim.step()
```

#pagebreak()
= Выводы
1. Реализован модуль управления мобильным роботом Husky в CoppeliaSim.
2. Подобраны линейные коэффициенты для управления курсом через индикатор SteeringDial.
3. Реализован П-регулятор и экспериментально подобрано оптимальное значение $K_P = 300$.
4. Реализован ПД-регулятор ($K_P=250, K_D=18$), что позволило стабилизировать движение и уменьшить колебания корпуса.
5. Добавление дифференциальной части позволяет системе реагировать не только на текущую ошибку, но и на скорость ее изменения, что эффективно демпфирует перерегулирование.
