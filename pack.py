"""Build the portable onedir Windows application, then zip its folder."""
from pathlib import Path
import subprocess
import sys
import zipfile

root = Path(__file__).resolve().parent
subprocess.run([sys.executable, '-m', 'PyInstaller', '--clean', '--noconfirm',
                '--onedir', '--windowed', '--name', 'Dreamhild',
                '--collect-data', 'customtkinter', '--collect-data', 'langdetect', '--copy-metadata', 'langdetect', '--icon', 'assets/dreamhild.ico', '--add-data', 'assets;assets',
                '--add-data', 'vendor;vendor', '--add-data', 'notices;notices',
                '--add-data', 'README.md;.', 'app.py'], cwd=root, check=True)
dist = root / 'dist'
with zipfile.ZipFile(dist / 'Dreamhild_0.5.12_Windows_x64.zip', 'w', compression=zipfile.ZIP_DEFLATED) as archive:
    for item in sorted((dist / 'Dreamhild').rglob('*')):
        if item.is_file():
            archive.write(item, item.relative_to(dist))
