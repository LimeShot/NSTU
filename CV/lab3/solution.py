# %% Введение
"""Лабораторная 3. Запуск: python lab3/solution.py (из корня CV)."""
from pathlib import Path
import json
import random
import sys
import ast
import inspect
import hashlib
import shutil
import urllib.request
import zipfile
import cv2
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import torch
import torchvision
from PIL import Image
from torchvision.transforms.functional import to_tensor
from torchvision.models.detection import (
    FasterRCNN_ResNet50_FPN_V2_Weights,
    fasterrcnn_mobilenet_v3_large_320_fpn,
    fasterrcnn_resnet50_fpn_v2,
)
from torchvision.models.detection.faster_rcnn import FastRCNNPredictor
from torchvision.models.detection.roi_heads import fastrcnn_loss
from torchvision.models.detection.rpn import RegionProposalNetwork
from torchvision.ops import box_iou
from torch.utils.data import DataLoader, Dataset

ROOT = Path(__file__).resolve().parent
CONTINUE = '--continue' in sys.argv
RESNET50 = '--resnet50' in sys.argv
BASE_RUN = ROOT / 'resnet50' if RESNET50 else ROOT
RUN = BASE_RUN / 'continuation' if CONTINUE else BASE_RUN
ASSETS = RUN / 'assets'
ASSETS.mkdir(exist_ok=True, parents=True)
WEIGHTS = ROOT / 'weights'
WEIGHTS.mkdir(exist_ok=True)
DATA = ROOT / 'data/aquarium_pretrain'
DATASET_URL = 'https://www.kaggle.com/api/v1/datasets/download/slavkoprytula/aquarium-data-cots'
PRETRAINED_URL = 'https://download.pytorch.org/models/fasterrcnn_mobilenet_v3_large_320_fpn-907ea3f9.pth'
DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
EPOCHS = 10
BATCH_SIZE = 4
LEARNING_RATE = 0.005
if CONTINUE:
    EPOCHS = 8 if RESNET50 else 12
    LEARNING_RATE = 0.001 if RESNET50 else 0.0015
MOMENTUM = 0.9
IOU_THRESHOLD = 0.5
SCORE_THRESHOLD = 0.5
MIN_SCORE = 0.01
random.seed(42)
np.random.seed(42)
torch.manual_seed(42)
torch.set_num_threads(4)
print(f'Устройство: {DEVICE}. PyTorch {torch.__version__}, TorchVision {torchvision.__version__}.')

def gallery(items, filename, cols=3):
    rows = (len(items) + cols - 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(12, rows * 3.4), squeeze=False)
    for ax in axes.flat:
        ax.axis('off')
    for ax, (name, im) in zip(axes.flat, items):
        ax.imshow(im, cmap='gray' if im.ndim == 2 else None,
                  vmin=0 if im.ndim == 2 else None, vmax=255 if im.ndim == 2 else None)
        ax.set_title(name, fontsize=11)
    fig.tight_layout()
    fig.savefig(ASSETS / filename, dpi=140, bbox_inches='tight')
    plt.close(fig)

# %% Датасет и разметка
def prepare_inputs():
    if not (DATA / 'data.yaml').is_file():
        archive = ROOT / 'aquarium.zip'
        if not archive.exists():
            print('Скачивание Aquarium Combined (~67 МБ)...', flush=True)
            partial = archive.with_suffix('.part')
            with urllib.request.urlopen(DATASET_URL, timeout=120) as response, partial.open('wb') as output:
                shutil.copyfileobj(response, output)
            if not zipfile.is_zipfile(partial):
                raise ValueError('Сервер не вернул ZIP с Aquarium Combined.')
            partial.replace(archive)
        with zipfile.ZipFile(archive) as dataset_archive:
            dataset_archive.extractall(DATA.parent)

prepare_inputs()
# В этом экспорте Roboflow поле names записано как список в одной строке.
class_names = next(line.partition(':')[2].strip() for line in (DATA / 'data.yaml').read_text().splitlines()
                   if line.startswith('names:'))
CLASS_NAMES = ('background', *ast.literal_eval(class_names))
CLASS_IDS = {name: index for index, name in enumerate(CLASS_NAMES) if index > 0}


