"""Build the complete Colab notebook with saved outputs from both ResNet runs."""
import json
from pathlib import Path
import re
import textwrap

lab = Path(__file__).resolve().parents[1] / 'lab3'
parts = re.split(r'^# %% (.+)\n', (lab / 'solution.py').read_text(), flags=re.M)
sections = dict(zip(parts[1::2], parts[2::2]))


def saved_outputs(name):
    notebook = json.loads((lab / name).read_text())
    outputs = {}
    for header, cell in zip(notebook['cells'], notebook['cells'][1:]):
        if header['cell_type'] == 'markdown' and cell['cell_type'] == 'code':
            title = ''.join(header['source']).splitlines()[0].removeprefix('## ')
            outputs[title] = cell['outputs']
    return outputs


first = saved_outputs('object_detection_resnet50.ipynb')
continued = saved_outputs('object_detection_resnet50_continued.ipynb')
cells = []


def training_log(outputs):
    return outputs.get('Обучение и выбор весов', outputs.get('Цикл обучения на PyTorch', []))


def markdown(text):
    cells.append({'cell_type': 'markdown', 'metadata': {},
                  'source': textwrap.dedent(text).strip().splitlines(True)})


def code(text, outputs=(), *, scroll=False):
    cells.append({'cell_type': 'code', 'metadata': {'scrolled': True} if scroll else {},
                  'execution_count': None, 'outputs': list(outputs),
                  'source': textwrap.dedent(text).strip().splitlines(True)})


def display_png(filename):
    return f"\ndisplay(NotebookImage(filename=str(ASSETS / {filename!r})))\n"


markdown("""
# Лабораторная № 3. Обнаружение объектов

Чумаков Илья, АТМ-25 · НГТУ · Компьютерное зрение

1. OpenCV на кадре с медузами из Aquarium Combined.
2. Faster R-CNN ResNet-50-FPN v2. Обучение новой головы для семи классов, продолжение с выбранных весов и оценка на отдельной тестовой выборке.

Сохранённые результаты и рисунки можно смотреть сразу. Они получены на RTX 5060 Ti.
Для повторного прогона открой этот файл в Google Colab, выбери GPU и нажми **Среда выполнения → Выполнить всё**.
Датасет и предобученные веса TorchVision скачиваются автоматически. Первый этап сам создаёт чекпойнт для продолжения.
Результаты повторного прогона могут зависеть от устройства и версий PyTorch и TorchVision.

[Aquarium Combined, Roboflow, CC BY 4.0](https://universe.roboflow.com/brad-dwyer/aquarium-combined) ·
[Пример OpenCV из задания](https://www.kaggle.com/code/talhabu/opencv-tutorial-from-basic-to-advanced)
""")
markdown('## Настройки запуска и библиотеки')
setup = sections['Введение']
imports = setup[setup.index('from pathlib'):setup.index('ROOT = Path')]
imports = imports.replace('import sys\n', '').replace('    fasterrcnn_mobilenet_v3_large_320_fpn,\n', '')
config = """
from IPython.display import display, Image as NotebookImage

ROOT = Path('/content/lab3') if Path('/content').is_dir() else Path.cwd() / 'lab3_colab_run'
BASE_RUN = ROOT / 'resnet50'
RUN = BASE_RUN / 'continuation'
ASSETS = RUN / 'assets'
ASSETS.mkdir(parents=True, exist_ok=True)
WEIGHTS = ROOT / 'weights'
WEIGHTS.mkdir(exist_ok=True)
DATA = ROOT / 'data/aquarium_pretrain'
DATASET_URL = 'https://www.kaggle.com/api/v1/datasets/download/slavkoprytula/aquarium-data-cots'

RESNET50 = True
FIRST_EPOCHS = 10
EXTRA_EPOCHS = 8
BATCH_SIZE = 4
FIRST_LR = 0.005
EXTRA_LR = 0.001
"""
config += setup[setup.index('MOMENTUM ='):setup.index('def gallery')]
config = config.replace('MOMENTUM =', "DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')\nMOMENTUM =")
deps = """import importlib.util
import subprocess
import sys

packages = {'cv2': 'opencv-python-headless', 'numpy': 'numpy',
            'matplotlib': 'matplotlib', 'PIL': 'Pillow',
            'torch': 'torch', 'torchvision': 'torchvision'}
missing = [package for module, package in packages.items()
           if importlib.util.find_spec(module) is None]
if missing:
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', *missing])

"""
code(deps + imports + config + setup[setup.index('def gallery'):], first['Введение'])

