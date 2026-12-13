"""Build the portable onedir Windows application, then zip its folder."""
from pathlib import Path
import subprocess
import sys
import zipfile
import shutil
from threading import Event
from storage import VERSION, Store, bundled_upscalers

root = Path(__file__).resolve().parent
subprocess.run([sys.executable, '-m', 'PyInstaller', '--clean', '--noconfirm',
                '--onedir', '--windowed', '--name', 'Dreamhild',
                '--collect-data', 'customtkinter', '--collect-data', 'langdetect', '--copy-metadata', 'langdetect', '--icon', 'assets/dreamhild.ico', '--add-data', 'assets;assets',
                '--add-data', 'vendor;vendor', '--add-data', 'notices;notices',
                '--add-data', 'README.md;.', 'app.py'], cwd=root, check=True)
dist = root / 'dist'
# The existing Comfy runtime supplies Torch, Transformers and the HF stack.
# Keep the CCSR-only modules separate so upgrades work with an installed runtime.
subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-deps', '--no-compile',
                '--only-binary=:all:', '--target', dist/'Dreamhild/_internal/vendor/ccsr_lib',
                'diffusers==0.37.1', 'importlib-metadata==8.7.0', 'zipp==3.23.0'], check=True)
for relative, source in bundled_upscalers(Store(print, Event())).items():
    destination = dist / 'Dreamhild' / relative
    destination.parent.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(source, destination)
with zipfile.ZipFile(dist / f'Dreamhild_{VERSION}_Windows_x64.zip', 'w', compression=zipfile.ZIP_DEFLATED) as archive:
    for item in sorted((dist / 'Dreamhild').rglob('*')):
        if item.is_file():
            archive.write(item, item.relative_to(dist))
