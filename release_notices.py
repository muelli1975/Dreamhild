"""Preserve upstream license / NOTICE files from the actual build environment."""
from importlib import metadata
from pathlib import Path, PurePosixPath
import re
import shutil
import sys

# Runtime dependencies and their direct, licensed support modules. Setuptools
# may be included by PyInstaller hooks; preserve its notices when installed.
RUNTIME_DISTRIBUTIONS = ('Pillow', 'numpy', 'websocket-client', 'truststore',
                         'customtkinter', 'langdetect', 'darkdetect', 'six', 'packaging')


def notice_file(path):
    if path.is_absolute() or '..' in path.parts or path.suffix.casefold() in {
            '.py', '.pyc', '.pyd', '.dll', '.so', '.exe'}:
        return False
    name = path.name.casefold()
    return ('licenses' in {p.casefold() for p in path.parts}
            or name.startswith(('license', 'licence', 'copying', 'notice', 'copyright',
                                'third_party', 'third-party')))


def safe_component(value):
    return re.sub(r'[^A-Za-z0-9._-]', '_', value)


def collect_installed_notices(destination, *, distributions=RUNTIME_DISTRIBUTIONS,
                              distribution=metadata.distribution, prefix=None,
                              include_setuptools=True):
    """Copy the upstream notices verbatim, not a generic license substitution."""
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    names = list(distributions)
    if include_setuptools:
        try:
            distribution('setuptools')
        except metadata.PackageNotFoundError:
            pass
        else:
            names.append('setuptools')
    rows = []
    for name in names:
        dist = distribution(name)
        folder = safe_component(name) + '-' + safe_component(dist.version)
        copied = []
        for relative in dist.files or ():
            path = PurePosixPath(str(relative).replace('\\', '/'))
            if not notice_file(path):
                continue
            source = Path(dist.locate_file(relative))
            if not source.is_file():
                continue
            target = destination / folder / Path(*path.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            copied.append(str(target.relative_to(destination).as_posix()))
        if not copied:
            raise RuntimeError(f'No upstream license or NOTICE file found for {name} {dist.version}')
        rows.append((name, dist.version, sorted(set(copied))))

    prefix = Path(prefix or sys.base_prefix)
    python_folder = destination / 'Python'
    python_folder.mkdir(exist_ok=True)
    python_licenses = []
    for filename in ('LICENSE.txt', 'LICENSE', f'lib/python{sys.version_info.major}.{sys.version_info.minor}/LICENSE.txt'):
        source = prefix / filename
        if source.is_file():
            shutil.copyfile(source, python_folder / source.name)
            python_licenses.append(f'Python/{source.name}')
    # python-build-standalone also carries dependency notices in share/licenses.
    for source in sorted((prefix / 'share' / 'licenses').rglob('*')):
        if source.is_file():
            target = python_folder / source.relative_to(prefix)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            python_licenses.append(target.relative_to(destination).as_posix())
    if not python_licenses:
        raise RuntimeError(f'Python distribution license missing in {prefix}')
    # Preserve Tcl/Tk notices shipped by the interpreter, when separate.
    for source in sorted((prefix / 'tcl').glob('*/license.terms')):
        target = python_folder / source.parent.name / source.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        python_licenses.append(target.relative_to(destination).as_posix())
    index = ['# Build-environment license files', '',
             'Verbatim notices from the interpreter and installed dependencies used for packaging.',
             'The list is a notice inventory, not a claim that every optional module is loaded.', '',
             '## Python distribution', '']
    index.extend(f'- [{path}]({path})' for path in python_licenses)
    for name, version, paths in rows:
        index.extend(['', f'## {name} {version}', ''])
        index.extend(f'- [{path}]({path})' for path in paths)
    (destination / 'INDEX.md').write_text('\n'.join(index) + '\n', encoding='utf-8')
    return rows


if __name__ == '__main__':
    collect_installed_notices(Path(sys.argv[1]))
