"""Verify the shipped setup, native Comfy API and real UltraSharp model on CPU."""
from pathlib import Path
import shutil
import json
import sys
import threading
import time
from PIL import Image, ImageChops, ImageDraw, ImageStat

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from language import tr
import storage
from engine import Engine
from dreamhild_workflows import PROCEDURES, base_graph, output_graph

def generate_during_download():
    import hashlib
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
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
            if callback_errors:
                raise callback_errors[0]
            time.sleep(.025)
        assert until(),app.status.get()
    root=tk.Tk()
    # Report dialogs as test failures on headless runners instead of waiting
    # for a user to dismiss one inside Tk's nested event loop.
    root.tk.eval('proc tk_messageBox {args} {error "Unexpected test dialog: $args"}')
    callback_errors = []
    root.report_callback_exception = lambda kind, value, tb: callback_errors.append(value)
    with patch('app.load_json', return_value={'compute':storage.CPU}):
        app=App(root)
    assert app.active_compute == app.engine.compute == storage.CPU
    from upscalers import UPSCALERS
    assert 'kandinsky' not in app.available_upscalers
    assert all(UPSCALERS['kandinsky'] not in m.choices for m in (app.up_menu,app.final_menu))
    assert app.unavailable_choice(dict(up=UPSCALERS['kandinsky']))
    assert not app.unavailable_choice(dict(up=UPSCALERS['seedvr7']))
    app.output=storage.ROOT/'work/qa'
    sampler_updates=[]
    app.status.trace_add('write',lambda *_:sampler_updates.append(app.status.get()) if tr('Bild wird generiert') in app.status.get() else None)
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
                assert all(tr('{} · Schritt {:g} von {:g}',tr('Bild wird generiert'),n,30) in sampler_updates for n in (1,30)),sampler_updates
                assert app.preloader.active and app.base and app.base[1]['seed']==12
                from prompting import NEGATIVE
                assert app.base[1]['negative'] == NEGATIVE['dream']
                assert {'BadDream','UnrealisticDream'} <= {Path(name).stem for name in app.engine.api('/embeddings')}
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


def check_classic_hires(store,event,report):
    # Use every original model and execute the real custom node on the CPU runner.
    # Reduce the intermediate canvas, tile size and sampling steps for this smoke image.
    from dreamhild_workflows import SIGNATURE
    from app import App
    for key,width,height,output_width in [('dream',128,72,3840),('photon',72,128,1215),
                                          ('rev',128,72,3840),
                                          ('cyber',72,128,1215)]:
        checkpoint=store.ensure(key)[0]
        final = 'remacri' if key=='dream' else 'ultra'
        paths=App.prepare(None,store,[key+'_hires',final])
        paths['checkpoint']=checkpoint
        engine=Engine(storage.CPU)
        try:
            engine.start(paths,report,event)
            assert 'UltimateSDUpscale' in engine.api('/object_info/UltimateSDUpscale')
            im=Image.new('RGB',(width,height),'navy')
            ImageDraw.Draw(im).ellipse((20,8,66,54),fill='gold')
            im.save(engine.input/'classic.png')
            recipe=dict(model=key,width=width,height=height,seed=12,positive='a red apple',negative='')
            graph=output_graph(recipe,'classic.png',{k:p.name for k,p in paths.items()},None,2160,True,method=SIGNATURE,final_upscaler=final)
            graph['41']['inputs']['height']=64
            if key not in ('rev','cyber'):
                graph['10']['inputs']['steps']=2
            hires_steps = graph['10']['inputs']['steps']
            graph['47']['inputs'].update(steps=2,tile_width=96,tile_height=96,tile_padding=8)
            nodes=[]
            def node_status(text,percent):
                nodes.append((text,percent))
            def preview(image):
                if nodes:
                    latest=nodes[-1][0]
                    assert latest != tr('Bilddetails werden kachelweise verfeinert')
                    assert not latest.startswith(tr('Kachel {} von {} wird verfeinert',1,1).split('1')[0])
            result,duration=engine.render(graph,dict(recipe,source='classic.png',method=SIGNATURE,final_upscaler=final),storage.ROOT/'work/qa',node_status,preview,event)
            first_step = tr('{} · Schritt {:g} von {:g}',tr('Bilddetails werden verfeinert'),1,hires_steps)
            assert (first_step,100/hires_steps) in nodes,nodes
            assert any(title == tr('Bilddetails werden kachelweise verfeinert') for title,_ in nodes),nodes
            assert any(title.startswith(tr('Kachel {} von {} · Schritt {:g} von {:g}',1,1,1,1).split('1')[0])
                       and percent == 100 for title,percent in nodes),nodes
            from upscalers import UPSCALERS
            final_title = tr('Bild wird mit {} hochskaliert', UPSCALERS[final])
            assert any(title.startswith(final_title) and percent is not None for title,percent in nodes),nodes
            assert any(title == tr('Bild wird gespeichert') and percent is None for title,percent in nodes),nodes
            print('Observed Comfy sampler, Ultimate SD Upscale, upscaler and save node events.')
            with Image.open(result) as image:
                assert paths[final].name in image.info['workflow'] and paths[final].name in image.info['prompt']
                assert image.size==(output_width,2160) and image.convert('L').getextrema()[0]<image.convert('L').getextrema()[1]
            print(f'{key}: all three real upscalers and UltimateSDUpscale executed; reduced intermediate test, final {output_width}x2160 ({duration:.1f}s).')
        finally:engine.stop()

