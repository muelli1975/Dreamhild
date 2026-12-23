"""Portable app paths, resumable downloads and pinned runtime installation."""
from __future__ import annotations
from language import tr
from platform_runtime import (NVIDIA, AMD, CPU, MPS, COMFY_COMMIT, TORCH_VERSION, VISION_VERSION,
                              LINUX_TORCH_INDEX, target_platform, device_config, python_path, compute_probe)
import hashlib
import json
import os
from pathlib import Path
from technical_logs import TechnicalLog, start_logged
import shutil
import ssl
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Lock
import tempfile
import zipfile
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

VERSION = '1.2'
RES = Path(__file__).resolve().parent
ROOT = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else (RES.parent if RES.name == '_internal' else RES)
PLATFORM = target_platform(RES)
UNIX_RUNTIME = PLATFORM != 'windows'
CAT = json.loads((RES / 'assets/downloads.json').read_text(encoding='utf-8'))
# The DreamShaper preload includes its defaults. Rendering resolves only active tokens.
CAT['dream_checkpoint'] = CAT['dream'][:1]
for embedding in CAT['dream'][1:]:
    CAT[Path(embedding['path']).stem] = [embedding]
# Share the text encoder and VAE between the catalogued models.
CAT['zanime'].extend(CAT['z'][1:])
CAT['seedvr7'].append(CAT['seedvr'][1])  # Both checkpoints use the same VAE.
# Z-Image and FLUX.1 share the same VAE; Kandinsky keeps its own GGUF dependency.
CAT['schnell'].append(CAT['z'][2])
CAT['kandinsky'].extend(CAT['sr_tools'])
for _sana in ('sana15', 'sprint'):
    CAT[_sana].extend(CAT['sana_shared'])
# Only the fixed Signature passes belong in these bundles.
CAT['photon_hires'] = CAT['esr4'] + CAT['siax']
CAT['cyber_hires'] = CAT['nickel'] + CAT['siax']
CAT['rev_hires'] = CAT['remacri'] + CAT['siax']
CAT['assistant_gemma_cuda'] = CAT['assistant_gemma'] + CAT['assistant_cuda']
CAT['assistant_gemma'].extend(CAT['assistant'][1:])
CAT['assistant_cuda'].insert(0, CAT['assistant'][0])
CAT['assistant_custom'] = CAT['assistant'][1:]
CAT['assistant_cuda_custom'] = CAT['assistant_cuda'][1:]
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
COMPUTE_DEVICES, DEFAULT_COMPUTE, RUNTIMES = device_config(PLATFORM)
CAT['runtime_amd'].append(CAT['runtime'][1])  # Same 7-Zip extractor.
if UNIX_RUNTIME:
    # pip transfers have no reliable pre-download byte count. They are shown as setup, not zero-byte downloads.
    for key in RUNTIMES.values():
        CAT[key] = []
    # The native llama-server executable is shipped in the Unix package.
    CAT['assistant'] = CAT['assistant'][:1]
    CAT['assistant_gemma'] = CAT['assistant_gemma'][:1]
    CAT['assistant_custom'] = []


def runtime_root(key):
    if key not in RUNTIMES.values():
        raise ValueError(key)
    parent = ROOT / 'backend'
    if UNIX_RUNTIME:
        return parent / key / (COMFY_COMMIT[:12]+'-'+unix_runtime_signature(key)['constraints'][:12])
    if key == 'runtime_amd':
        parent /= 'amd'
    return parent / 'ComfyUI_windows_portable'


def bundled_upscalers(store):
    """Collect each verified classic upscaler once across all workflows."""
    files = {}
    for key, specs in CAT.items():
        if not specs or not all(Path(s['path']).parent == Path('models/upscale_models') for s in specs):
            continue
        for spec, path in zip(specs, store.ensure(key), strict=True):
            name = spec['path']
            if name in files and files[name][0] != spec['sha256']:
                raise ValueError(f'Conflicting hashes for {name}')
            files[name] = (spec['sha256'], path)
    return {name: path for name, (_, path) in sorted(files.items())}


class Cancelled(Exception):
    pass

def check(event):
    if event.is_set():
        raise Cancelled(tr('Vorgang gestoppt.'))

def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default

def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(path)

def available_path(spec):
    path = ROOT / spec['path']
    return path if path.is_file() else None

