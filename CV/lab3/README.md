# Лабораторная № 3 — Обнаружение объектов

В первой части на снимке с медузами показаны Scharr, Кэнни, контуры, морфология и побитовые операции. Во второй Faster R-CNN ResNet-50-FPN v2 адаптирована к семи классам Aquarium Combined — рыба, медуза, пингвин, тупик, акула, морская звезда и скат.

Установлен новый `FastRCNNPredictor` с восемью логитами вместе с фоном и 32 поправками рамок. ResNet-50 и FPN заморожены. RPN и RoI-голова обучаются сначала десять эпох с исходных весов COCO, затем ещё восемь эпох с выбранного чекпойнта. Цикл реализован на PyTorch, модель и четыре компонента лосса взяты из TorchVision.

## Файлы

- [Отчёт PDF](report.pdf) и [исходник Typst](report.typ).
- [Итоговый ноутбук для Colab](object_detection_colab.ipynb) содержит обе части работы, оба этапа обучения и сохранённые результаты с изображениями.
- [Код](solution.py) выводит дерево модулей модели, размеры новых слоёв и исходники реализации лосса в TorchVision. Суммарная ошибка задана в функции `detection_loss()`.
- Графики [первого этапа](resnet50/assets/learning_curves.png) и [продолжения](resnet50/continuation/assets/learning_curves.png), [тестовые иллюстрации](resnet50/continuation/assets/detection.png), [метрики](resnet50/continuation/metrics.json) и [предсказания](resnet50/continuation/predictions.json).
- В `weights/fasterrcnn_resnet50_fpn_v2_coco-dd69338a.pth` хранятся исходные веса, в `resnet50/continuation/weights/aquarium_head.pth` — выбранные веса RPN и RoI-головы, номер эпохи и порядок классов.
- [Подготовка к защите в HTML](study/defense_guide.html) для чтения без интернета и [её исходник](study/defense_guide.md).

## Данные и оценка

Используется экспорт Aquarium Combined v2 raw-1024 из двух аквариумов. Набор уже разделён на 448 обучающих, 127 валидационных и 63 тестовых изображения. Проверено отсутствие точных дубликатов JPEG между этими частями. Рамки YOLO переводятся в координаты углов, а индекс класса увеличивается на единицу, чтобы оставить 0 для фона. Из тестовой разметки пропущены две рамки акул нулевого размера. [Исходный набор Roboflow, CC BY 4.0](https://universe.roboflow.com/brad-dwyer/aquarium-combined) · [Экспорт на Kaggle](https://www.kaggle.com/datasets/slavkoprytula/aquarium-data-cots)

Лучшая эпоха выбирается по mAP@50 на валидации. Затем модель оценивается на тесте. AP рассчитывается для каждого класса при IoU ≥ 0,5 по 101 точке кривой Precision–Recall с ответами модели выше 0,01. Для общих Precision, Recall и F1 используется порог уверенности 0,5. Тестовые иллюстрации выбираются по разнообразию классов разметки.

## Запуск

Из корня CV:

```bash
python -m pip install -r lab3/requirements.txt
python tools/run_lab3.py --resnet50
python tools/run_lab3.py --resnet50 --continue
typst compile --root . lab3/report.typ lab3/report.pdf
```

Данные в `data/aquarium_pretrain/` и исходные веса уже находятся локально. При их отсутствии скрипт скачивает архив Roboflow с зеркала Kaggle и чекпойнт TorchVision. Прогоны автоматически используют CUDA при её наличии. Обучение выполнено на RTX 5060 Ti. Вход — 320 пикселей по короткой стороне с ограничением длинной стороны в 640 пикселей.

Для Colab достаточно загрузить `object_detection_colab.ipynb`. Встроенные результаты видны при открытии. При повторном выполнении ноутбук скачивает набор и исходные веса, обучает модель в два этапа и проверяет выбранные веса на тесте. Для ручной загрузки архива Kaggle предусмотрен `UPLOAD_DATASET`, для скачивания результатов — `DOWNLOAD_RESULTS`.

Для предсказаний выполни в локальном ноутбуке ячейки «Введение», «Датасет и разметка» и «Задание 2. Архитектура и замена выходных слоёв». Затем вызови `restore_model(ROOT / 'resnet50/continuation/weights/aquarium_head.pth')` и предсказывай под `torch.inference_mode()`.

Пересборка Colab — `python tools/make_colab_notebook.py`. Генератор берёт код из `solution.py` и подставляет сохранённые выводы выполненных локальных прогонов. Пересборка HTML из Markdown — `python tools/build_study_guide.py` с установленным Pandoc.
