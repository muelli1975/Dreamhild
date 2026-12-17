"""Install and load the optional Impact dependencies using the portable backend Python."""
from importlib.metadata import distributions
from pathlib import Path
import json
import runpy
import site
import sys


def find_wheels(folder):
    from pip._internal.cli.main import main as pip
    # Retain the runtime's tested torch build, GPU drivers and NumPy ABI.
    protected = {'torch', 'torchvision', 'torchaudio', 'numpy', 'pillow', 'transformers', 'scipy', 'kornia'}
    constraints = folder/'constraints.txt'
    constraints.write_text('\n'.join(f"{d.metadata['Name']}=={d.version}" for d in distributions()
                                     if d.metadata['Name'].lower() in protected), encoding='utf-8')
    report = folder/'resolution.json'
    packages = ['ultralytics==8.3.228', 'opencv-python<5', 'scikit-image', 'piexif==1.1.3',
                'segment-anything==1.0', 'dill', 'matplotlib']
    options = ['--isolated', '--disable-pip-version-check', 'install', '--only-binary=:all:']
    if pip([*options, '--dry-run', '--report', str(report), '-c', str(constraints), *packages]):
        raise RuntimeError('Could not resolve Impact dependencies')
    wheels = folder/'wheels.txt'
    pinned = []
    for item in json.loads(report.read_text(encoding='utf-8'))['install']:
        download = item['download_info']
        pinned.append(download['url'] + ' --hash=sha256:' + download['archive_info']['hashes']['sha256'])
    wheels.write_text('\n'.join(pinned), encoding='utf-8')
    if pinned and pip([*options, '--no-deps', '--require-hashes', '--target', str(folder/'packages'),
                       '-r', str(wheels)]):
        raise RuntimeError('Could not install Impact dependencies')


def activate(folder):
    # Process .pth files (e.g. pywin32) only for the optional backend process.
    site.addsitedir(str(folder/'packages'))
    packages = str(folder/'packages')
    sys.path.remove(packages)
    sys.path.insert(0, packages)


if __name__ == '__main__':
    mode, folder = sys.argv[1], Path(sys.argv[2])
    if mode == 'install':
        find_wheels(folder)
        activate(folder)
        import cv2, dill, matplotlib, piexif, segment_anything, skimage, ultralytics
    elif mode == 'run':
        activate(folder)
        sys.argv = sys.argv[3:]
        main = Path(sys.argv[0])
        sys.path.insert(0, str(main.parent))
        runpy.run_path(str(main), run_name='__main__')
