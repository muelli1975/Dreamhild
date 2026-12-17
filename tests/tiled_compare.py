"""Render one seeded input, a pixel upscale and a tiled refinement for visual review."""
from pathlib import Path
import json
import shutil
import sys
from threading import Event

from PIL import Image, ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import storage
from app import App
from dreamhild_workflows import BASE, PROCEDURES, REFINE, SD15_PASSES, SD15_PIXEL, base_graph, conditioning, node, output_graph, resize, save
from engine import Engine

model = sys.argv[1]
recipe = dict(model=model, width=576, height=384, seed=4071,
              positive='an old stone viaduct crossing a calm river at dawn, continuous arches, trees reflected in the water, landscape photograph',
              negative='watermark, text')
event = Event()
store = storage.Store(lambda msg: None, event)
store.runtime()
files = App.prepare(None, store, ['dream_checkpoint' if model == 'dream' else model, 'ultra'])
names = {k: v.name for k, v in files.items()}
engine = Engine(storage.CPU)
folder = storage.ROOT / 'work' / 'comparison'
width, height = 1125, 750
# Compare the same sampling budget as the regular pixel refinement in Dreamhild.
steps = SD15_PASSES[SD15_PIXEL][0] if model == 'dream' else REFINE[model][0]
denoise = 0.20

def render(graph, name, size):
    path, elapsed = engine.render(graph, recipe, folder, lambda msg, percent: print(msg, flush=True),
                                  lambda _: None, event)
    with Image.open(path) as image:
        assert image.size == size and image.convert('L').getextrema()[0] < image.convert('L').getextrema()[1]
        assert set(image.text) == {'prompt', 'workflow'}
        assert json.loads(image.text['prompt'])['99']['class_type'] == 'SaveImage'
    out = folder / (name + '.png')
    path.replace(out)
    print(f'{name}: {size} in {elapsed:.1f} s', flush=True)
    return out

try:
    engine.start(files, print, event, tiled_refine=True)
    base = render(base_graph(recipe, names), 'base', (576, 384))
    shutil.copyfile(base, engine.input / 'source.png')
    graph = output_graph(recipe, 'source.png', names, 'ultra', height, False, method=PROCEDURES[1])
    plain = render(graph, 'upscale', (width, height))
    graph.update(conditioning(recipe, names))
    _, cfg, sampler, scheduler, _ = BASE[model]
    tile = int(sys.argv[2]) if len(sys.argv) > 2 else (768 if model == 'dream' else 1024)
    graph['47'] = node('UltimateSDUpscaleNoUpscale', upscaled_image=['50', 0], model=['1', 0],
                       positive=['3', 0], negative=['4', 0], vae=['1', 2], seed=recipe['seed'],
                       cfg=cfg, sampler_name=sampler, scheduler=scheduler, steps=steps, denoise=denoise,
                       mode_type='Linear', tile_width=tile, tile_height=tile, tile_padding=32,
                       mask_blur=8, seam_fix_mode='None', seam_fix_denoise=1., seam_fix_width=64,
                       seam_fix_mask_blur=8, seam_fix_padding=16, force_uniform_tiles=True,
                       tiled_decode=False, batch_size=1)
    graph['54'] = resize(['47', 0], width, height)
    graph['99'] = save(['54', 0], 'variant')
    refined = render(graph, 'tiled', (width, height))
    with Image.open(plain) as a, Image.open(refined) as b:
        assert ImageChops.difference(a.convert('RGB'), b.convert('RGB')).getbbox()
    if model != 'dream':
        graph = output_graph(recipe, 'source.png', names, 'ultra', height, True, method=PROCEDURES[2])
        graph['52']['inputs'].update(steps=steps, denoise=denoise, cfg=cfg, sampler_name=sampler, scheduler=scheduler)
        render(graph, 'global', (width, height))
finally:
    engine.stop()
