"""Portable, UTF-8 user presets. Each filename is its menu label."""
import json
import os
import shutil
from pathlib import Path, PureWindowsPath
from tempfile import NamedTemporaryFile
import unicodedata


CPU_PRESETS = ('CPU · DreamShaper 8 · Base', 'CPU · DreamShaper 8 · Hires Fix')
BUNDLED_PRESETS = (*CPU_PRESETS, 'Standard')


def copy_bundled_presets(source, destination):
    """Ship only the agreed factory files, never the developer's personal presets."""
    destination.mkdir(parents=True, exist_ok=True)
    for name in BUNDLED_PRESETS:
        filename = name + '.json'
        shutil.copyfile(source / filename, destination / filename)


def valid_name(name):
    return (bool(name.strip()) and not name.startswith('.') and not name.endswith((' ', '.'))
            and not PureWindowsPath(name).is_reserved()
            and not any(ord(c) < 32 or c in '<>:"/\\|?*' for c in name))


def load_files(folder, suffix):
    entries = {}
    try:
        folder.mkdir(parents=True, exist_ok=True)
        paths = sorted(folder.iterdir(), key=lambda p: p.name)
    except OSError:
        return entries
    for path in paths:
        if path.suffix != suffix or not valid_name(path.stem) or path.is_symlink() or not path.is_file():
            continue
        try:
            text = path.read_text(encoding='utf-8-sig')
            value = json.loads(text) if suffix == '.json' else text
        except (OSError, ValueError):
            continue
        if suffix == '.txt' or isinstance(value, dict):
            entries[path.stem] = value
    return entries


def change_file(folder, suffix, name, value, *, existing):
    if not valid_name(name):
        raise OSError(name)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (name + suffix)
    key = unicodedata.normalize('NFC', target.name).casefold()
    if any(p.name != target.name and unicodedata.normalize('NFC', p.name).casefold() == key
           for p in folder.iterdir()):
        raise FileExistsError(target)
    if value is None:
        target.unlink(missing_ok=True)
        return
    if target.is_symlink():
        raise FileExistsError(target)
    content = json.dumps(value, ensure_ascii=False, indent=2) + '\n' if suffix == '.json' else value
    with NamedTemporaryFile(dir=folder, delete=False) as stream:
        temp = Path(stream.name)
    try:
        temp.write_text(content, encoding='utf-8')
        if existing:
            temp.replace(target)
        else:
            # Reserve the name exclusively, including on portable FAT/exFAT drives.
            with target.open('xb'):
                pass
            try:
                temp.replace(target)
            except OSError:
                target.unlink(missing_ok=True)
                raise
    finally:
        temp.unlink(missing_ok=True)
