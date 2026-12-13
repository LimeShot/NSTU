"""Compare resolution and confidence thresholds on the fixed ResNet-50 checkpoint."""
import json
from pathlib import Path
import re
import sys

lab = Path(__file__).resolve().parents[1] / 'lab3'
source = lab / 'solution.py'
parts = re.split(r'^# %% (.+)\n', source.read_text(), flags=re.M)
sections = dict(zip(parts[1::2], parts[2::2]))
namespace = {'__file__': str(source), '__name__': '__main__'}

# Reuse the dataset, checkpoint loading and metrics from the laboratory.
setup = sections['Введение'].replace("RESNET50 = '--resnet50' in sys.argv", 'RESNET50 = True')
setup = setup.replace('BATCH_SIZE = 4', 'BATCH_SIZE = 2')
architecture = sections['Задание 2. Архитектура и замена выходных слоёв']
for cell in (setup, sections['Датасет и разметка'],
             architecture.split('\ninitial_checkpoint = ', 1)[0], sections['Метрики детекции']):
    exec(compile(cell, str(source), 'exec'), namespace)

checkpoint = lab / 'resnet50/continuation/weights/aquarium_head.pth'
model = namespace['restore_model'](checkpoint)
collect_detections = namespace['collect_detections']
score_detections = namespace['score_detections']

resolutions = (320, 512, 640)
thresholds = [step / 20 for step in range(1, 20)]
output = lab / 'resnet50/experiments/resolution_threshold'


def finetune_512():
    """Adapt the RPN and RoI heads to the larger input, then select on validation."""
    sweep = json.loads((output / 'metrics.json').read_text())
    baseline = sweep['selected']['baseline']
    baseline_recall = baseline['validation']['recall']
    run = output / 'finetuned_512'
    run.mkdir(parents=True, exist_ok=True)
    definitions = sections['Функция потерь Faster R-CNN'].split("\nprint('Лосс RoI Heads", 1)[0]
    plotter = sections['Графики обучения'].split('\n\nplot_learning_curves(training,', 1)[0]
    for cell in (definitions, sections['Цикл обучения на PyTorch'], plotter):
        exec(compile(cell, str(source), 'exec'), namespace)

    size = 512
    epochs = 4
    lr = 0.001
    model.transform.min_size = (size,)
    model.transform.max_size = size * 2
    candidate = run / 'weights/aquarium_head.pth'
    training = namespace['train_stage'](model, candidate, epochs, lr, start_checkpoint=checkpoint)
    namespace['plot_learning_curves'](training, run / 'learning_curves.png')
    best_model = namespace['restore_model'](candidate)
    best_model.transform.min_size = (size,)
    best_model.transform.max_size = size * 2
    ranked, _ = collect_detections(best_model, 'valid')
    validation = {t: score_detections(ranked, 'valid', t) for t in thresholds}
    choices = {
        'threshold_0_5': 0.5,
        'best_f1': max(thresholds, key=lambda t: validation[t]['f1']),
    }
    meets_recall = [t for t in thresholds if validation[t]['recall'] >= baseline_recall]
    if meets_recall:
        choices['best_precision_at_baseline_recall'] = max(
            meets_recall, key=lambda t: (validation[t]['precision'], validation[t]['recall']))
    print(f'Пороги после дообучения выбраны на валидации: {choices}', flush=True)

    ranked_test, _ = collect_detections(best_model, 'test')
    results = {}
    for name, threshold in choices.items():
        test = score_detections(ranked_test, 'test', threshold)
        results[name] = {'threshold': threshold, 'validation': validation[threshold], 'test': test}
        print(f"{name}: confidence {threshold}, test mAP@50 {test['map50']:.4f}, "
              f"Precision {test['precision']:.4f}, Recall {test['recall']:.4f}, F1 {test['f1']:.4f}",
              flush=True)

    metrics = {'initial_checkpoint': str(checkpoint.relative_to(lab)),
               'checkpoint': str(candidate.relative_to(lab)), 'min_size': size, 'max_size': size * 2,
               'device': str(namespace['DEVICE']), 'epochs': epochs, 'lr': lr,
               'batch_size': namespace['BATCH_SIZE'], 'target_iou': namespace['IOU_THRESHOLD'],
               'training': training, 'baseline_320': baseline, 'validation_sweep': validation,
               'selected': results}
    (run / 'metrics.json').write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + '\n')
    print(f'Дообучение сохранено в {run}')


