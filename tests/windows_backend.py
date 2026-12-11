"""Verify the shipped setup, native Comfy API and real UltraSharp model on CPU."""
from pathlib import Path
import sys
import threading
import time
from PIL import Image, ImageDraw

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import storage
from engine import Engine
from dreamhild_workflows import base_graph, output_graph

def main():
    event=threading.Event()
    last_report=[0.0]
    def report(msg):
        if time.monotonic()-last_report[0] > 4 or ' MB' not in msg:
            print(msg,flush=True)
            last_report[0]=time.monotonic()
    store=storage.Store(report,event)
    store.runtime()
    ultra,=store.ensure('ultra')
    engine=Engine()
    try:
        engine.start({'ultra':ultra},report,event,cpu=True)
        for name in ['VOSR2ModelLoader','VOSR2Upscale','SeedVR2Preprocess','SeedVR2Conditioning',
                     'LatentUpscaleBy','LoraLoader','ImageCrop','EmptySD3LatentImage','ModelSamplingAuraFlow','CLIPLoader',
                     'ConditioningZeroOut','SeedVR2PostProcessing','CheckpointLoaderSimple','CLIPSetLastLayer','KSampler','UpscaleModelLoader']:
            info=engine.api('/object_info/'+name)
            if name not in info:raise AssertionError('Knoten fehlt: '+name)
        img=Image.new('RGB',(64,64),'navy')
        ImageDraw.Draw(img).ellipse((12,8,50,53),fill='gold')
        img.save(engine.input/'test.png')
        recipe=dict(width=64,height=64,seed=1)
        graph=output_graph(recipe,'test.png',{'ultra':ultra.name},'ultra',128,False)
        file,elapsed=engine.render(graph,recipe,storage.ROOT/'work/qa','UltraSharp',report,lambda im:None,event)
        with Image.open(file) as out:
            assert out.size==(128,128) and 'dreamhild' in out.info and len(out.getcolors(128*128))>3
        print(f'Actual 4x-UltraSharp CPU inference, resize to 128x128 and PNG metadata OK ({elapsed:.1f}s).')
    finally:
        engine.stop()
    checkpoint, = store.ensure('dream')
    recipe=dict(model='dream',width=192,height=128,seed=12,subject='a red apple',positive='a red apple',negative='')
    try:
        engine.start({'checkpoint':checkpoint},report,event,cpu=True)
        graph=base_graph(recipe,{'checkpoint':checkpoint.name})
        file,elapsed=engine.render(graph,recipe,storage.ROOT/'work/qa','DreamShaper',report,lambda im:None,event)
        with Image.open(file) as out:
            assert out.size==(192,128) and 'dreamhild' in out.info and out.convert('L').getextrema()[0]<out.convert('L').getextrema()[1]
        print(f'DreamShaper 8 CPU generation and original checkpoint SHA-256 verified ({elapsed:.1f}s).')
    finally:
        engine.stop()

if __name__=='__main__':main()
