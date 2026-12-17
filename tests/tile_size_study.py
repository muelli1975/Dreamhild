"""Paired, pixel-identical starting images for SD 1.5 tile sizes and SDXL full/tiled."""
from pathlib import Path
import json
import shutil
import sys
from threading import Event

from PIL import Image
import psutil

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import storage
from app import App
from engine import Engine
from dreamhild_workflows import BASE, PROCEDURES, REFINE, SD15_PASSES, SD15_PIXEL, base_graph, conditioning, node, output_graph, save

model, arm = sys.argv[1:3]
bridge = 'an old stone viaduct crossing a calm river at dawn, continuous arches, trees reflected in the water, landscape photograph'
portrait = 'a close-up photograph of an elderly violinist with wire-rimmed round glasses, face centered, fine wrinkles, silver curly hair, wearing a woven scarf, soft natural window light, detailed portrait'
scenes = {'bridge': (bridge, (1152, 768)), 'portrait': (portrait, (800, 1200))}
event = Event()
store = storage.Store(lambda msg: None, event)
store.runtime()
roles = ['dream_checkpoint' if model == 'dream' else model]
if arm == 'inputs':
    roles.append('ultra')
files = App.prepare(None, store, roles)
names = {k:v.name for k,v in files.items()}
engine = Engine(storage.CPU)
folder = storage.ROOT / 'work' / 'study'
folder.mkdir(exist_ok=True, parents=True)

def render(graph, recipe, name, size):
    path, elapsed = engine.render(graph, recipe, folder, lambda msg, percent: print(msg, flush=True), lambda _: None, event)
    with Image.open(path) as im:
        assert im.size == size and set(im.text) == {'prompt', 'workflow'}
    file = folder / (name + '.png')
    path.replace(file)
    peak = psutil.Process(engine.process.pid).memory_info().peak_wset / (1024**3)
    print(f'STUDY {model} {name} {size} {elapsed:.1f} sec; backend peak working set {peak:.2f} GiB', flush=True)
    return file

try:
    engine.start(files, print, event, tiled_refine=arm not in ('inputs','global'))
    if arm == 'inputs':
        for scene, (prompt, target) in scenes.items():
            w, h = (576, 384) if scene == 'bridge' else (512, 768)
            recipe = dict(width=w, height=h, positive=prompt, negative='watermark, text', model=model, seed=4071)
            base = Path('pilot/base.png') if scene == 'bridge' else render(base_graph(recipe,names),recipe,'portrait-base',(w,h))
            shutil.copyfile(base, engine.input/'base.png')
            graph = output_graph(recipe, 'base.png', names, 'ultra', target[1], False, method=PROCEDURES[1], upscale_target=target)
            render(graph, recipe, scene, target)
    else:
        scene = sys.argv[3]
        prompt, size = scenes[scene]
        recipe = dict(model=model, seed=4071, width=size[0], height=size[1], positive=prompt, negative='watermark, text')
        src = Path('inputs') / (scene + '.png')
        shutil.copyfile(src, engine.input/'source.png')
        steps = SD15_PASSES[SD15_PIXEL][0] if model == 'dream' else REFINE[model][0]
        if arm == 'global':
            graph = output_graph(recipe, 'source.png', names, 'lanczos', size[1], True, method=PROCEDURES[2])
            graph['52']['inputs'].update(steps=steps, denoise=.20)
        else:
            tile = int(arm)
            graph = conditioning(recipe, names)
            graph['8'] = node('LoadImage',image='source.png')
            _, cfg, sampler, scheduler, _ = BASE[model]
            graph['47'] = node('UltimateSDUpscaleNoUpscale',upscaled_image=['8',0],model=['1',0],
                               positive=['3',0],negative=['4',0],vae=['1',2],seed=4071,steps=steps,
                               cfg=cfg,sampler_name=sampler,scheduler=scheduler,denoise=.20,
                               mode_type='Linear',tile_width=tile,tile_height=tile,tile_padding=32,
                               mask_blur=8,seam_fix_mode='None',seam_fix_denoise=1.,seam_fix_width=64,
                               seam_fix_mask_blur=8,seam_fix_padding=16,force_uniform_tiles=True,
                               tiled_decode=False,batch_size=1)
            graph['99'] = save(['47',0],'variant')
        render(graph,recipe,scene+'-'+arm,size)
finally:
    engine.stop()
