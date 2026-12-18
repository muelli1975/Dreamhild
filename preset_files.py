"""Portable, UTF-8 user presets. Each filename is its menu label."""
import json
import os
from pathlib import Path, PureWindowsPath
from tempfile import NamedTemporaryFile
import unicodedata


def valid_name(name):
    return (bool(name.strip()) and not name.startswith('.') and not name.endswith((' ', '.'))
            and not PureWindowsPath(name).is_reserved()
            and not any(ord(c) < 32 or c in '<>:"/\\|?*' for c in name))


def invalid_preset_field(preset):
    for field in ('model', 'method', 'size', 'height', 'up', 'hires_up', 'final_up', 'prompt', 'negative'):
        if field in preset and not isinstance(preset[field], str):
            return field
    for field in ('seed', 'variants', 'side_pixels'):
        if field in preset and type(preset[field]) not in (int, str):
            return field
    for field in ('glasses', 'detail', 'feet'):
        if field in preset and not isinstance(preset[field], bool):
            return field
    return None


def load_files(folder):
    entries = {}
    try:
        folder.mkdir(parents=True, exist_ok=True)
        paths = sorted(folder.iterdir(), key=lambda p: p.name)
    except OSError:
        return entries
    for path in paths:
        if path.suffix != '.json' or not valid_name(path.stem) or path.is_symlink() or not path.is_file():
            continue
        try:
            text = path.read_text(encoding='utf-8-sig')
            value = json.loads(text)
        except (OSError, ValueError):
            continue
        if isinstance(value, dict):
            entries[path.stem] = value
    return entries


def change_file(folder, name, value, *, existing):
    if not valid_name(name):
        raise OSError(name)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (name + '.json')
    key = unicodedata.normalize('NFC', target.name).casefold()
    if any(p.name != target.name and unicodedata.normalize('NFC', p.name).casefold() == key
           for p in folder.iterdir()):
        raise FileExistsError(target)
    if value is None:
        target.unlink(missing_ok=True)
        return
    if target.is_symlink():
        raise FileExistsError(target)
    content = json.dumps(value, ensure_ascii=False, indent=2) + '\n'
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