def check_sd15_hires(store,event,report):
    """Run both SD 1.5 passes with the real checkpoint and its integrated VAE."""
    from dreamhild_workflows import SD15_LATENT, SD15_PIXEL, MODELS
    from app import App
    from prompting import NEGATIVE
    for key in ('rev','cyber'):
        checkpoint, = store.ensure(key)
        engine = Engine(storage.CPU)
        final = 'remacri' if key=='rev' else 'ultra'
        files=App.prepare(None,store,dict.fromkeys(['ultra',final]))
        files['checkpoint']=checkpoint
        try:
            engine.start(files,report,event)
            recipe = dict(model=key,width=128,height=96,seed=12,
                          positive='a clock on a wooden table',negative=NEGATIVE[key])
            graph = output_graph(recipe,'unused.png',{'checkpoint':checkpoint.name},'lanczos',
                                 192,True,method=SD15_LATENT,fresh=True)
            # Shorten only the base pass. Exercise both Hires presets at full strength.
            graph['6']['inputs']['steps'] = 2
            latent = graph['16']['inputs']
            assert (latent['steps'],latent['denoise']) == (20,.55)
            result, elapsed = engine.render(graph,dict(recipe,source='sd15.png',method=SD15_LATENT),storage.ROOT/'work/qa',
                                            lambda msg,percent:report(msg),lambda im:None,event)
            with Image.open(result) as image:
                assert image.size == (256,192) and 'workflow' in image.info and 'prompt' in image.info
                low,high = image.convert('L').getextrema()
                assert low < high
                image.resize((128,96)).save(engine.input/'sd15.png')
            print(f'{MODELS[key]}: CPU base (2 steps) + latent 2x (20 steps, denoise 0.55), PNG verified ({elapsed:.1f}s).',flush=True)
            graph = output_graph(recipe,'sd15.png',{k:p.name for k,p in files.items()},
                                 'ultra',288,True,method=SD15_PIXEL,final_upscaler=final)
            pixel = graph['52']['inputs']
            assert (pixel['steps'],pixel['denoise']) == (15,.35)
            result, elapsed = engine.render(graph,dict(recipe,source='sd15.png',method=SD15_PIXEL,upscaler='ultra',final_upscaler=final),storage.ROOT/'work/qa',
                                            lambda msg,percent:report(msg),lambda im:None,event)
            with Image.open(result) as image:
                assert image.size==(384,288) and 'workflow' in image.info and 'prompt' in image.info
                assert files[final].name in image.info['workflow'] and files[final].name in image.info['prompt']
                low,high=image.convert('L').getextrema()
                assert low < high
            print(f'{MODELS[key]}: UltraSharp + 15 steps (denoise 0.35) + {final}, PNG verified ({elapsed:.1f}s).',flush=True)
        finally:
            engine.stop()


