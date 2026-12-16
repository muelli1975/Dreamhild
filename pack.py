"""Build the portable onedir Windows application, then zip its folder."""
from pathlib import Path
import subprocess
import sys
import zipfile
import shutil
from threading import Event
from storage import VERSION, Store, bundled_upscalers
from release_notices import collect_installed_notices

root = Path(__file__).resolve().parent
subprocess.run([sys.executable, '-m', 'PyInstaller', '--clean', '--noconfirm',
                '--onedir', '--windowed', '--name', 'Dreamhild',
                '--collect-data', 'customtkinter', '--collect-data', 'langdetect', '--copy-metadata', 'langdetect', '--icon', 'assets/dreamhild.ico', '--add-data', 'assets;assets',
                '--add-data', 'vendor;vendor', '--add-data', 'notices;notices',
                '--add-data', 'cpu_threads.py;.',
                '--add-data', 'docs/embeddings.md;docs', '--add-data', 'docs/upscaler-licenses.md;docs', '--add-data', 'docs/generation-models.md;docs',
                '--add-data', 'docs/model-licenses.md;docs', 'app.py'], cwd=root, check=True)
dist = root / 'dist'
shutil.copyfile(root / 'LICENSE', dist / 'Dreamhild' / 'LICENSE')
collect_installed_notices(dist / 'Dreamhild' / '_internal' / 'notices' / 'runtime')
for name in ('README_EN.md', 'README_DE.md'):
    shutil.copyfile(root / 'docs' / 'portable' / name, dist / 'Dreamhild' / name)
for relative, source in bundled_upscalers(Store(print, Event())).items():
    destination = dist / 'Dreamhild' / relative
    destination.parent.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(source, destination)
with zipfile.ZipFile(dist / f'Dreamhild_{VERSION}_Windows_x64.zip', 'w', compression=zipfile.ZIP_DEFLATED) as archive:
    for item in sorted((dist / 'Dreamhild').rglob('*')):
        if item.is_file():
            archive.write(item, item.relative_to(dist))