class AquariumDataset(Dataset):
    def __init__(self, split):
        self.images = sorted((DATA / split / 'images').glob('*.jpg'))
        self.annotations = []
        self.skipped_boxes = 0
        for image in self.images:
            annotation = DATA / split / 'labels' / image.with_suffix('.txt').name
            objects = []
            for line in annotation.read_text().splitlines():
                class_id, x, y, width, height = line.split()
                label = int(class_id) + 1  # YOLO 0–6 → TorchVision 1–7.
                if not 0 < label < len(CLASS_NAMES):
                    raise ValueError(f'Некорректный класс {label} в {annotation}')
                x, y, width, height = map(float, (x, y, width, height))
                if width <= 0 or height <= 0:
                    self.skipped_boxes += 1
                    continue
                objects.append((label, x, y, width, height))
            self.annotations.append(objects)

    def __len__(self):
        return len(self.images)

    def __getitem__(self, index):
        with Image.open(self.images[index]) as source:
            image = source.convert('RGB')
        width, height = image.size
        boxes, labels = [], []
        for label, x, y, box_width, box_height in self.annotations[index]:
            x1 = max(0, (x - box_width / 2) * width)
            y1 = max(0, (y - box_height / 2) * height)
            x2 = min(width, (x + box_width / 2) * width)
            y2 = min(height, (y + box_height / 2) * height)
            if not (x2 > x1 and y2 > y1):
                raise ValueError(f'Вырожденная рамка в {self.images[index]}')
            boxes.append([x1, y1, x2, y2])
            labels.append(label)
        return to_tensor(image), {
            'boxes': torch.tensor(boxes, dtype=torch.float32).reshape(-1, 4),
            'labels': torch.tensor(labels, dtype=torch.int64),
        }


datasets = {split: AquariumDataset(split) for split in ('train', 'valid', 'test')}
expected_sizes = {'train': 448, 'valid': 127, 'test': 63}
assert {split: len(dataset) for split, dataset in datasets.items()} == expected_sizes
split_stats = {}
seen_images = set()
for split, dataset in datasets.items():
    hashes = {hashlib.sha256(image.read_bytes()).digest() for image in dataset.images}
    assert not (hashes & seen_images), f'Дубликат изображения между выборками: {split}'
    seen_images.update(hashes)
    counts = dict.fromkeys(CLASS_IDS, 0)
    for annotation in dataset.annotations:
        for label, *_ in annotation:
            counts[CLASS_NAMES[label]] += 1
    split_stats[split] = {'images': len(dataset), 'boxes': sum(counts.values()),
                         'skipped_boxes': dataset.skipped_boxes, 'per_class': counts}
    print(f'{split}: {len(dataset)} изображений, {sum(counts.values())} рамок. {counts}')
    if dataset.skipped_boxes:
        print(f'Пропущено рамок с неположительным размером: {dataset.skipped_boxes}.')

# %% Задание 1. Градиенты, Кэнни и контуры
train_data = datasets['train']
example_index = next(i for i, objects in enumerate(train_data.annotations)
                     if any(label == CLASS_IDS['jellyfish'] for label, *_ in objects))
example_path = train_data.images[example_index]
img = cv2.imread(str(example_path))
print('Кадр для OpenCV:', example_path.name)
assert img is not None
rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
# В примере названия переменных sobel_x/y, но фактически используется Scharr.
gx = cv2.Scharr(gray, cv2.CV_64F, 1, 0)
gy = cv2.Scharr(gray, cv2.CV_64F, 0, 1)
magnitude = cv2.normalize(np.hypot(gx, gy), None, 0, 255, cv2.NORM_MINMAX, cv2.CV_8U)
blurred = cv2.GaussianBlur(gray, (5, 5), 0)
edges = cv2.Canny(blurred, 100, 200)
_, contour_binary = cv2.threshold(gray, 50, 255, cv2.THRESH_BINARY)
contours, hierarchy = cv2.findContours(contour_binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
contour_image = cv2.drawContours(rgb.copy(), contours, -1, (0, 255, 0), 1)
gallery([('Original', rgb), ('Scharr X', cv2.convertScaleAbs(gx)),
         ('Scharr Y', cv2.convertScaleAbs(gy)), ('Gradient magnitude', magnitude),
         ('Canny 100 / 200', edges), ('Contours, threshold 50', contour_image)], 'edges.png')
print(f'Контуров при пороге 50: {len(contours)}. Это границы областей изображения.')

# %% Задание 1. Морфология и побитовые операции
_, binary = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)
kernel = np.ones((5, 5), np.uint8)
morphology = {
    'Binary 127': binary,
    'Dilation': cv2.dilate(binary, kernel),
    'Erosion': cv2.erode(binary, kernel),
    'Opening': cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel),
    'Closing': cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel),
}
gallery(list(morphology.items()), 'morphology.png')
mask = np.zeros(gray.shape, np.uint8)
cv2.rectangle(mask, (100, 100), (300, 300), 255, -1)
mask_inv = cv2.bitwise_not(mask)
masked_and = cv2.bitwise_and(rgb, rgb, mask=mask)
masked_or = cv2.bitwise_or(rgb, rgb, mask=mask)
masked_xor = cv2.bitwise_xor(rgb, rgb, mask=mask)
outside = cv2.bitwise_and(rgb, rgb, mask=mask_inv)
gallery([('Original', rgb), ('AND (image, image)', masked_and),
         ('OR (image, image)', masked_or), ('XOR (image, image)', masked_xor),
         ('NOT mask', mask_inv), ('AND with inverse mask', outside)], 'bitwise.png')