markdown("""
## Датасет и разметка

Используется готовое разбиение Aquarium Combined на обучение, валидацию и тест.
Если Kaggle не отдаёт архив, скачай [Aquarium Data COTS](https://www.kaggle.com/datasets/slavkoprytula/aquarium-data-cots),
включи `UPLOAD_DATASET` и передай этот ZIP.
""")
code("""UPLOAD_DATASET = False  # @param {type:"boolean"}
if UPLOAD_DATASET and not (DATA / 'data.yaml').exists():
    from google.colab import files as colab_files
    uploaded = colab_files.upload()
    zip_names = [name for name in uploaded if name.lower().endswith('.zip')]
    if len(zip_names) != 1:
        raise ValueError('Выбери один ZIP с Aquarium Combined.')
    (ROOT / 'aquarium.zip').write_bytes(uploaded[zip_names[0]])
    del uploaded
""")
code(sections['Датасет и разметка'], first['Датасет и разметка'])

for title, filenames in {
    'Задание 1. Градиенты, Кэнни и контуры': ['edges.png'],
    'Задание 1. Морфология и побитовые операции': ['morphology.png', 'bitwise.png'],
}.items():
    markdown('## ' + title)
    code(sections[title] + ''.join(display_png(name) for name in filenames), first[title])

title = 'Задание 2. Архитектура и замена выходных слоёв'
markdown("""
## Задание 2. Архитектура ResNet-50-FPN v2

RPN предлагает области. RoI Align получает признаки каждой области, а голова определяет класс и уточняет рамку.
Новый предиктор выдаёт 8 логитов с учётом фона и 32 поправки рамок.
""")
arch = sections[title]
resnet_builder = arch[arch.index('        constructor = fasterrcnn_resnet50_fpn_v2'):arch.index('    else:')]
resnet_builder = textwrap.indent(textwrap.dedent(resnet_builder), '    ')
arch = 'def build_model():\n' + resnet_builder + '\n' + arch[arch.index('    if not pretrained.is_file():'):]
arch = arch.replace("build_model(resnet50=checkpoint.get('resnet50', False))", 'build_model()')
arch = arch.replace("initial_checkpoint = BASE_RUN / 'weights/aquarium_head.pth'\n"
                    "model = restore_model(initial_checkpoint) if CONTINUE else build_model().to(DEVICE)",
                    'model = build_model().to(DEVICE)')
code(arch, first[title], scroll=True)

for title in ('Функция потерь Faster R-CNN', 'Метрики детекции', 'Цикл обучения на PyTorch'):
    markdown('## ' + title)
    code(sections[title], first[title] if title == 'Функция потерь Faster R-CNN' else (),
         scroll=(title == 'Функция потерь Faster R-CNN'))

markdown("""
## Первый этап обучения

Десять эпох с исходных весов COCO и новым предиктором. SGD начинает со скорости 0,005.
Чекпойнт выбирается по максимальному mAP@50 на валидации.
""")
code("""first_checkpoint = BASE_RUN / 'weights/aquarium_head.pth'
first_training = train_stage(model, first_checkpoint, FIRST_EPOCHS, FIRST_LR)
""", training_log(first))

markdown("""
## Продолжение обучения

Ещё восемь эпох с выбранного чекпойнта и новым SGD со скоростью 0,001.
При выборе весов учитывается и результат исходного чекпойнта.
""")
code("""del trainable, predictor, model
random.seed(42)
np.random.seed(42)
torch.manual_seed(42)
loaders = make_loaders()
model = restore_model(first_checkpoint)
checkpoint_path = RUN / 'weights/aquarium_head.pth'
training = train_stage(model, checkpoint_path, EXTRA_EPOCHS, EXTRA_LR,
                       start_checkpoint=first_checkpoint)
best_epoch = training['best_epoch']
best_map50 = training['best_valid_map50']
""", training_log(continued))

