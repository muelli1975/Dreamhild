"""Opt-in native integration check. Run in a disposable checkout with real weights."""
from pathlib import Path
import shutil, sys, threading
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import storage
from app import App
from engine import Engine
from dreamhild_workflows import MODELS, PROCEDURES, base_graph, output_graph, sizes_for
from results import read_base

event = threading.Event()
store = storage.Store(lambda msg: print(msg,flush=True),event)
compute = sys.argv[1]
runtime = storage.RUNTIMES[compute]
store.runtime(runtime)
if storage.UNIX_RUNTIME:
    store.verify_compute(runtime)
folder = storage.ROOT/'work'/'sana-check'
for key in ('sprint','sana15'):
    print('Testing', key, compute, flush=True)
    files = App.prepare(None,store,[key])
    names = {role:path.name for role,path in files.items()}
    w,h = sizes_for(key)[0]
    recipe = dict(model=key,checkpoint=MODELS[key],width=w,height=h,seed=3002,
                  positive='A red sailing boat on a mountain lake in bright sunlight.',
                  negative='blur' if key=='sana15' else '')
    engine = Engine(compute)
    def render(graph,metadata,size):
        path,_ = engine.render(graph,metadata,folder,
            lambda text,percent: print(text,flush=True),lambda im:None,event)
        with Image.open(path) as im:
            assert im.size==size and im.convert('L').getextrema()[0]<im.convert('L').getextrema()[1]
            assert 'prompt' in im.text and 'workflow' in im.text
        return path
    try:
        engine.start(files,print,event)
        base = render(base_graph(recipe,names),recipe,(w,h))
        result = read_base(base)[0]
        for field in ('model','width','height','seed','positive','negative'):
            assert result[field]==recipe[field],(field,result)
        shutil.copyfile(base,engine.input/'base.png')
        graph = output_graph(recipe,'base.png',names,'lanczos',2*h,False,method=PROCEDURES[1])
        render(graph,dict(recipe,source=base.name,method=PROCEDURES[1],upscaler='lanczos'),(2*w,2*h))
        print('Verified SANA base, PNG and upscale',key,compute,flush=True)
    finally:
        engine.stop()