# Особенность исходного примера: оба операнда одинаковы.
assert np.array_equal(masked_and, masked_or)
assert not masked_xor.any()
assert np.array_equal(cv2.bitwise_or(masked_and, outside), rgb)
assert set(np.unique(edges)) <= {0, 255}
for result in morphology.values():
    assert result.shape == gray.shape and set(np.unique(result)) <= {0, 255}
print('Проверки пройдены. Image Transformation пропущен по условию.')

# %% Задание 2. Архитектура и замена выходных слоёв
def build_model(resnet50=RESNET50):
    if resnet50:
        constructor = fasterrcnn_resnet50_fpn_v2
        url = FasterRCNN_ResNet50_FPN_V2_Weights.DEFAULT.url
        pretrained = WEIGHTS / url.rsplit('/', 1)[-1]
        hash_prefix = 'dd69338a'
    else:
        constructor = fasterrcnn_mobilenet_v3_large_320_fpn
        url = PRETRAINED_URL
        pretrained = WEIGHTS / 'pretrained.pth'
        hash_prefix = '907ea3f9'

    if not pretrained.is_file():
        print(f'Скачивание исходных весов {constructor.__name__}...', flush=True)
        torch.hub.download_url_to_file(url, str(pretrained), hash_prefix=hash_prefix)
    model = constructor(weights=None, weights_backbone=None,
                        min_size=320, max_size=640, box_score_thresh=MIN_SCORE)
    weights = torch.load(pretrained, map_location='cpu', weights_only=True)
    model.load_state_dict(weights)
    in_features = model.roi_heads.box_predictor.cls_score.in_features
    model.roi_heads.box_predictor = FastRCNNPredictor(in_features, len(CLASS_NAMES))
    model.backbone.requires_grad_(False)
    return model


def restore_model(checkpoint_path):
    checkpoint = torch.load(checkpoint_path, map_location='cpu', weights_only=True)
    if tuple(checkpoint['classes']) != CLASS_NAMES:
        raise ValueError('Классы весов не совпадают с классами Aquarium Combined.')
    model = build_model(resnet50=checkpoint.get('resnet50', False))
    model.rpn.load_state_dict(checkpoint['rpn'])
    model.roi_heads.load_state_dict(checkpoint['roi_heads'])
    return model.to(DEVICE).eval()


initial_checkpoint = BASE_RUN / 'weights/aquarium_head.pth'
model = restore_model(initial_checkpoint) if CONTINUE else build_model().to(DEVICE)
print(model)
print('Классы:', dict(enumerate(CLASS_NAMES)))
predictor = model.roi_heads.box_predictor
print(f'Размеры выхода: {predictor.cls_score.out_features} логитов и '
      f'{predictor.bbox_pred.out_features} поправки для рамок.')
trainable = [parameter for parameter in model.parameters() if parameter.requires_grad]
total_parameters = sum(parameter.numel() for parameter in model.parameters())
trainable_parameters = sum(parameter.numel() for parameter in trainable)
print(f'Всего параметров: {total_parameters:,}. Обучаемых: {trainable_parameters:,}.')

# %% Функция потерь Faster R-CNN
def detection_loss(losses):
    """Суммарный лосс из четырёх тензоров, возвращённых model(images, targets)."""
    return (losses['loss_classifier'] + losses['loss_box_reg']
            + losses['loss_objectness'] + losses['loss_rpn_box_reg'])


print('Лосс RoI Heads (TorchVision):')
print(inspect.getsource(fastrcnn_loss))
print('Лосс RPN (TorchVision):')
print(inspect.getsource(RegionProposalNetwork.compute_loss))

