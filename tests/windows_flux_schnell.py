"""Generate a real image through the same file preparation and Comfy graph as the GUI."""
from pathlib import Path
import sys
import threading
from unittest.mock import Mock

from PIL import Image, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/dreamhild'))
from app import App
from dreamhild_workflows import base_graph
from engine import Engine
from seeds import png_values
from storage import CPU, ROOT, Store

event = threading.Event()
store = Store(lambda msg: print(msg, flush=True) if ' MB' not in msg else None, event)
store.runtime()
paths = App.prepare(Mock(), store, ['schnell'])
engine = Engine(CPU)
recipe = dict(model='schnell', width=256, height=256, seed=17,
              positive='An orange sailboat on a quiet lake, blue sky and soft clouds.', negative='')
try:
    engine.start(paths, print, event)
    thread_log = (ROOT/'logs/backend.log').read_text(encoding='utf-8')
    for line in thread_log.splitlines():
        if line.startswith('Dreamhild CPU:'):
            print(line, flush=True)
    graph = base_graph(recipe, {k: p.name for k,p in paths.items()})
    image, seconds = engine.render(graph, recipe, ROOT/'work/qa', lambda msg, percent: print(msg, flush=True),
                                   lambda preview: None, event)
    with Image.open(image) as result:
        assert result.size == (256, 256) and max(ImageStat.Stat(result.convert('RGB')).stddev) > 5
        metadata = png_values(result.info)
        assert metadata['checkpoint'] == paths['flux_model'].name
        assert metadata['seed'] == 17 and metadata['positive'] == recipe['positive']
    print('FLUX.1 [schnell] completed four steps in', seconds, 'seconds.')
finally:
    engine.stop()
