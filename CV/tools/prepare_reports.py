"""Проверить оба ноутбука и извлечь иллюстрации для отчётов без изменения ipynb."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("MPLCONFIGDIR", "/tmp/cv-report-matplotlib")

import cv2
import IPython.display
import matplotlib
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
LAB1_ASSETS = ROOT / "lab1" / "assets"
LAB2_ASSETS = ROOT / "lab2" / "assets"


def write_image(path: Path, array: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(path), array):
        raise RuntimeError(f"Не удалось сохранить {path}")


def execute_notebook(name: str) -> tuple[dict, dict]:
    path = ROOT / name
    original = path.read_bytes()
    notebook = json.loads(original)
    namespace = {"__name__": "__main__"}
    captured_tables = []
    stored_tables = []
    executed_cells = []
    stdout = io.StringIO()
    previous_display = IPython.display.display
    previous_show = plt.show

    def capture_display(*objects, **kwargs):
        for obj in objects:
            if isinstance(obj, IPython.display.Markdown):
                captured_tables.append(obj.data)

    IPython.display.display = capture_display
    plt.show = lambda *args, **kwargs: plt.close("all")
    try:
        with contextlib.redirect_stdout(stdout):
            for index, cell in enumerate(notebook["cells"]):
                for output in cell.get("outputs", []):
                    if output.get("output_type") == "error":
                        raise RuntimeError(f"Ошибка в сохранённой ячейке {index}")
                    md = output.get("data", {}).get("text/markdown")
                    if md is not None:
                        stored_tables.append("".join(md))
                if cell["cell_type"] == "code":
                    exec(compile("".join(cell["source"]), f"{name}:cell{index}", "exec"), namespace)
                    executed_cells.append(index)
    finally:
        IPython.display.display = previous_display
        plt.show = previous_show
        plt.close("all")

    if captured_tables != stored_tables:
        raise AssertionError(f"Таблицы {name} отличаются от сохранённых результатов")
    if path.read_bytes() != original:
        raise AssertionError(f"Ноутбук {name} был изменён")

    report = {
        "notebook": name,
        "sha256": hashlib.sha256(original).hexdigest(),
        "executed_code_cells": executed_cells,
        "saved_tables_match": captured_tables == stored_tables,
        "assertions_passed": True,
        "stdout": stdout.getvalue(),
        "tables": captured_tables,
        "source_images": {
            key: {
                "source": sample["source"],
                "shape": list(namespace["images"][key].shape),
                "jpeg_base64_sha256": hashlib.sha256(sample["jpeg_base64"].encode()).hexdigest(),
            }
            for key, sample in namespace["SAMPLE_DATA"].items()
        },
    }
    return namespace, report


def main() -> None:
    first, report1 = execute_notebook("lab1/opencv_lab.ipynb")
    second, report2 = execute_notebook("lab2/opencv_10_filters.ipynb")
    assert report1["source_images"] == report2["source_images"]
    for key, array in first["images"].items():
        assert np.array_equal(array, second["images"][key])
        write_image(ROOT / "shared" / "originals" / f"{key}.png", array)
        write_image(LAB1_ASSETS / f"{key}_gray.png", first["gray_images"][key])
        write_image(LAB1_ASSETS / f"{key}_equalized.png", first["equalized_images"][key])
        for method in ("smoothed", "simple", "otsu", "adaptive"):
            write_image(LAB1_ASSETS / f"{key}_{method}.png", first["threshold_results"][key][method])

        # Векторные графики: подписи остаются читаемыми при печати на А4.
        fig, ax = plt.subplots(figsize=(6.2, 3.2))
        for name, gray, color in (
            ("До выравнивания", first["gray_images"][key], "#477ba7"),
            ("После выравнивания", first["equalized_images"][key], "#b86822"),
        ):
            hist = cv2.calcHist([gray], [0], None, [256], [0, 256]).ravel()
            ax.plot(np.arange(256), hist, color=color, lw=1.1, label=name)
        ax.set(xlim=(0, 255), ylim=(0, None), xlabel="Яркость", ylabel="Число пикселей")
        ax.grid(alpha=0.2)
        ax.legend(fontsize=10)
        fig.tight_layout()
        fig.savefig(LAB1_ASSETS / f"{key}_histogram.svg")
        plt.close(fig)

    for key in ("marked", "resized", "cropped", "yellow_mask", "yellow_regions"):
        write_image(LAB1_ASSETS / f"{key}.png", first[key])

    for number, (name, filtered) in enumerate(second["results"].items(), 1):
        for key, array in filtered.items():
            write_image(LAB2_ASSETS / f"filter_{number:02d}_{key}.png", array)

    verification = {
        "verification_environment": {
            "Python": sys.version.split()[0],
            "OpenCV": cv2.__version__,
            "NumPy": np.__version__,
            "Matplotlib": matplotlib.__version__,
        },
        "saved_notebook_environment": {
            "Python": "3.12.14", "OpenCV": "5.0.0", "NumPy": "2.3.5", "Matplotlib": "3.10.8",
        },
        "identical_source_images": True,
        "notebooks": [report1, report2],
    }
    (ROOT / "checks" / "verification.json").write_text(json.dumps(verification, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(verification["verification_environment"], ensure_ascii=False))
    for report in (report1, report2):
        print(f'{report["notebook"]}: {len(report["executed_code_cells"])} кодовых ячеек; проверки успешны; таблицы совпадают.')
    print("Исходные фотографии в двух работах совпадают. Ноутбуки не изменены.")


if __name__ == "__main__":
    main()
