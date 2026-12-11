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

def generate_during_download():
    import hashlib
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from functools import partial
    from unittest.mock import patch
    import tkinter as tk
    from app import App,SIZE_LABELS
    from dreamhild_workflows import MODELS,SD15_SIZES
    release=threading.Event()
    started=threading.Event()
    block=bytes(1024*1024)
    class Transfer(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header('Content-Length',str(16*len(block)))
            self.end_headers()
            for index in range(16):
                self.wfile.write(block)
                self.wfile.flush()
                if index==1:started.set()
                if index>0:release.wait(30)
        def log_message(self,*_):pass
    def pump(until,seconds):
        deadline=time.monotonic()+seconds
        while not until() and time.monotonic()<deadline:
            root.update()
            time.sleep(.025)
        assert until(),app.status.get()
    root=tk.Tk()
    app=App(root)
    app.engine.start=partial(app.engine.start,cpu=True)
    app.output=storage.ROOT/'work/qa'
    with ThreadingHTTPServer(('127.0.0.1',0),Transfer) as server:
        Thread=threading.Thread
        Thread(target=server.serve_forever,daemon=True).start()
        spec=dict(path='work/test-transfer.bin',size=len(block)*16,sha256=hashlib.sha256(block*16).hexdigest(),
                  url=f'http://127.0.0.1:{server.server_port}/transfer')
        try:
            SD15_SIZES.append((192,128))
            with patch.dict(SIZE_LABELS,{'192 × 128':'192 × 128 (3:2)'}),patch.dict(storage.CAT,photon=[spec]):
                app.restore(dict(model=MODELS['dream'],size='192 × 128',seed='12',prompt='a red apple'))
                app.preloader.begin(('photon',))
                pump(started.is_set,15)
                app.preloader.dismiss()
                assert app.preloader.active and not app.busy
                app.start.invoke()
                assert app.busy and app.preloader.active
                pump(lambda:not app.busy,360)
                assert app.preloader.active and app.base and app.base[1]['seed']==12
                assert app.base_image.size==(192,128) and app.base_image.convert('L').getextrema()[0]<app.base_image.convert('L').getextrema()[1]
                release.set()
                pump(lambda:not app.preloader.active,60)
                assert (storage.ROOT/spec['path']).read_bytes()==block*16
                print(f'DreamShaper 8 generated while an independent HTTP download was active in the hidden download window ({app.base[2]:.1f}s).')
        finally:
            release.set()
            app.preloader.abort()
            app.engine.stop()
            server.shutdown()
            root.destroy()
            SD15_SIZES.remove((192,128))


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
    store.ensure('dream')
    generate_during_download()

if __name__=='__main__':main()