# %% Метрики детекции
def collate_batch(batch):
    images, targets = zip(*batch)
    return list(images), list(targets)


def make_loaders():
    return {
        split: DataLoader(dataset, batch_size=BATCH_SIZE, shuffle=(split == 'train'),
                          collate_fn=collate_batch, generator=torch.Generator().manual_seed(42))
        for split, dataset in datasets.items()
    }


loaders = make_loaders()


@torch.inference_mode()
def collect_detections(model, split):
    model.eval()
    predictions = []
    ranked = {name: [] for name in CLASS_IDS}
    for images, batch_targets in loaders[split]:
        batch_predictions = model([image.to(DEVICE) for image in images])
        for target, prediction in zip(batch_targets, batch_predictions):
            prediction = {key: value.cpu() for key, value in prediction.items()}
            predictions.append(prediction)
            for name, label in CLASS_IDS.items():
                truth = target['boxes'][target['labels'] == label]
                same_class = prediction['labels'] == label
                scores = prediction['scores'][same_class]
                overlaps = box_iou(prediction['boxes'][same_class], truth).numpy()
                for index in scores.argsort(descending=True, stable=True).tolist():
                    ious = overlaps[index]
                    hit = bool(np.any(ious >= IOU_THRESHOLD))
                    if hit:
                        overlaps[:, ious.argmax()] = -1  # Рамка разметки уже занята.
                    ranked[name].append((scores[index].item(), hit))
    return ranked, predictions


def score_detections(ranked, split, threshold=SCORE_THRESHOLD):
    per_class = {}
    for name, matches in ranked.items():
        target_count = split_stats[split]['per_class'][name]
        matches.sort(key=lambda entry: entry[0], reverse=True)
        hits = [hit for _, hit in matches]
        cumulative_hits = np.cumsum(hits)
        recalls = cumulative_hits / max(target_count, 1)
        precisions = cumulative_hits / np.arange(1, len(hits) + 1)
        ap50 = float(np.mean([np.max(precisions[recalls >= point], initial=0)
                             for point in np.linspace(0, 1, 101)])) if target_count else None
        selected = [hit for score, hit in matches if score >= threshold]
        tp = sum(selected)
        per_class[name] = {'ap50': ap50, 'targets': target_count, 'tp': tp,
                           'fp': len(selected) - tp, 'fn': target_count - tp}

    tp, fp, fn = (sum(result[key] for result in per_class.values()) for key in ('tp', 'fp', 'fn'))
    summary = {
        'map50': float(np.mean([row['ap50'] for row in per_class.values() if row['ap50'] is not None])),
        'precision': tp / max(tp + fp, 1),
        'recall': tp / max(tp + fn, 1),
        'f1': 2 * tp / max(2 * tp + fp + fn, 1),
        'tp': tp, 'fp': fp, 'fn': fn, 'per_class': per_class,
    }
    return summary


def evaluate(model, split):
    ranked, predictions = collect_detections(model, split)
    return score_detections(ranked, split, SCORE_THRESHOLD), predictions


# %% Цикл обучения на PyTorch
def train_one_epoch(model, optimizer):
    model.train()
    model.backbone.eval()
    history = []
    for images, targets in loaders['train']:
        images = [image.to(DEVICE) for image in images]
        targets = [{key: value.to(DEVICE) for key, value in target.items()} for target in targets]

        optimizer.zero_grad(set_to_none=True)
        losses = model(images, targets)
        loss = detection_loss(losses)
        loss.backward()
        optimizer.step()

        history.append({key: value.item() for key, value in {**losses, 'total': loss}.items()})
    return {key: float(np.mean([batch[key] for batch in history])) for key in history[0]}


