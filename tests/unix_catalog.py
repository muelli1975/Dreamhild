"""Render compact images with the choices offered by a freshly extracted Unix build."""
import argparse
from pathlib import Path
import json
import shutil
import sys
from tempfile import TemporaryDirectory
from threading import Event
from PIL import Image, ImageDraw

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('package', type=Path)
parser.add_argument('device', choices=('mps', 'cpu'))
parser.add_argument('group', choices=('sd15', 'sdxl', 'sdxl_first', 'sdxl_last', 'illustrations', 'illustrious', 'pony', 'upscalers'))
parser.add_argument('--short-sampling', action='store_true', help='Limit each sample to three steps for model compatibility checks.')
args = parser.parse_args()
root = args.package.resolve()
device, group = args.device, args.group
sys.path.insert(0, str(root / '_internal'))
import storage
from app import App
from dreamhild_workflows import (SIGNATURE, LATENT_TWO_PASS, MODELS, PROCEDURES,
                                 SD15, SDXL_MODELS, ILLUSTRIOUS_MODELS, PONY_MODELS,
                                 UPSCALERS, base_graph, output_graph)
from engine import Engine
from platform_runtime import supported_models, supported_upscalers

assert storage.ROOT == root and storage.UNIX_RUNTIME and device in storage.COMPUTE_DEVICES
event = Event()
store = storage.Store(print, event)
engine = Engine(device)
store.runtime(storage.RUNTIMES[device])
store.verify_compute(storage.RUNTIMES[device])

def render(graph, recipe, size):
    if args.short_sampling:
        for node in graph.values():
            if node['class_type'] == 'KSampler':
                node['inputs']['steps'] = min(3, node['inputs']['steps'])
    path, _ = engine.render(graph, recipe, root/'work/qa', lambda *args: None, lambda _: None, event)
    with Image.open(path) as image:
        assert image.size == size and image.convert('L').getextrema()[0] < image.convert('L').getextrema()[1], path
        assert 'nodes' in json.loads(image.text['workflow'])
        assert json.loads(image.text['prompt'])['99']['class_type'] == 'SaveImage'
    return path

def checkpoint(key, temp):
    # Stage only the QA downloads in a temporary directory, independent of user models.
    specs = [dict(storage.CAT[key][0], path=(temp/Path(storage.CAT[key][0]['path']).name).relative_to(root).as_posix())]
    storage.CAT['qa_checkpoint'] = specs
    weight, = store.ensure('qa_checkpoint')
    files = {'checkpoint': weight}
    if key == 'dream':
        files.update(App.prepare(None, store, [key+'_hires', 'ultra']))
    if key == 'jug':
        files.update(App.prepare(None, store, ['dmd', 'ultra']))
    names = {role: path.name for role, path in files.items()}
    recipe = dict(model=key, width=192, height=128, seed=42, positive='a lantern on a table', negative='')
    try:
        engine.start(files, print, event)
        base = render(base_graph(recipe, names), recipe, (192, 128))
        shutil.copyfile(base, engine.input/'qa.png')
        if key == 'jug':
            render(base_graph(dict(recipe, base_pass='dmd'), names), dict(recipe, base_pass='dmd'), (192, 128))
            graph = output_graph(recipe, 'qa.png', names, 'ultra', 256, True, method=LATENT_TWO_PASS)
            render(graph, dict(recipe, source=base.name, method=LATENT_TWO_PASS), (384, 256))
        if key == 'dream':
            graph = output_graph(recipe, 'qa.png', names, 'ultra', 2160, True, method=SIGNATURE)
            # Exercise the actual tiled node and final upscaler on a compact QA canvas.
            graph['47']['inputs'].update(tile_width=128, tile_height=128, tile_padding=8)
            graph['48']['inputs'].update(width=576, height=384)
            render(graph, dict(recipe, source=base.name, method=SIGNATURE), (576, 384))
        print('Checkpoint passed:', device, MODELS[key], flush=True)
    finally:
        engine.stop()

def upscalers():
    allowed = supported_upscalers(UPSCALERS, storage.PLATFORM, device)
    files = App.prepare(None, store, [key for key in allowed if key != 'lanczos'])
    names = {role: path.name for role, path in files.items()}
    try:
        engine.start(files, print, event)
        image = Image.new('RGB', (96,64), '#152030')
        ImageDraw.Draw(image).ellipse((20,8,66,54), fill='gold')
        image.save(engine.input/'sample.png')
        for key in allowed:
            for factor in ((2,4) if key == 'esrplus' else (2,)):
                recipe = dict(model='dream', width=96, height=64, seed=12,
                              method=PROCEDURES[1], upscaler=key, source='sample.png')
                graph = output_graph(recipe, 'sample.png', names, key, 64*factor, False, method=PROCEDURES[1])
                render(graph, recipe, (96*factor,64*factor))
                print('Upscale passed:', device, key, factor, flush=True)
    finally:
        engine.stop()

groups = {'sdxl': SDXL_MODELS, 'illustrations': (*ILLUSTRIOUS_MODELS, *PONY_MODELS), 'sd15': SD15}
# tests/sana_render.py exercises the two standalone SANA pipelines at full resolution.
assert set().union(*groups.values(), {'sana15','sprint'}) == set(supported_models(MODELS, storage.PLATFORM))
groups.update(sdxl_first=SDXL_MODELS[:3], sdxl_last=SDXL_MODELS[3:],
              illustrious=ILLUSTRIOUS_MODELS, pony=PONY_MODELS)
if group == 'upscalers':
    upscalers()
else:
    for key in groups[group]:
        with TemporaryDirectory(dir=root/'work') as folder:
            checkpoint(key, Path(folder))
