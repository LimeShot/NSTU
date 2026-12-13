"""Execute the solution and build a notebook with saved outputs."""
import base64
import contextlib
import io
import json
from pathlib import Path
import re
import sys

root = Path(__file__).resolve().parents[1]
path = root / 'lab3/solution.py'
parts = re.split(r'^# %% (.+)\n', path.read_text(), flags=re.M)
intro = """# Лабораторная работа № 3. Обнаружение объектов

Чумаков Илья, АТМ-25.

1. OpenCV на кадре с медузами: Scharr, Кэнни, контуры, морфология и побитовые операции.
2. Faster R-CNN на Aquarium Combined: новая голова для семи классов, обучение и тестирование.

Ячейки выполняются по порядку. Для локального запуска зависимости указаны в `requirements.txt`.
Полный вывод архитектуры и реализации потерь TorchVision приведён перед циклом обучения.

[Пример OpenCV из задания](https://www.kaggle.com/code/talhabu/opencv-tutorial-from-basic-to-advanced) ·
[Aquarium Combined, Roboflow, CC BY 4.0](https://universe.roboflow.com/brad-dwyer/aquarium-combined)
"""
cells = [{'cell_type': 'markdown', 'metadata': {}, 'source': intro.splitlines(True)}]
namespace = {'__file__': str(path), '__name__': '__main__'}
images = {
    'Задание 1. Градиенты, Кэнни и контуры': ['edges.png'],
    'Задание 1. Морфология и побитовые операции': ['morphology.png', 'bitwise.png'],
    'Графики обучения': ['learning_curves.png'],
    'Результаты детекции на тесте': ['detection.png'],
}
sys_stdout = sys.stdout

for index, (title, source) in enumerate(zip(parts[1::2], parts[2::2])):
    print(title, flush=True)
    cells.append({'cell_type': 'markdown', 'metadata': {}, 'source': ['## ' + title]})
    capture = io.StringIO()

    class Tee:
        def write(self, text):
            capture.write(text)
            return sys_stdout.write(text)

        def flush(self):
            sys_stdout.flush()

    with contextlib.redirect_stdout(Tee()):
        exec(compile(source, str(path), 'exec'), namespace)
    if index == 0:
        source = source.replace(
            "ROOT = Path(__file__).resolve().parent",
            "ROOT = Path.cwd() if (Path.cwd() / 'solution.py').is_file() else Path.cwd() / 'lab3'")
        source = source.replace("RESNET50 = '--resnet50' in sys.argv", f"RESNET50 = {namespace['RESNET50']}")
        source = source.replace("CONTINUE = '--continue' in sys.argv", f"CONTINUE = {namespace['CONTINUE']}")
    outputs = []
    if capture.getvalue():
        outputs.append({'output_type': 'stream', 'name': 'stdout', 'text': capture.getvalue().splitlines(True)})
    if title == 'Графики обучения' and namespace['CONTINUE']:
        initial_plot = namespace['BASE_RUN'] / 'assets/learning_curves.png'
        if initial_plot.is_file():
            cells[-1]['source'].append('\n\nСначала показан первый этап обучения, затем продолжение с выбранных весов.')
            outputs.append({'output_type': 'display_data', 'metadata': {}, 'data': {
                'image/png': base64.b64encode(initial_plot.read_bytes()).decode(),
                'text/plain': ['График первого этапа'],
            }})
            source += ('\nfrom IPython.display import display, Image as NotebookImage\n'
                       "display(NotebookImage(filename=str(BASE_RUN / 'assets/learning_curves.png')))\n")
    for filename in images.get(title, []):
        asset = namespace['ASSETS'] / filename
        outputs.append({'output_type': 'display_data', 'metadata': {}, 'data': {
            'image/png': base64.b64encode(asset.read_bytes()).decode(),
            'text/plain': [filename],
        }})
        source += ('\nfrom IPython.display import display, Image as NotebookImage\n'
                   f"display(NotebookImage(filename=str(ASSETS / '{filename}')))\n")
    metadata = {'scrolled': True} if title in {
        'Задание 2. Архитектура и замена выходных слоёв',
        'Функция потерь Faster R-CNN',
    } else {}
    cells.append({'cell_type': 'code', 'metadata': metadata, 'execution_count': index + 1,
                  'source': source.splitlines(True), 'outputs': outputs})

m = namespace['metrics']
test = m['test']
backbone = 'ResNet-50' if namespace['RESNET50'] else 'MobileNetV3-Large'
notes = f"""## Итог

Средний лосс обучения снизился с {m['loss_history'][0]['total']:.3f}
до {m['loss_history'][-1]['total']:.3f}. Лучший результат на валидации получен
на {m['best_epoch']}-й эпохе (mAP@50 = {m['best_valid_map50']:.1%}).

| Тест, {m['splits']['test']['images']} изображений | Значение |
|---|---:|
| mAP@50 | {test['map50']:.1%} |
| Precision | {test['precision']:.1%} |
| Recall | {test['recall']:.1%} |
| F1 | {test['f1']:.1%} |

Для Precision, Recall и F1 фиксированы пороги confidence ≥ {m['score_threshold']}
и IoU ≥ {m['iou_threshold']}. mAP@50 усредняет AP семи классов при IoU ≥ {m['iou_threshold']};
AP использует ранжирование по уверенности.

Использованы PyTorch для цикла обучения и TorchVision для Faster R-CNN.
{backbone} и FPN заморожены. RPN и RoI-голова обучаются.
Новый предиктор выдаёт 8 логитов (фон и 7 классов Aquarium) и 32 поправки рамок.
Для повторного использования весов вызови `restore_model(RUN / 'weights/aquarium_head.pth')`.
"""
cells.append({'cell_type': 'markdown', 'metadata': {}, 'source': notes.splitlines(True)})
notebook = {'cells': cells, 'metadata': {
    'kernelspec': {'display_name': 'Python 3', 'language': 'python', 'name': 'python3'},
    'language_info': {'name': 'python', 'version': m['versions']['python']},
}, 'nbformat': 4, 'nbformat_minor': 5}
for i, cell in enumerate(cells):
    cell['id'] = f'lab3-{i:02d}'
name = 'object_detection_resnet50' if namespace['RESNET50'] else 'object_detection'
if namespace['CONTINUE']:
    name += '_continued'
(root / 'lab3' / (name + '.ipynb')).write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + '\n')
print('Ноутбук с результатами сохранён.')