def train_stage(model, checkpoint_path, epochs, learning_rate, start_checkpoint=None):
    parameters = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.SGD(parameters, lr=learning_rate, momentum=MOMENTUM, weight_decay=0.0005)
    scheduler = torch.optim.lr_scheduler.MultiStepLR(optimizer, milestones=[6, 8], gamma=0.3)
    loss_history = []
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_checkpoint = checkpoint_path.with_suffix('.tmp')
    initial_epoch = 0
    initial_map50 = None
    best_epoch = 0
    best_map50 = -1
    if start_checkpoint is not None:
        initial_epoch = torch.load(start_checkpoint, map_location='cpu', weights_only=True)['epoch']
        baseline_valid, _ = evaluate(model, 'valid')
        initial_map50 = baseline_valid['map50']
        best_epoch, best_map50 = initial_epoch, initial_map50
        shutil.copyfile(start_checkpoint, temporary_checkpoint)
        print(f'Старт с эпохи {initial_epoch}, valid mAP@50 {best_map50:.4f}.', flush=True)

    for epoch in range(initial_epoch + 1, initial_epoch + epochs + 1):
        epoch_metrics = train_one_epoch(model, optimizer)
        if not np.isfinite(epoch_metrics['total']):
            raise FloatingPointError(f'Неконечный лосс на эпохе {epoch}.')
        valid_metrics, _ = evaluate(model, 'valid')
        valid_map50 = valid_metrics['map50']
        loss_history.append({'epoch': epoch, **epoch_metrics, 'valid_map50': valid_map50,
                             'lr': optimizer.param_groups[0]['lr']})
        if valid_map50 > best_map50:
            best_map50, best_epoch = valid_map50, epoch
            torch.save({'classes': CLASS_NAMES, 'epoch': epoch, 'resnet50': RESNET50,
                        'rpn': model.rpn.state_dict(), 'roi_heads': model.roi_heads.state_dict()},
                       temporary_checkpoint)
        print(f"Эпоха {epoch:2}/{initial_epoch + epochs} | train loss {epoch_metrics['total']:.4f} | "
              f"cls {epoch_metrics['loss_classifier']:.4f} | box {epoch_metrics['loss_box_reg']:.4f} | "
              f"RPN obj {epoch_metrics['loss_objectness']:.4f} | RPN box {epoch_metrics['loss_rpn_box_reg']:.4f} | "
              f'valid mAP@50 {valid_map50:.4f}', flush=True)
        scheduler.step()

    temporary_checkpoint.replace(checkpoint_path)
    return {
        'loss_history': loss_history, 'best_epoch': best_epoch, 'best_valid_map50': best_map50,
        'initial_epoch': initial_epoch, 'initial_valid_map50': initial_map50,
    }


# %% Обучение и выбор весов
checkpoint_path = RUN / 'weights/aquarium_head.pth'
training = train_stage(model, checkpoint_path, EPOCHS, LEARNING_RATE,
                       start_checkpoint=initial_checkpoint if CONTINUE else None)
loss_history = training['loss_history']
best_epoch = training['best_epoch']
best_map50 = training['best_valid_map50']

# %% Загрузка лучших весов и тестирование
del trainable, predictor, model
model = restore_model(checkpoint_path)
test_metrics, test_predictions = evaluate(model, 'test')
metrics = {
    'dataset': 'Aquarium Combined v2 raw-1024', 'class_ids': CLASS_IDS,
    'model': 'fasterrcnn_resnet50_fpn_v2' if RESNET50 else 'fasterrcnn_mobilenet_v3_large_320_fpn',
    'min_size': 320, 'max_size': 640,
    'splits': split_stats, 'opencv_image': example_path.name, 'seed': 42,
    'device': str(DEVICE), 'epochs': EPOCHS, 'batch_size': BATCH_SIZE,
    'lr': LEARNING_RATE, 'momentum': MOMENTUM, 'steps': EPOCHS * len(loaders['train']),
    'score_threshold': SCORE_THRESHOLD, 'iou_threshold': IOU_THRESHOLD, 'min_score': MIN_SCORE,
    'best_epoch': best_epoch, 'best_valid_map50': best_map50, 'test': test_metrics,
    'loss_history': loss_history, 'total_parameters': total_parameters,
    'trainable_parameters': trainable_parameters,
    'versions': {'python': sys.version.split()[0], 'torch': torch.__version__,
                 'torchvision': torchvision.__version__, 'opencv': cv2.__version__, 'numpy': np.__version__},
}

if CONTINUE:
    baseline_test, _ = evaluate(restore_model(initial_checkpoint), 'test')
    metrics['baseline'] = {
        'epoch': training['initial_epoch'], 'valid_map50': training['initial_valid_map50'], 'test': baseline_test,
    }

(RUN / 'metrics.json').write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + '\n')
predictions = [
    {'image': image.name, **{key: value.tolist() for key, value in prediction.items()}}
    for image, prediction in zip(datasets['test'].images, test_predictions)
]
(RUN / 'predictions.json').write_text(json.dumps(predictions, indent=2) + '\n')

