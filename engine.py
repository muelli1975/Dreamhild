"""Private ComfyUI server with progress, intermediate images and isolated output."""
from __future__ import annotations
from language import tr
import io
import json
import os
from pathlib import Path
from technical_logs import start_logged
import shutil
import socket
import struct
import subprocess
import time
from urllib import error, request
import uuid
from PIL import Image, PngImagePlugin
import websocket
from upscalers import UPSCALERS
from storage import ROOT, RES, MAIN, PYTHON, NO_WINDOW, Cancelled, check, write_json

SAMPLERS = {'KSampler', 'SamplerCustomAdvanced'}
STAGES = {
    'LoadImage':'Grundbild öffnen', 'CLIPTextEncode':'Prompt verarbeiten',
    'ImageScale':'Bildgröße anpassen', 'ImageCrop':'Bild zuschneiden',
    'LatentUpscaleBy':'Bild vergrößern', 'ImageUpscaleWithModel':'Bild hochskalieren',
    'UltimateSDUpscale':'Bilddetails kachelweise verfeinern',
    'VOSR2Upscale':'Bild entrauschen und skalieren', 'SaveImage':'Bild speichern',
    'VAEDecode':'Bild zusammensetzen', 'VAEDecodeTiled':'Bild zusammensetzen',
    'VAEEncode':'Bild für die Verfeinerung vorbereiten', 'VAEEncodeTiled':'Bild für die Verfeinerung vorbereiten',
    'SeedVR2Preprocess':'Bild für SeedVR2 vorbereiten', 'SeedVR2PostProcessing':'Skalierung abschließen',
}


def stage_label(node_id, kind):
    if kind in SAMPLERS:
        return tr('Grundbild generieren' if node_id=='6' else 'Bilddetails verfeinern')
    if 'Loader' in kind:
        return tr('Upscaler laden' if kind in ('UpscaleModelLoader','VOSR2ModelLoader') else 'Modell laden')
    return tr(STAGES.get(kind,'Bildverarbeitung vorbereiten'))