markdown("""
## Графики обучения

Сверху первый этап, ниже продолжение с выбранных весов. На графиках показаны обучающий лосс, его компоненты и mAP@50 на валидации.
""")
plot = sections['Графики обучения'].split("\n\nplot_learning_curves(training,", 1)[0].rstrip()
plot += """

plot_learning_curves(first_training, ASSETS / 'learning_curves_initial.png')
plot_learning_curves(training, ASSETS / 'learning_curves.png')
"""
plot += display_png('learning_curves_initial.png') + display_png('learning_curves.png')
code(plot, continued['Графики обучения'])

markdown("""
## Результаты детекции на тесте

Оцениваются выбранные по валидации веса. На рисунке слева разметка, справа предсказания при уверенности от 0,5.
""")
evaluation = """del model
model = restore_model(checkpoint_path)
test_metrics, test_predictions = evaluate(model, 'test')
metrics = {'model': 'fasterrcnn_resnet50_fpn_v2', 'device': str(DEVICE),
           'splits': split_stats, 'class_ids': CLASS_IDS,
           'first_stage': first_training, 'continuation': training, 'test': test_metrics}
(RUN / 'metrics.json').write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + '\\n')
predictions = [
    {'image': image.name, **{key: value.tolist() for key, value in prediction.items()}}
    for image, prediction in zip(datasets['test'].images, test_predictions)
]
(RUN / 'predictions.json').write_text(json.dumps(predictions, indent=2) + '\\n')

"""
test = 'Результаты детекции на тесте'
render = sections[test].replace("print('Метрики, веса и иллюстрации сохранены в', RUN)",
                                "print('Метрики, веса и иллюстрации сохранены.')")
test_outputs = continued[test]
for output in test_outputs:
    if output['output_type'] == 'stream':
        output['text'] = [line if not line.startswith('Метрики, веса и иллюстрации')
                          else 'Метрики, веса и иллюстрации сохранены.\n' for line in output['text']]
code(evaluation + render + display_png('detection.png'), test_outputs)

m = json.loads((lab / 'resnet50/continuation/metrics.json').read_text())
test_metrics = m['test']
markdown(f"""
## Итог сохранённого прогона

На этапе продолжения обучающий лосс снизился с {m['loss_history'][0]['total']:.3f}
до {m['loss_history'][-1]['total']:.3f}. По валидации выбраны веса {m['best_epoch']}-й эпохи,
mAP@50 составил {m['best_valid_map50']:.1%}.

| Тест на 63 изображениях | Значение |
|---|---:|
| mAP@50 | {test_metrics['map50']:.1%} |
| Precision | {test_metrics['precision']:.1%} |
| Recall | {test_metrics['recall']:.1%} |
| F1 | {test_metrics['f1']:.1%} |

Для Precision, Recall и F1 использованы пороги уверенности и IoU по 0,5.
mAP@50 усредняет AP семи классов при IoU ≥ 0,5.
""")

markdown("""
## Скачать результаты повторного прогона

Чтобы скачать графики, метрики, предсказания и выбранный чекпойнт, включи `DOWNLOAD_RESULTS` и выполни ячейку.
""")
code("""DOWNLOAD_RESULTS = False  # @param {type:"boolean"}
if DOWNLOAD_RESULTS:
    result_zip = RUN / 'lab3_results.zip'
    with zipfile.ZipFile(result_zip, 'w', zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(ASSETS.glob('*.png')):
            bundle.write(path, 'assets/' + path.name)
        for name in ('metrics.json', 'predictions.json', 'weights/aquarium_head.pth'):
            bundle.write(RUN / name, name)
    try:
        from google.colab import files as colab_files
    except ImportError:
        from IPython.display import FileLink
        display(FileLink(str(result_zip)))
    else:
        colab_files.download(str(result_zip))
""")

execution_count = 0
for i, cell in enumerate(cells):
    cell['id'] = f'lab3-colab-{i:02d}'
    if cell['cell_type'] == 'code' and cell['outputs']:
        execution_count += 1
        cell['execution_count'] = execution_count

output = lab / 'object_detection_colab.ipynb'
notebook = {'cells': cells, 'nbformat': 4, 'nbformat_minor': 5, 'metadata': {
    'colab': {'name': output.name, 'provenance': []},
    'kernelspec': {'name': 'Python 3', 'language': 'python', 'display_name': 'Python 3'},
    'language_info': {'name': 'python'}, 'accelerator': 'GPU',
}}
output.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + '\n')
print(output)