def check_lcm(store,event,report):
    """Small real CPU smoke test: LCM base, latent 2× and pixel 2×."""
    from dreamhild_workflows import LCM_LATENT, LCM_PIXEL, MODELS
    from app import App
    from seeds import png_values
    files=App.prepare(None,store,['dream_checkpoint','lcm','ultra'])
    names={key:path.name for key,path in files.items()}
    recipe=dict(model='dream',checkpoint=MODELS['dream'],width=192,height=128,seed=42,
                positive='a lantern on a wooden table',negative='',base_pass='lcm')
    engine=Engine(storage.CPU)
    folder=storage.ROOT/'work/qa'
    def render(graph,metadata,size):
        path,_=engine.render(graph,metadata,folder,
                            lambda msg,percent:report(msg),lambda im:None,event)
        with Image.open(path) as image:
            assert image.size==size and image.convert('L').getextrema()[0]<image.convert('L').getextrema()[1]
            assert 'prompt' in image.text and 'workflow' in image.text
            assert json.loads(image.text['prompt'])['81']['inputs']['sampling']=='lcm'
        return path
    try:
        engine.start(files,report,event)
        base=render(base_graph(recipe,names),recipe,(192,128))
        with Image.open(base) as im:
            assert png_values(im.info)['base_pass']=='lcm'
        import shutil
        shutil.copyfile(base,engine.input/'lcm.png')
        for method,slot,denoise in ((LCM_LATENT,'16',.55),(LCM_PIXEL,'52',.35)):
            graph=output_graph(recipe,'lcm.png',names,'ultra',256,True,method=method,fresh=True)
            assert (graph[slot]['inputs']['steps'],graph[slot]['inputs']['denoise'])==(4,denoise)
            render(graph,dict(recipe,source=base.name,method=method,
                              upscaler='ultra' if method==LCM_PIXEL else None),(384,256))
        print('Actual SD 1.5 LCM 6-step base and both 4-step Hires passes verified on Windows CPU.',flush=True)
    finally:
        engine.stop()


