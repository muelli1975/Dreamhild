"""Run Dreamhild's existing Comfy graphs on two fixed subjects on isolated CPU runners."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys
import time

import requests
from PIL import Image, ImageStat

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import dreamhild_workflows as wf

SUBJECTS = {
    'cinema': (387, "Cinematic color photograph, waist-up portrait of a woman in her forties with short dark wet hair, wearing an emerald green raincoat, standing alone outside the locked glass doors of an old cinema at night. She looks over her shoulder toward the camera. The last warm amber bulbs of the marquee light one side of her face. Rain streaks in the blue dusk, reflections on the wet pavement, subtle 35mm film grain."),
    'museum': (990, "Surreal oil painting of a museum of lost sounds. On a dark wooden pedestal under a single large glass bell jar, a tiny spiral galaxy glows like the last sigh of a dying star. A golden ribbon of musical notes coils around the galaxy inside the glass. Behind it a vast silent baroque gallery recedes into deep indigo shadow. Tarnished brass, delicate reflections in curved glass, dramatic chiaroscuro, dreamlike atmosphere."),
}
EXTRA = {
    'alpha': ('Lykon/DreamShaper', 'DreamShaperXL1.0Alpha2_fixedVae_half_00001_.safetensors',
              '0f1b80cfe81b9c3bde7fdcbf6898897b2811b27be1df684583c3d85cbc9b1fa4'),
    'lightning': ('Lykon/dreamshaper-xl-lightning', 'DreamShaperXL_Lightning.safetensors',
                  'fdbe56354b8f876b736f24d3ad867ecd4140c019f57642ec8ddd878088d44f64'),
}
OUTPUT = ROOT / 'results'
URL = 'http://127.0.0.1:8188'


def download(spec):
    path = ROOT / spec['path']
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(4):
        try:
            digest = hashlib.sha256()
            with requests.get(spec['url'], stream=True, timeout=120) as response:
                if response.status_code != 200:
                    raise RuntimeError(f"HTTP {response.status_code}")
                with path.open('wb') as out:
                    for part in response.iter_content(4 * 1024**2):
                        digest.update(part)
                        out.write(part)
            if digest.hexdigest() != spec['sha256']:
                raise ValueError(f"{path.name} unexpected SHA256 {digest.hexdigest()}")
            print('Verified', path.name, digest.hexdigest(), flush=True)
            return path.name
        except (requests.RequestException, RuntimeError, ValueError) as error:
            print(path.name, type(error).__name__, str(error)[:80] if not isinstance(error, requests.RequestException) else '', flush=True)
            if attempt == 3:
                raise RuntimeError(f"Failed to verify {path.name}") from None
            time.sleep(5 * (attempt + 1))


def prepare(key, dmd):
    catalog = json.loads((ROOT / 'assets/downloads.json').read_text())
    if key in EXTRA:
        repo, filename, checksum = EXTRA[key]
        spec = dict(path='models/checkpoints/' + filename, sha256=checksum,
                    url=f'https://huggingface.co/{repo}/resolve/main/{filename}?download=true')
    else:
        spec = catalog[key][0]
    files = {'checkpoint': download(spec)}
    if key == 'dream':
        download(catalog['dream'][1])
    if dmd:
        files['dmd'] = download(catalog['dmd'][0])
    return files


def run_graph(name, graph, server):
    start = time.monotonic()
    (OUTPUT / (name + '.json')).write_text(json.dumps(graph, indent=2))
    print('Starting', name, flush=True)
    response = requests.post(URL + '/prompt', json={'prompt': graph}, timeout=120)
    if not response.ok:
        raise RuntimeError(response.text[:1800])
    task = response.json()['prompt_id']
    while server.poll() is None:
        history = requests.get(URL + '/history/' + task, timeout=180).json()
        if task in history:
            record = history[task]
            if not record['status']['completed']:
                raise RuntimeError(str(record['status'])[-2000:])
            filename = record['outputs']['99']['images'][0]['filename']
            result = OUTPUT / (name + '.png')
            shutil.copyfile(ROOT / 'rendered' / filename, result)
            with Image.open(result) as image:
                assert ImageStat.Stat(image.convert('L')).stddev[0] > 2
                print('Finished', name, image.size, round(time.monotonic()-start, 1), flush=True)
            if name == 'base':
                (ROOT / 'base-ready').touch()
                while not (ROOT / 'continue-rendering').exists():
                    time.sleep(1)
            return
        time.sleep(3)
    raise RuntimeError(f'ComfyUI exited with {server.returncode}')


def render(key, subject, dmd, files, server):
    seed, prompt = SUBJECTS[subject]
    size = 512 if key == 'dream' else 1024
    if key == 'alpha':
        wf.BASE[key] = (25, 5, 'deis', 'normal', 1)
    if key == 'lightning':
        wf.BASE[key] = (4, 2, 'dpmpp_2m', 'normal', 1)
    wf.REFINE[key] = (15, *wf.BASE[key][1:4], .30)
    recipe = dict(model=key, width=size, height=size, seed=seed, positive=prompt,
                  negative='embedding:BadDream' if key == 'dream' else '',
                  base_pass='dmd' if dmd else 'normal')
    method = wf.SD15_LATENT if key == 'dream' else wf.TURBO if dmd else wf.LATENT
    height = wf.hires_size(method, size, size)[1]
    run_graph('base', wf.base_graph(recipe, files), server)
    def latent(name):
        graph = wf.output_graph(recipe, '', files, 'lanczos', height, True, method=method, fresh=True)
        # Decode the enlarged samples in overlapping tiles to cap peak RAM.
        graph['17']['class_type'] = 'VAEDecodeTiled'
        graph['17']['inputs'].update(tile_size=512, overlap=64, temporal_size=64, temporal_overlap=8)
        run_graph(name, graph, server)
    if key == 'lightning':
        shutil.copyfile(OUTPUT / 'base.png', ROOT / 'input/base.png')
        for steps in (4, 15):
            wf.REFINE[key] = (steps, *wf.BASE[key][1:4], .30)
            latent(f'latent-{steps}')
            graph = wf.output_graph(recipe, 'base.png', files, 'lanczos', 1080, True, method=wf.PROCEDURES[2])
            run_graph(f'refine-{steps}', graph, server)
            if steps == 4:
                (ROOT / 'short-ready').touch()
                while not (ROOT / 'continue-long').exists():
                    time.sleep(1)
    else:
        latent('hires')


def main():
    key, subject, mode = sys.argv[1:]
    dmd = mode == 'dmd'
    files = prepare(key, dmd)
    for folder in ('results', 'input', 'rendered'):
        (ROOT / folder).mkdir(exist_ok=True)
    command = [sys.executable, '-u', 'comfy/main.py', '--cpu', '--fp16-unet', '--offline', '--use-pytorch-cross-attention',
               '--disable-auto-launch', '--disable-all-custom-nodes', '--disable-assets',
               '--models-directory', str(ROOT/'models'), '--input-directory', str(ROOT/'input'),
               '--output-directory', str(ROOT/'rendered')]
    with subprocess.Popen(command) as server:
        try:
            for _ in range(180):
                if server.poll() is not None:
                    raise RuntimeError('ComfyUI stopped during startup')
                try:
                    if requests.get(URL + '/system_stats', timeout=3).ok:
                        break
                except requests.ConnectionError:
                    pass
                time.sleep(1)
            else:
                raise TimeoutError('ComfyUI did not start')
            render(key, subject, dmd, files, server)
        finally:
            server.terminate()


if __name__ == '__main__':
    main()