class Engine:
    def __init__(self):
        self.process = None
        self.signature = None
        self.http = request.build_opener(request.ProxyHandler({}))
        self.input = ROOT/'work/input'
        self.tempout = ROOT/'work/render'

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(6)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.process = None
        self.signature = None

    def api(self, path, body=None, timeout=12):
        data = json.dumps(body).encode() if body is not None else None
        req = request.Request(self.url + path, data=data, headers={'Content-Type':'application/json'})
        try:
            with self.http.open(req, timeout=timeout) as response:
                return json.loads(response.read() or b'{}')
        except error.HTTPError as exc:
            detail = exc.read().decode(errors='replace')[:1800]
            raise RuntimeError(f'ComfyUI {exc.code}: {detail}') from exc

    def start(self, files, status, event, *, cpu=False):
        # A VOSR bundle must live below models/vosr2 for its upstream loader.
        model_root = files.get('vosr_root',ROOT/'models')
        config = {}
        for role, category in [('checkpoint','checkpoints'),('ultra','upscale_models'),
                               ('classic_first','upscale_models'),('siax','upscale_models'),
                               ('flux_vae','vae'),('flux_text','text_encoders'),('flux_model','diffusion_models'),
                               ('z_vae','vae'),('z_text','text_encoders'),('z_model','diffusion_models'),('dmd','loras'),
                               ('seed_vae','vae'),('seed_model','diffusion_models')]:
            if role in files:
                config[role] = {'base_path':str(files[role].parent),category:'.'}
        for role in (*UPSCALERS,'esrplus2','esrplus4'):
            if role in files:
                config[role]={'base_path':str(files[role].parent),'upscale_models':'.'}
        if 'classic_first' in files:
            config['dreamhild_hires_nodes']={'base_path':str(RES/'vendor/hires'),'custom_nodes':'.'}
        signature = (str(model_root),json.dumps(config,sort_keys=True),cpu)
        if self.process and self.process.poll() is None and self.signature == signature:
            return
        self.stop()
        status(tr('Starte ComfyUI …'))
        work = ROOT/'work'
        static = work/'frontend'
        for path in (static,self.input,self.tempout,work/'temp',work/'user',ROOT/'models'):
            path.mkdir(parents=True,exist_ok=True)
        token = 'Dreamhild-'+uuid.uuid4().hex
        (static/'index.html').write_text(token)
        config_file = work/'model-paths.yaml'
        config_file.write_text(json.dumps(config),encoding='utf-8')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            port = sock.getsockname()[1]
        self.url = f'http://127.0.0.1:{port}'
        self.wsurl = f'ws://127.0.0.1:{port}/ws'
        args = [PYTHON,'-E','-s','-X','utf8','-u',MAIN,'--listen','127.0.0.1','--port',str(port),
                '--disable-auto-launch','--offline','--disable-assets','--front-end-root',static,
                '--preview-method','latent2rgb','--models-directory',model_root,
                '--input-directory',self.input,'--output-directory',self.tempout,
                '--temp-directory',work/'temp','--user-directory',work/'user',
                '--extra-model-paths-config',config_file,'--disable-all-custom-nodes',
                '--whitelist-custom-nodes','ComfyUI-VOSR2']
        if 'classic_first' in files:
            args.append('ComfyUI_UltimateSDUpscale')
        if cpu:
            args.append('--cpu')
        env = dict(os.environ, HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
        self.process = start_logged(ROOT/'logs/backend.log', [str(x) for x in args],
                                    cwd=MAIN.parent, env=env, creationflags=NO_WINDOW)
        deadline = time.monotonic()+240
        try:
            while time.monotonic() < deadline:
                check(event)
                if self.process.poll() is not None:
                    raise RuntimeError(tr('ComfyUI konnte nicht starten. Bitte NVIDIA-Treiber prüfen. Details: logs/backend.log'))
                try:
                    with self.http.open(self.url+'/',timeout=2) as reply:
                        if reply.read(1024).decode() == token:
                            self.api('/system_stats')
                            self.signature=signature
                            return
                except (OSError,ValueError):
                    pass
                time.sleep(0.25)
            raise TimeoutError(tr('Zeitüberschreitung beim Start. Details: logs/backend.log'))
        except BaseException:
            self.stop()
            raise

    def render(self, graph, recipe, outdir, name, status, preview, event):
        titles = {n:stage_label(n,node['class_type']) for n,node in graph.items()}
        tile_number, last_tile_step = 0, None
        active_node = None
        client = uuid.uuid4().hex
        ws = websocket.create_connection(self.wsurl+'?clientId='+client, timeout=15,
                                         suppress_origin=True,http_no_proxy=['127.0.0.1'])
        ws.settimeout(0.4)
        result = None
        started = time.monotonic()
        last_poll = started-2
        try:
            graph['99']['inputs']['filename_prefix']=client
            task = self.api('/prompt',{'prompt':graph,'client_id':client,'extra_data':{
                'extra_pnginfo':{'dreamhild':recipe}}})['prompt_id']
            while result is None:
                check(event)
                if self.process.poll() is not None:
                    raise RuntimeError(tr('Der Rechenprozess wurde beendet. Details: logs/backend.log'))
                try:
                    msg = ws.recv()
                except websocket.WebSocketTimeoutException:
                    msg = None
                finished = False
                if (isinstance(msg,bytes) and len(msg)>8 and struct.unpack('>I',msg[:4])[0]==1
                        and graph.get(active_node,{}).get('class_type') in SAMPLERS):
                    try:
                        with Image.open(io.BytesIO(msg[8:])) as im: preview(im.convert('RGB'))
                    except OSError:
                        pass
                elif isinstance(msg,str) and msg:
                    notice=json.loads(msg)
                    data=notice.get('data',{})
                    kind = notice.get('type')
                    if data.get('prompt_id') == task:
                        if kind == 'executing':
                            active_node = data.get('display_node') or data.get('node')
                            if active_node in titles:
                                status(titles[active_node], None)
                        elif kind == 'progress':
                            node_id = data.get('node')
                            if node_id not in titles:
                                node_id = active_node
                            title = titles.get(node_id)
                            value, total = data.get('value'), data.get('max')
                            if title and isinstance(value, (int,float)) and isinstance(total, (int,float)) and total > 0:
                                stage = graph[node_id]['class_type']
                                if stage=='UltimateSDUpscale':
                                    if last_tile_step is None or value<=last_tile_step:
                                        tile_number+=1
                                    last_tile_step=value
                                    message=tr('Kachel {} verfeinern · Schritt {:g} von {:g}',tile_number,value,total)
                                elif stage in SAMPLERS:
                                    message=tr('{} · Schritt {:g} von {:g}',title,value,total)
                                elif stage=='VOSR2Upscale':
                                    message=tr('{} · Kachel {:g} von {:g}',title,value,total)
                                else:
                                    message=tr('{} · {:g} von {:g}',title,value,total)
                                status(message, 100 * value / total)
                        elif kind == 'execution_error':
                            raise RuntimeError(str(data.get('exception_message',tr('Fehler bei der Berechnung'))))
                        finished = kind == 'execution_success' or (kind == 'executing' and data.get('node') is None)
                if finished or (msg is None and time.monotonic()-last_poll>=1):
                    last_poll=time.monotonic()
                    result=self.api('/history/'+task).get(task)
            if result['status']['status_str']!='success':
                raise RuntimeError(tr('Berechnung fehlgeschlagen. Details: logs/backend.log'))
            desc=result['outputs']['99']['images'][0]
            source=self.tempout/desc.get('subfolder','')/desc['filename']
            elapsed=time.monotonic()-started
            outdir.mkdir(parents=True,exist_ok=True)
            out=outdir/(time.strftime('%Y%m%d-%H%M%S')+'_'+name+'_'+client[:7]+'.png')
            # Keep exact pixels and the complete Comfy prompt in the resulting PNG.
            staging=out.with_suffix('.tmp')
            try:
                shutil.copyfile(source,staging)
                staging.replace(out)
            finally:
                staging.unlink(missing_ok=True)
            source.unlink(missing_ok=True)
            return out,elapsed
        except Cancelled:
            self.stop()
            raise
        finally:
            ws.close(timeout=1)