def check_two_pass(store, event, report, key):
    """Render a small image with the actual checkpoint and verify the saved ComfyUI graphs on Windows."""
    from dreamhild_workflows import BASE, LATENT_TWO_PASS, SDXL_MODELS
    from prompting import NEGATIVE, POSITIVE
    checkpoint, = store.ensure(key)
    steps, cfg, sampler, scheduler, _ = BASE[key]
    engine = Engine(storage.CPU)
    recipe = dict(model=key,width=128,height=96,seed=12,
                  positive=', '.join(filter(None, (POSITIVE[key], 'red apple on a wooden table'))),negative=NEGATIVE[key])
    try:
        engine.start({'checkpoint':checkpoint}, report, event)
        base, _ = engine.render(base_graph(recipe, checkpoint.name), recipe, storage.ROOT/'work/qa',
                                lambda msg,percent:report(msg), lambda im:None, event)
        shutil.copyfile(base, engine.input/'saved.png')
        for method,target in ((LATENT_TWO_PASS,192),(PROCEDURES[2],144)):
            graph = output_graph(recipe,'saved.png',{'checkpoint':checkpoint.name},'lanczos',
                                 target,True,method=method,fresh=method==LATENT_TWO_PASS)
            if method == LATENT_TWO_PASS:
                assert [graph[k]['inputs']['denoise'] for k in ('6','16','19')] == [1,.55,.45]
                assert [graph[k]['inputs']['steps'] for k in ('6','16','19')] == [steps,15,15]
            else:
                suffix = 'Tiled' if key in SDXL_MODELS else ''
                assert graph['51']['class_type'] == 'VAEEncode' + suffix
                assert graph['53']['class_type'] == 'VAEDecode' + suffix
            result,elapsed = engine.render(graph,dict(recipe,source='saved.png',method=method),
                                           storage.ROOT/'work/qa',lambda msg,percent:report(msg),lambda im:None,event)
            with Image.open(result) as image:
                assert image.size == (target*4//3,target) and 'workflow' in image.info
                assert set(image.text)=={'prompt','workflow'}
                assert set(json.loads(image.info['workflow'])['extra'])=={'ds'}
                assert image.convert('L').getextrema()[0] < image.convert('L').getextrema()[1]
                actual = json.loads(image.info['prompt'])
                assert actual['1']['inputs']['ckpt_name']==checkpoint.name
                for k, node in graph.items():
                    if node['class_type']=='KSampler':
                        assert actual[k]['inputs']==node['inputs']
                        assert node['inputs']['scheduler']==scheduler and node['inputs']['sampler_name']==sampler
                        assert node['inputs']['cfg']==cfg
                print(f'{key} {method} {image.size} CPU {elapsed:.1f}s, PNG and sampler settings verified.',flush=True)
            if method == LATENT_TWO_PASS:
                reused = output_graph(recipe, 'saved.png', {'checkpoint':checkpoint.name}, 'lanczos',
                                      target, True, method=method, fresh=False)
                for k in ('16', '19'):
                    assert reused[k] == graph[k]
                rebuilt, _ = engine.render(reused, dict(recipe, source='saved.png', method=method),
                                           storage.ROOT/'work/qa', lambda msg,percent:report(msg), lambda im:None, event)
                with Image.open(result) as direct, Image.open(rebuilt) as from_png:
                    assert direct.size == from_png.size
                    difference = ImageChops.difference(direct.convert('RGB'), from_png.convert('RGB'))
                    assert difference.getbbox()
                    print(f'Direct vs PNG latent refinement: seed 12, {direct.size}, '
                          f'mean absolute RGB difference {sum(ImageStat.Stat(difference).mean)/3:.2f} / 255.', flush=True)
    finally:
        engine.stop()


def check_seedvr_tiles(store, event, report):
    # Both diffusion checkpoints share this VAE. Isolate its real encode/decode
    # nodes so the progress check needs neither checkpoint nor a GPU.
    from dreamhild_workflows import node, SEEDVR_VAE_TILES
    from language import configure_language
    configure_language('de')
    vae = store.download(storage.CAT['seedvr'][1])
    engine = Engine(storage.CPU)
    try:
        engine.start({'seed_vae': vae}, report, event)
        Image.new('RGB', (896, 64), 'navy').save(engine.input / 'seedvr-progress.png')
        graph = {
            '8': node('LoadImage', image='seedvr-progress.png'),
            '42': node('VAELoader', vae_name=vae.name),
            '44': node('VAEEncodeTiled', pixels=['8', 0], vae=['42', 0], **SEEDVR_VAE_TILES),
            '47': node('VAEDecodeTiled', samples=['44', 0], vae=['42', 0], **SEEDVR_VAE_TILES),
            '99': node('SaveImage', images=['47', 0], filename_prefix='seedvr-progress'),
        }
        seen = []
        def status(message, percent):
            if ' · Kachel ' in message:
                seen.append((message, percent))
                print(message, percent, flush=True)

        recipe = dict(source='seedvr-progress.png', upscaler='seedvr', method=PROCEDURES[1])
        engine.render(graph, recipe, storage.ROOT / 'work/qa', status, lambda image: None, event)
        expected = [(f'Bild wird kachelweise {phase} · Kachel {i} von 2', 50 * i)
                    for phase in ('kodiert', 'dekodiert') for i in (1, 2)]
        assert seen == expected, seen
    finally:
        engine.stop()


def main():
    event=threading.Event()
    last_report=[0.0]
    def report(msg):
        if time.monotonic()-last_report[0] > 4 or ' MB' not in msg:
            print(msg,flush=True)
            last_report[0]=time.monotonic()
    store=storage.Store(report,event)
    store.runtime()
    if '--seedvr-tiles' in sys.argv:
        check_seedvr_tiles(store, event, report)
        return
    if "--two-pass" in sys.argv:
        args = sys.argv[sys.argv.index("--two-pass")+1:]
        check_two_pass(store,event,report,args[0] if args else "illsemi")
        return
    check_lcm(store,event,report)
    check_sd15_hires(store,event,report)
    from assistant_backend import complete, prepare_assistant
    import ctypes
    import os
    import subprocess
    cuda_server, _ = prepare_assistant(store, 'assistant_cuda_custom')
    runtime_dll = cuda_server.with_name('cudart64_12.dll')
    runtime_dll.unlink()
    assert prepare_assistant(store, 'assistant_cuda_custom') == (cuda_server, None)
    with os.add_dll_directory(str(cuda_server.parent)):
        for dll in ('cudart64_12.dll', 'cublasLt64_12.dll', 'cublas64_12.dll'):
            ctypes.WinDLL(str(cuda_server.with_name(dll)))
    assert cuda_server.with_name('ggml-cuda.dll').is_file()
    subprocess.run([str(cuda_server), '--version'], check=True, timeout=30)
    print('CUDA server launches and Windows loads repaired CUDA 12.4 libraries.', flush=True)
    assistant, model = prepare_assistant(store, 'assistant')
    streamed = []
    reply = complete(assistant, model, [{'role':'user','content':
        'Ändere Entwurf 7: "Ein Wald bei Mondschein." Ergänze einen roten Regenschirm. Der Bildprompt soll Englisch sein.'}], event, report, edit_index=7, model_key='z', preview=streamed.append)
    assert any(streamed)
    draft, = reply['drafts']
    assert draft['index'] == 7 and 'umbrella' in draft['prompt'].lower(), reply
    print('Local Qwen prompt revision on the Windows CPU runtime passed.', flush=True)
    ultra,=store.ensure('ultra')
    engine=Engine(storage.CPU)
    try:
        engine.start({'ultra':ultra},report,event)
        for name in ['VOSR2ModelLoader','VOSR2Upscale','SeedVR2Preprocess','SeedVR2Conditioning',
                     'LatentUpscaleBy','LoraLoader','EmptySD3LatentImage','ModelSamplingAuraFlow','CLIPLoader',
                     'ConditioningZeroOut','SeedVR2PostProcessing','CheckpointLoaderSimple','CLIPSetLastLayer','KSampler','UpscaleModelLoader']:
            info=engine.api('/object_info/'+name)
            if name not in info:raise AssertionError('Knoten fehlt: '+name)
        img=Image.new('RGB',(64,64),'navy')
        ImageDraw.Draw(img).ellipse((12,8,50,53),fill='gold')
        img.save(engine.input/'test.png')
        recipe=dict(width=64,height=64,seed=1)
        graph=output_graph(recipe,'test.png',{'ultra':ultra.name},'ultra',128,False)
        file,elapsed=engine.render(graph,dict(recipe,source='test.png',method=PROCEDURES[1],upscaler='ultra'),storage.ROOT/'work/qa',lambda msg,percent:report(msg),lambda im:None,event)
        with Image.open(file) as out:
            print('PNG text keys:', sorted(out.text),flush=True)
            assert 'prompt' in out.text and 'workflow' in out.text and 'dreamhild' not in out.text
            assert '99' in json.loads(out.text['prompt'])
            assert out.size==(128,128) and len(out.getcolors(128*128))>3
        print(f'Actual 4x-UltraSharp CPU inference, resize to 128x128 and PNG metadata OK ({elapsed:.1f}s).')
    finally:
        engine.stop()
    store.ensure('dream')
    generate_during_download()
    check_classic_hires(store,event,report)
    from prompting import NEGATIVE, POSITIVE
    checkpoint, = store.ensure('pony')
    glasses, = store.ensure('glasses')
    positive = POSITIVE['pony'] + 'a clock on a wooden table'
    negative = NEGATIVE['pony']
    recipe = dict(model='pony', glasses=True, seed=12, width=128, height=128, positive=positive, negative=negative)
    try:
        engine.start({'checkpoint': checkpoint, 'glasses': glasses}, report, event)
        graph = base_graph(recipe, dict(checkpoint=checkpoint.name,glasses=glasses.name))
        assert graph['6']['inputs']['steps'] == 30 and graph['6']['inputs']['cfg'] == 5
        graph['6']['inputs']['steps'] = 2
        result, _ = engine.render(graph, recipe, storage.ROOT/'work/qa',
                                  lambda msg, percent: report(msg), lambda im: None, event)
        with Image.open(result) as image:
            from seeds import png_values
            for field in ('prompt','workflow'):
                values=png_values({field:image.text[field]})
                assert values['seed']==12 and values.get('glasses'), (field,values)
                assert values['positive'].split()==(positive+', 3dglasses').split(), (field,values)
            low, high = image.convert('L').getextrema()
            assert image.size == (128, 128) and low < high
        print('CyberRealistic Pony: real checkpoint and 3D Glasses LoRA, two sampling steps.', flush=True)
    finally:
        engine.stop()

if __name__=='__main__':main()