# %% Графики обучения
def plot_learning_curves(training, output):
    loss_history = training['loss_history']
    best_epoch = training['best_epoch']
    epochs = [row['epoch'] for row in loss_history]
    fig = plt.figure(figsize=(8.8, 5.6), layout='constrained')
    panels = fig.add_gridspec(2, 2)
    loss_axis = fig.add_subplot(panels[0, 0])
    valid_axis = fig.add_subplot(panels[0, 1])
    component_axis = fig.add_subplot(panels[1, :])
    loss_axis.plot(epochs, [row['total'] for row in loss_history], 'o-', color='#136c66')
    loss_axis.set(title='Суммарный лосс', ylabel='Среднее по батчам')
    components = {'loss_classifier': 'Класс RoI', 'loss_box_reg': 'Рамка RoI',
                  'loss_objectness': 'Объект RPN', 'loss_rpn_box_reg': 'Рамка RPN'}
    for key, label in components.items():
        component_axis.plot(epochs, [row[key] for row in loss_history], 'o-', label=label)
    component_axis.set_title('Компоненты лосса')
    component_axis.legend(fontsize=9, ncols=2)
    valid_axis.plot(epochs, [row['valid_map50'] * 100 for row in loss_history], 'o-', color='#2166ac')
    if training['initial_valid_map50'] is not None:
        valid_axis.axhline(training['initial_valid_map50'] * 100, linestyle=':', color='#555555',
                           label=f"Эпоха {training['initial_epoch']} (старт)")
    if best_epoch in epochs:
        valid_axis.axvline(best_epoch, linestyle='--', color='#555555', label='Лучшая эпоха')
    valid_axis.set(title='Валидация', ylabel='mAP@50, %')
    valid_axis.legend(fontsize=8)
    for axis in (loss_axis, component_axis, valid_axis):
        axis.set(xlabel='Эпоха', xticks=epochs)
        axis.grid(alpha=0.25)
    fig.savefig(output, dpi=160, bbox_inches='tight')
    plt.close(fig)


plot_learning_curves(training, ASSETS / 'learning_curves.png')

# %% Результаты детекции на тесте
print(f'Лучшие веса: эпоха {best_epoch}, valid mAP@50 {best_map50:.3f}.')
print(f"Тест: mAP@50 {test_metrics['map50']:.3f}, Precision {test_metrics['precision']:.3f}, "
      f"Recall {test_metrics['recall']:.3f}, F1 {test_metrics['f1']:.3f}.")
for name, row in test_metrics['per_class'].items():
    print(f"{name:10} AP@50 {row['ap50']:.3f} | GT {row['targets']:3} | "
          f"TP {row['tp']:3} | FP {row['fp']:3} | FN {row['fn']:3}")


def draw_detections(original, boxes, labels, color, scores=None):
    canvas = original.copy()
    for i, (box, label) in enumerate(zip(boxes, labels)):
        x1, y1, x2, y2 = box.round().int().tolist()
        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 3)
        text = CLASS_NAMES[label]
        if scores is not None:
            text += f' {scores[i]:.2f}'
        font = cv2.FONT_HERSHEY_SIMPLEX
        baseline = max(y1 - 4, 17)
        cv2.putText(canvas, text, (x1, baseline), font, 0.6, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(canvas, text, (x1, baseline), font, 0.6, color, 2, cv2.LINE_AA)
    return canvas


test_data = datasets['test']
# Три примера с разными классами по GT. Предсказания при выборе не используются.
image_classes = [{label for label, *_ in objects} for objects in test_data.annotations]
remaining = set(CLASS_IDS.values())
example_indices = []
for _ in range(3):
    index = max((i for i in range(len(test_data)) if i not in example_indices),
                key=lambda i: len(image_classes[i] & remaining))
    example_indices.append(index)
    remaining -= image_classes[index]

items = []
for index in example_indices:
    image, target = test_data[index]
    original = image.mul(255).round().byte().permute(1, 2, 0).numpy()
    prediction = test_predictions[index]
    keep = prediction['scores'] >= SCORE_THRESHOLD
    name = test_data.images[index].name.split('.rf.')[0]
    items.extend([
        (f'{name} · разметка',
         draw_detections(original, target['boxes'], target['labels'], (70, 235, 95))),
        ('Предсказание',
         draw_detections(original, prediction['boxes'][keep], prediction['labels'][keep],
                         (255, 104, 85), prediction['scores'][keep])),
    ])
gallery(items, 'detection.png', cols=2)
print('Метрики, веса и иллюстрации сохранены в', RUN)