if '--finetune' in sys.argv:
    finetune_512()
    sys.exit(0)

validation = {}
for size in resolutions:
    model.transform.min_size = (size,)
    model.transform.max_size = size * 2
    ranked, _ = collect_detections(model, 'valid')
    scores = {threshold: score_detections(ranked, 'valid', threshold) for threshold in thresholds}
    validation[size] = scores
    print(f"Валидация {size} px: mAP@50 {scores[0.5]['map50']:.4f}, "
          f"Precision {scores[0.5]['precision']:.4f}, Recall {scores[0.5]['recall']:.4f}, "
          f"F1 {scores[0.5]['f1']:.4f} при пороге 0,5.", flush=True)

candidates = [(size, threshold) for size in resolutions for threshold in thresholds]
baseline_recall = validation[320][0.5]['recall']


def val_score(config, metric):
    size, threshold = config
    return validation[size][threshold][metric]


choices = {
    'baseline': (320, 0.5),
    'best_map50': (max(resolutions, key=lambda size: validation[size][0.5]['map50']), 0.5),
    'best_f1': max(candidates, key=lambda config: (val_score(config, 'f1'), val_score(config, 'map50'))),
    'best_precision_at_baseline_recall': max(
        (config for config in candidates if val_score(config, 'recall') >= baseline_recall),
        key=lambda config: (val_score(config, 'precision'), val_score(config, 'recall')),
    ),
}
print(f'Выбрано по валидации: {choices}', flush=True)

test_rankings = {}
for size in sorted({size for size, _ in choices.values()}):
    model.transform.min_size = (size,)
    model.transform.max_size = size * 2
    ranked, _ = collect_detections(model, 'test')
    test_rankings[size] = ranked

results = {}
for name, (size, threshold) in choices.items():
    test = score_detections(test_rankings[size], 'test', threshold)
    results[name] = {'min_size': size, 'max_size': size * 2, 'threshold': threshold,
                     'validation': validation[size][threshold], 'test': test}
    print(f"{name}: {size} px, confidence {threshold}, test mAP@50 {test['map50']:.4f}, "
          f"Precision {test['precision']:.4f}, Recall {test['recall']:.4f}, F1 {test['f1']:.4f}",
          flush=True)

output.mkdir(parents=True, exist_ok=True)
metrics = {'checkpoint': str(checkpoint.relative_to(lab)), 'device': str(namespace['DEVICE']),
           'batch_size': namespace['BATCH_SIZE'], 'target_iou': namespace['IOU_THRESHOLD'],
           'validation_sweep': validation, 'selected': results}
(output / 'metrics.json').write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + '\n')

plt = namespace['plt']
fig, (map_axis, curve_axis) = plt.subplots(1, 2, figsize=(10, 4), layout='constrained')
map_axis.plot(resolutions, [validation[size][0.5]['map50'] * 100 for size in resolutions], 'o-')
map_axis.set(xlabel='Короткая сторона входа, px', ylabel='mAP@50, %', xticks=resolutions)
for size in resolutions:
    scores = validation[size]
    curve_axis.plot([scores[t]['recall'] * 100 for t in thresholds],
                    [scores[t]['precision'] * 100 for t in thresholds], 'o-', ms=3, label=f'{size} px')
curve_axis.axvline(baseline_recall * 100, color='#666666', linestyle=':', label='Полнота при 320 px и 0,5')
curve_axis.set(xlabel='Recall, %', ylabel='Precision, %')
curve_axis.legend(fontsize=8)
for axis in (map_axis, curve_axis):
    axis.grid(alpha=0.25)
fig.suptitle('Aquarium Combined — метрики на валидации')
fig.savefig(output / 'validation.png', dpi=160)
plt.close(fig)
print(f'Результаты сохранены в {output}')