def runtime_ready(key='runtime'):
    root = runtime_root(key)
    if UNIX_RUNTIME:
        return (python_path(root, PLATFORM).is_file() and (root/'ComfyUI/main.py').is_file()
                and load_json(root/'.dreamhild-native.json', {}) == unix_runtime_signature(key))
    return all((root / p).is_file() for p in ('python_embeded/python.exe', 'ComfyUI/main.py', '.dreamhild-v1'))

def unix_runtime_signature(key):
    return {'runtime':key, 'comfy':COMFY_COMMIT,
            'constraints':hashlib.sha256((RES/'constraints-comfy-unix.txt').read_bytes()).hexdigest()}

def runtime_python(key):
    return python_path(runtime_root(key), PLATFORM)


# Independent model and runtime jobs may share files, including the receipt cache.
_receipts_lock = Lock()
_transfer_locks = {}
_locks_guard = Lock()

@contextmanager
def exclusive(name, event, on_wait=None):
    with _locks_guard:
        lock = _transfer_locks.setdefault(name, Lock())
    while not lock.acquire(timeout=.1):
        check(event)
        if on_wait is not None:
            on_wait()
            on_wait = None
    try:
        check(event)
        yield
    finally:
        lock.release()

class Store:
    def __init__(self, status, event, progress=None):
        self.progress = progress or (lambda value: None)
        self.status = status
        self.event = event
        self.approved_paths = None
        self.approve_extra = None
        self.budget = None
        self.transfers = None
        self.receipts = ROOT / 'work/verified.json'
        self.verified = load_json(self.receipts, {})
        if not isinstance(self.verified, dict):
            self.verified = {}

    def record(self, key, receipt, previous=None):
        with _receipts_lock:
            records=load_json(self.receipts,{})
            self.verified=records if isinstance(records,dict) else {}
            if previous:
                self.verified.pop(previous,None)
            self.verified[key]=receipt
            write_json(self.receipts,self.verified)

    def verify(self, path, spec):
        stat = path.stat()
        if spec.get('size') and stat.st_size != spec['size']:
            return False
        key = path.relative_to(ROOT).as_posix()
        receipt = [stat.st_size, stat.st_mtime_ns, spec['sha256']]
        # Windows can report the same timestamp for successive writes. Hash
        # small files in full; also sample both ends of large cached weights.
        if stat.st_size >= 2 * 1024**2:
            with path.open('rb') as f:
                sample = hashlib.sha256(f.read(65536))
                f.seek(-65536, os.SEEK_END)
                sample.update(f.read(65536))
            receipt.extend([stat.st_ino, sample.hexdigest()])
            if self.verified.get(key) == receipt:
                return True
            # A portable folder may have moved. The file identity, timestamp,
            # expected hash and both end samples must still match.
            if stat.st_ino and receipt in self.verified.values():
                return True
        self.status(tr('{} wird geprüft …', path.name))
        digest = hashlib.sha256()
        with path.open('rb') as f:
            while block := f.read(8 * 1024**2):
                check(self.event)
                digest.update(block)
        if digest.hexdigest() != spec['sha256']:
            return False
        if stat.st_size >= 2 * 1024**2:
            self.record(key,receipt)
        return True

    def finish_download(self, part, path):
        part.replace(path)
        key = part.relative_to(ROOT).as_posix()
        if key in self.verified:
            self.record(path.relative_to(ROOT).as_posix(),self.verified[key],previous=key)
        return path

    def download(self, spec):
        path = ROOT / spec['path']
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + '.part')
        offset = part.stat().st_size if part.exists() else 0
        if offset and spec.get('size') == offset and self.verify(part, spec):
            return self.finish_download(part, path)
        headers = {'User-Agent':f'Dreamhild/{VERSION}', 'Accept-Encoding':'identity'}
        if offset:
            headers['Range'] = f'bytes={offset}-'
        context = ssl.create_default_context()
        if sys.platform == 'win32':
            import truststore
            context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        try:
            response = urlopen(Request(spec['url'], headers=headers), timeout=45, context=context)
        except HTTPError as exc:
            if exc.code == 416 and offset:
                part.unlink()
                return self.download(spec)
            raise
        with response:
            if response.status == 206:
                if not response.headers.get('Content-Range','').startswith(f'bytes {offset}-'):
                    raise OSError(tr('Der Server hat einen unerwarteten Dateibereich geliefert.'))
            else:
                offset = 0
            total = spec.get('size') or (int(response.headers.get('Content-Length') or 0) + offset)
            if total and shutil.disk_usage(path.parent).free < total-offset:
                raise OSError(tr('Zu wenig Speicherplatz für ') + path.name)
            last = 0
            with part.open('ab' if offset else 'wb') as f:
                while block := response.read(1024**2):
                    check(self.event)
                    f.write(block)
                    offset += len(block)
                    if time.monotonic() - last > 0.3:
                        if total and total < 1_000_000:
                            amount = f'{offset/1000:.0f} / {total/1000:.0f} kB'
                        else:
                            amount = f'{offset/1e6:.0f} / {total/1e6:.0f} MB' if total else f'{offset/1e6:.0f} MB'
                        self.status(tr('{} wird heruntergeladen · {}',path.name,amount))
                        self.progress(100 * offset / total if total else None)
                        last = time.monotonic()
        if spec.get('size') and offset < spec['size']:
            raise OSError(tr('Download unterbrochen. Beim nächsten Versuch wird fortgesetzt.'))
        if not self.verify(part, spec):
            part.unlink(missing_ok=True)
            raise OSError(tr('Die heruntergeladene Datei hat eine andere SHA-256-Prüfsumme: ') + path.name)
        return self.finish_download(part, path)

    def _ensure_file(self, spec, *, allow_download):
        check(self.event)
        with exclusive(spec['sha256'], self.event):
            existing = available_path(spec)
            if existing is not None:
                if self.verify(existing, spec):
                    return existing
                raise ValueError(tr('Prüfsumme oder Größe stimmt nicht: {}', existing.name))
            if self.budget is not None:
                part = Path(str(ROOT/spec['path']) + '.part')
                written = part.stat().st_size if part.is_file() else 0
                needed = spec['size'] - written if written <= spec['size'] else spec['size']
                if needed > self.budget.get(spec['path'], -1):
                    if not self.approve_extra or not self.approve_extra(spec['path'], needed):
                        raise Cancelled(tr('Vorgang gestoppt.'))
                    self.budget[spec['path']] = needed
                allow_download = True
            if not allow_download:
                raise ValueError(tr('Prüfsumme oder Größe stimmt nicht: {}', Path(spec['path']).name))
            self.status(tr('{} wird heruntergeladen …', Path(spec['path']).name))
            try:
                return self.download(spec)
            except (OSError, ValueError) as exc:
                TechnicalLog(ROOT/'logs/setup.log').write(f'{time.ctime()} {Path(spec["path"]).name}: {exc}\n')
                raise

    @contextmanager
    def queue_missing(self, keys, approved=None):
        """One transfer worker shares file locks and receipts with local verification."""
        if self.transfers is not None:
            yield
            return
        missing = {}
        for key in keys:
            if key in RUNTIMES.values() and (UNIX_RUNTIME or runtime_ready(key)):
                continue
            for spec in CAT[key]:
                if available_path(spec) is None:
                    missing[spec['path']] = spec
        self.budget = dict(approved) if approved is not None else None
        self.transfers = {}
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                for path, spec in missing.items():
                    self.transfers[path] = pool.submit(self._ensure_file, spec, allow_download=True)
                try:
                    yield
                finally:
                    for task in self.transfers.values():
                        task.cancel()
        finally:
            # A running worker can still be waiting on another process's file lock.
            # Keep its consent limits available until it has actually exited.
            self.transfers = None
            self.budget = None


    def ensure(self, key):
        with self.queue_missing([key]):
            paths = {}
            for spec in CAT[key]:
                if spec['path'] not in self.transfers:
                    paths[spec['path']] = self._ensure_file(spec, allow_download=False)
            return [paths[spec['path']] if spec['path'] in paths else
                    self.transfers[spec['path']].result() for spec in CAT[key]]

    def command(self, args):
        with start_logged(ROOT/'logs/setup.log', [str(x) for x in args], creationflags=NO_WINDOW) as p:
            try:
                while p.poll() is None:
                    check(self.event)
                    time.sleep(0.25)
            finally:
                if p.poll() is None:
                    p.kill()
                    p.wait()
            if p.returncode:
                raise RuntimeError(tr('Die Einrichtung ist fehlgeschlagen. Details in logs/setup.log.'))

    def sr_tools(self):
        return self._wheel_bundle('kandinsky', 'sr-')

    def sana_tools(self):
        return self._wheel_bundle('sana_shared', 'sana-')

    def _wheel_bundle(self, key, prefix):
        """Unpack only the pinned pure Python wheels already verified by ensure()."""
        specs = {s['path']:s['sha256'] for s in CAT[key] if s['path'].endswith('.whl')}
        stamp = hashlib.sha256(json.dumps(specs,sort_keys=True).encode()).hexdigest()[:16]
        target = ROOT/'work'/(prefix+stamp)
        with exclusive(prefix+stamp,self.event):
            if target.is_dir():
                return target
            target.parent.mkdir(exist_ok=True,parents=True)
            with tempfile.TemporaryDirectory(dir=target.parent,ignore_cleanup_errors=True) as scratch:
                staging = Path(scratch)/'packages'
                for name, digest in specs.items():
                    check(self.event)
                    with (ROOT/name).open('rb') as stream:
                        if hashlib.file_digest(stream,'sha256').hexdigest() != digest:
                            raise ValueError(tr('Prüfsumme oder Größe stimmt nicht: {}',Path(name).name))
                        stream.seek(0)
                        with zipfile.ZipFile(stream) as archive:
                            archive.extractall(staging)
                staging.rename(target)
        return target

    def detail_runtime(self, key, archives):
        # Resolve optional dependencies against exactly the installed portable Python.
        # Publish nodes and packages together, so cancellation can safely be retried.
        script = RES/'assets/detail_backend.py'
        version = hashlib.sha256(script.read_bytes() + ''.join(s['sha256'] for s in (*CAT['detail_face_hand'], *CAT['detailer'])).encode()).hexdigest()[:16]
        target = runtime_root(key)/'dreamhild-detailer'/version
        with exclusive('setup-detailer-'+key, self.event):
            if target.is_dir():
                return target
            self.status(tr('Detailer wird eingerichtet …'))
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=target.parent, ignore_cleanup_errors=True) as scratch:
                stage = Path(scratch)/'ready'
                nodes = stage/'nodes'
                nodes.mkdir(parents=True)
                for path in archives:
                    check(self.event)
                    with zipfile.ZipFile(path) as archive:
                        archive.extractall(nodes)
                    # The verified GitHub source ZIP contains a single commit-qualified root.
                    (nodes/path.stem).rename(nodes/path.stem.rsplit('-', 1)[0])
                self.command([runtime_python(key), '-I', '-u', script, 'install', stage])
                check(self.event)
                stage.rename(target)
        return target

    def verify_amd(self):
        # HIP builds also expose the PyTorch device through the cuda API.
        python = runtime_root(RUNTIMES[AMD]) / 'python_embeded/python.exe'
        self.status(tr('AMD (ROCm) wird geprüft …'))
        probe = ('import torch; print(torch.version.hip, flush=True); '
                 'assert torch.version.hip and torch.cuda.is_available(); '
                 'assert (torch.ones(1, device="cuda") + 1).item() == 2; '
                 'print(torch.cuda.get_device_name(0))')
        try:
            self.command([python,'-I','-X','utf8','-c',probe])
        except (OSError, RuntimeError) as exc:
            raise RuntimeError(tr('AMD (ROCm) ist nicht verfügbar. Prüfe Grafikkarte und Treiber oder wähle CPU und starte Dreamhild neu. Details in logs/setup.log.')) from exc

    def runtime(self, key='runtime'):
        with exclusive('runtime-setup',self.event):
            self.install_runtime(key)

    def install_runtime(self, key):
        if runtime_ready(key):
            return
        if UNIX_RUNTIME:
            self.install_unix_runtime(key)
            return
        target = runtime_root(key)
        archive, extractor = self.ensure(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(target.parent).free < 8 * 1024**3:
            raise OSError(tr('Für die ComfyUI-Laufzeit werden rund 8 GiB freier Platz zum Entpacken benötigt.'))
        with tempfile.TemporaryDirectory(dir=target.parent, ignore_cleanup_errors=True) as stage:
            self.status(tr('Entpacke die ComfyUI-Laufzeit …'))
            unpack = Path(stage) / 'unpacked'
            self.command([extractor, 'x', '-y', '-o'+str(unpack), archive])
            root = unpack / 'ComfyUI_windows_portable'
            if not root.is_dir():
                root = unpack
            python = root / 'python_embeded/python.exe'
            if not python.is_file() or not (root/'ComfyUI/main.py').is_file():
                raise RuntimeError(tr('Unerwartete Ordnerstruktur der Comfy-Laufzeit.'))
            shutil.copytree(RES/'vendor/ComfyUI-VOSR2',root/'ComfyUI/custom_nodes/ComfyUI-VOSR2',dirs_exist_ok=True)
            self.status(tr('Prüfe die Upscaler-Unterstützung …'))
            self.command([python,'-I','-m','pip','--isolated','--disable-pip-version-check','install',
                          '--no-cache-dir','spandrel==0.4.2'])
            (root/'.dreamhild-v1').touch()
            if target.exists():
                raise RuntimeError(tr('Der Zielordner der Laufzeit ist bereits belegt: ') + str(target))
            root.rename(target)
        archive.unlink(missing_ok=True)

    def verify_compute(self, key):
        compute = next(k for k,v in RUNTIMES.items() if v == key)
        self.status(tr('Berechnungsgerät wird geprüft …'))
        try:
            self.command([runtime_python(key), '-I', '-X', 'utf8', '-c', compute_probe(compute)])
        except (OSError, RuntimeError) as exc:
            raise RuntimeError(tr('Das gewählte Berechnungsgerät ist nicht verfügbar. Details in logs/setup.log.')) from exc

    def install_unix_runtime(self, key):
        target = runtime_root(key)
        compute = next(k for k,v in RUNTIMES.items() if v == key)
        source = RES/'vendor/ComfyUI'
        if not (source/'main.py').is_file():
            raise RuntimeError(tr('Das native ComfyUI-Paket fehlt.'))
        target.parent.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(target.parent).free < 8 * 1024**3:
            raise OSError(tr('Für die ComfyUI-Laufzeit werden rund 8 GiB freier Platz zum Entpacken benötigt.'))
        self.status(tr('ComfyUI · wird eingerichtet'))
        with tempfile.TemporaryDirectory(dir=target.parent) as temp:
            stage = Path(temp)/'runtime'
            stage.mkdir()
            comfy = stage/'ComfyUI'
            shutil.copytree(source, comfy)
            environment = stage/'venv'
            self.command([sys.executable, '-I', '-m', 'venv', environment])
            python = environment/'bin/python'
            executable = Path(sys.executable).resolve()
            # The staging directory has one extra level: normalize the link for
            # installation only after all pip commands have completed.
            def pip(*packages, index='https://pypi.org/simple'):
                self.command([python,'-I','-X','utf8','-m','pip','--isolated','--disable-pip-version-check',
                              'install','--no-cache-dir','--only-binary=:all:','--index-url',index,
                              '--constraint',RES/'constraints-comfy-unix.txt',*packages])
            if PLATFORM == 'linux':
                pip('torch=='+TORCH_VERSION, 'torchvision=='+VISION_VERSION,
                    index='https://download.pytorch.org/whl/'+LINUX_TORCH_INDEX[compute])
            pip('-r',comfy/'requirements.txt','protobuf==7.36.2','spandrel==0.4.2')
            self.command([python,'-I','-c','import torch, google.protobuf, sentencepiece, spandrel'])
            self.command([python,'-I','-c',compute_probe(compute)])
            check(self.event)
            # Match RestoRenate's relocatable venv convention.
            for name in ('python', 'python3', 'python3.12', executable.name):
                link = environment/'bin'/name
                if link.exists() or link.is_symlink():
                    link.unlink()
                link.symlink_to(os.path.relpath(executable, target/'venv/bin'))
            config = environment/'pyvenv.cfg'
            config.write_text(''.join(line for line in config.read_text().splitlines(keepends=True)
                                      if not line.startswith(('home = ', 'executable = ', 'command = '))))
            write_json(stage/'.dreamhild-native.json', unix_runtime_signature(key))
            if target.exists():
                raise RuntimeError(tr('Der Zielordner der Laufzeit ist bereits belegt: ') + str(target))
            stage.rename(target)
            try:
                # The marker is valid only when the installed, relocated interpreter runs.
                self.verify_compute(key)
            except BaseException:
                shutil.rmtree(target)
                raise
