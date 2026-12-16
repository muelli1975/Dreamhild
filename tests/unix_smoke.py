"""Use an installed native package to exercise real image inference and metadata.
Run with that package's Python and --compute cpu/nvidia/amd/mps.
"""
import argparse
import json
from pathlib import Path
import shutil
import sys
from threading import Event
from PIL import Image, ImageDraw

parser = argparse.ArgumentParser()
parser.add_argument('package',type=Path)
parser.add_argument('--compute',default='cpu')
args=parser.parse_args()
sys.path.insert(0,str(args.package.resolve()/'_internal'))
import storage
from app import App
from engine import Engine
from dreamhild_workflows import MODELS, LCM_LATENT, LCM_PIXEL, base_graph, output_graph

assert storage.UNIX_RUNTIME and args.compute in storage.COMPUTE_DEVICES
event=Event()
store=storage.Store(print,event)
key=storage.RUNTIMES[args.compute]
store.runtime(key)
store.verify_compute(key)
files=App.prepare(None,store,['dream_checkpoint','lcm','ultra'])
names={role:path.name for role,path in files.items()}
recipe=dict(model='dream',checkpoint=MODELS['dream'],width=192,height=128,seed=42,
            positive='a lantern on a wooden table',negative='',base_pass='lcm')
engine=Engine(args.compute)
folder=storage.ROOT/'work/qa'

def render(graph,metadata,size):
    path,_=engine.render(graph,metadata,folder,
              lambda text,percent:print(text,flush=True),lambda im:None,event)
    with Image.open(path) as im:
        assert im.size==size and im.convert('L').getextrema()[0]<im.convert('L').getextrema()[1]
        assert 'prompt' in im.text and 'workflow' in im.text
    return path

try:
    engine.start(files,print,event)
    base=render(base_graph(recipe,names),recipe,(192,128))
    shutil.copyfile(base,engine.input/'lcm.png')
    for method,slot,denoise in ((LCM_LATENT,'16',.55),(LCM_PIXEL,'52',.35)):
        graph=output_graph(recipe,'lcm.png',names,'ultra',256,True,method=method,fresh=True)
        assert (graph[slot]['inputs']['steps'],graph[slot]['inputs']['denoise'])==(4,denoise)
        render(graph,dict(recipe,source=base.name,method=method,
                          upscaler='ultra' if method==LCM_PIXEL else None),(384,256))
    print('Native LCM base / latent / pixel refinement verified:',args.compute,flush=True)
finally:
    engine.stop()
