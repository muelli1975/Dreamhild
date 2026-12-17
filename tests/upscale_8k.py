"""Check actual UHD-2 rendering and that the source checkpoint is never required."""
import json
from pathlib import Path
import sys
from threading import Event

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import storage
from app import App
from dreamhild_workflows import MODELS, PROCEDURES, output_graph
from engine import Engine
from upscale_sizes import LONG, upscale_size

event = Event()
store = storage.Store(lambda msg: None, event)
store.runtime()
files = App.prepare(None, store, ['esrplus'])
names = {role: path.name for role, path in files.items()}
source_size = (1920, 1080)
target = upscale_size(source_size, LONG, '7680')
assert target == (7680, 4320)
recipe = dict(width=1920, height=1080, seed=4071)
filename = 'testchart.png'
def graph_for(model):
    return output_graph(dict(recipe, model=model), filename, names, 'esrplus', target[1],
                        False, method=PROCEDURES[1], upscale_target=target)
graph = graph_for('dream')
assert len(MODELS) == 24 and all(graph_for(model) == graph for model in MODELS)
model_loaders = [n for n in graph.values() if 'model_name' in n['inputs']]
assert len(model_loaders) == 1 and model_loaders[0]['inputs']['model_name'] == names['esrplus4']
engine = Engine(storage.CPU)
try:
    engine.start(files, print, event)
    img = Image.linear_gradient('L').rotate(90).resize(source_size).convert('RGB')
    draw = ImageDraw.Draw(img)
    for x in range(-800, 2000, 73):
        draw.line((x, 0, x+800, 1080), fill=(188,112,48), width=3)
    draw.ellipse((360, 240, 1560, 840), outline='ivory', width=8)
    img.save(engine.input / filename)
    path, elapsed = engine.render(graph, dict(recipe, source=filename, method=PROCEDURES[1], upscaler='esrplus'),
                                  storage.ROOT / 'work/qa', lambda msg, percent: print(msg, flush=True),
                                  lambda _: None, event)
    with Image.open(path) as image:
        assert image.size == target and image.mode == 'RGB'
        assert set(image.text) == {'prompt', 'workflow'}
        assert 'ImageUpscaleWithModel' in {n['class_type'] for n in json.loads(image.text['prompt']).values()}
        assert image.convert('L').getextrema()[0] < image.convert('L').getextrema()[1]
    print(f'{len(MODELS)} identical graphs; actual RGB PNG {target[0]}x{target[1]} in {elapsed:.1f} seconds', flush=True)
finally:
    engine.stop()
