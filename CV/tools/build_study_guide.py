"""Build a standalone, offline HTML guide from the Markdown source."""
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parents[1]
source = root / 'lab3/study/defense_guide.md'
output = source.with_suffix('.html')
subprocess.run([
    'pandoc', str(source), '--from=markdown', '--to=html5', '--standalone',
    '--toc', '--toc-depth=2', '--embed-resources', '--syntax-highlighting=none',
    '--metadata=pagetitle:Лабораторная № 3 — подготовка к защите',
    '--template=' + str(root / 'tools/study_template.html'),
    '--resource-path=' + str(source.parent), '--output=' + str(output),
], check=True)
print(output)
