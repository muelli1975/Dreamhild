"""Private ComfyUI server with progress, intermediate images and isolated output."""
from __future__ import annotations
from cpu_threads import THREAD_VARIABLES, choose_cpu_threads, cpu_thread_override
from language import tr
from export_metadata import editable_workflow
import io
import json
import os
from pathlib import Path
from technical_logs import TechnicalLog, start_logged
from output_names import save_png
import socket
import struct
import subprocess
import time
from urllib import error, request
import uuid
from PIL import Image
import websocket
from upscalers import UPSCALERS
from storage import ROOT, RES, CPU, NVIDIA, RUNTIMES, runtime_root, runtime_python, UNIX_RUNTIME, NO_WINDOW, Cancelled, check
from platform_runtime import MPS, device_type

SAMPLERS = {'KSampler', 'SamplerCustomAdvanced'}
TILED_STAGES = ('UltimateSDUpscale',)
VOSR_PHASES = {'decode': 'Bild wird dekodiert', 'color_alignment': 'Farben werden angeglichen'}
STAGES = {
    'LoadImage': 'Grundbild wird eingelesen', 'CLIPTextEncode': 'Prompt wird verarbeitet',
    'CLIPLoader': 'Textencoder wird geladen', 'TextGenerateV2': 'Prompt wird erweitert',
    'LoraLoaderModelOnly': 'Lightning-LoRA wird geladen', 'VAELoader': 'Bilddecoder wird geladen',
    'LoraLoader': 'DMD2-LoRA wird geladen', 'ImageScale': 'Ausgabegröße wird angepasst',
    'ImageUpscaleWithModel': 'Bild wird hochskaliert',
    **dict.fromkeys(TILED_STAGES, 'Bilddetails werden kachelweise verfeinert'),
    'VOSR2Upscale': 'Bild wird hochskaliert', 'SaveImage': 'Bild wird gespeichert',
    'VAEDecode': 'Bild wird dekodiert', 'VAEDecodeTiled': 'Bild wird dekodiert',
    'VAEEncode': 'Bild wird kodiert', 'VAEEncodeTiled': 'Bild wird kodiert',
    'DreamhildMultiDiffusion': 'Bilddetails werden kachelweise verfeinert',
    'DreamhildKandinskySR': 'Bild wird mit Kandinsky ImageSR vergrößert',
    'SeedVR2Preprocess': 'Bild wird für SeedVR2 vorbereitet',
    'SeedVR2PostProcessing': 'Hochskalierung wird abgeschlossen',
    'UpscaleModelLoader': 'Upscaler wird geladen', 'VOSR2ModelLoader': 'Upscaler wird geladen',
}


def stage_label(node_id, node, recipe):
    kind = node['class_type']
    if kind=='FaceDetailer':
        return tr({'redraw-hand':'Hände werden verfeinert', 'redraw-foot':'Füße werden verfeinert'}.get(
            node_id, 'Gesichter werden verfeinert'))
    if kind=='LoraLoaderModelOnly' and node_id=='80':
        return tr('LCM-LoRA wird geladen')
    if kind=='LoraLoader' and node_id=='9':
        return tr('3D-Brillen-LoRA wird geladen')
    if kind in SAMPLERS:
        return tr('Bild wird generiert' if node_id == '6' else 'Bilddetails werden verfeinert')
    if kind in ('CheckpointLoaderSimple', 'UNETLoader'):
        name = 'SeedVR2' if node_id in ('43', '63') else recipe.get('checkpoint', tr('Bildmodell'))
        return tr('{} wird geladen', name)
    if kind == 'LatentUpscale':
        return tr('Bild wird auf {} × {} px vergrößert', node['inputs']['width'], node['inputs']['height'])
    if kind == 'LatentUpscaleBy':
        scale = node['inputs']['scale_by']
        width, height = (round(recipe[edge] / 8 * scale) * 8 for edge in ('width', 'height'))
        return tr('Bild wird auf {} × {} px vergrößert', width, height)
    if kind == 'UpscaleModelLoader':
        return tr('{} wird geladen', Path(node['inputs']['model_name']).stem)
    return tr(STAGES.get(kind, 'Bearbeitung wird vorbereitet'))


class Engine:
    def __init__(self, compute=NVIDIA):
        self.compute = compute
        self.cpu_threads = None
        self.process = None
        self.signature = None
        self.definitions = {}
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
        self.definitions = {}

    def api(self, path, body=None, timeout=12):
        data = json.dumps(body).encode() if body is not None else None
        req = request.Request(self.url + path, data=data, headers={'Content-Type':'application/json'})
        try:
            with self.http.open(req, timeout=timeout) as response:
                return json.loads(response.read() or b'{}')
        except error.HTTPError as exc:
            detail = exc.read().decode(errors='replace')[:1800]
            raise RuntimeError(f'ComfyUI {exc.code}: {detail}') from exc

    def start(self, files, status, event, *, tiled_refine=False):
        # A VOSR bundle must live below models/vosr2 for its upstream loader.
        model_root = files.get('vosr_root',ROOT/'models')
        config = {}
        for role, category in [('checkpoint','checkpoints'),('ultra','upscale_models'),('detail_sam','sams'),
                               ('classic_first','upscale_models'),('siax','upscale_models'),
                               ('flux_clip','text_encoders'),('flux_vae','vae'),('flux_text','text_encoders'),('flux_model','diffusion_models'),
                               ('z_vae','vae'),('z_text','text_encoders'),('z_model','diffusion_models'),('dmd','loras'),('glasses','loras'),('lcm','loras'),
                               ('modern_model','diffusion_models'),('modern_text','text_encoders'),('modern_vae','vae'),
                               ('modern_enhancer','text_encoders'),('modern_lora','loras'),('seed_vae','vae'),('seed_model','diffusion_models'),('seed_model7','diffusion_models')]:
            if role in files:
                config[role] = {'base_path':str(files[role].parent),category:'.'}
        for role in (*UPSCALERS,'esrplus2','esrplus4'):
            if role in files:
                config[role]={'base_path':str(files[role].parent),'upscale_models':'.'}
        if 'detail_runtime' in files:
            config['dreamhild_detail_nodes'] = {'base_path':str(files['detail_runtime']), 'custom_nodes':'nodes'}
            config['detail_bbox'] = {'base_path':str((files.get('detail_face') or files['detail_foot']).parent), 'ultralytics_bbox':'.'}
        if tiled_refine or 'classic_first' in files:
            config['dreamhild_hires_nodes']={'base_path':str(RES/'vendor/hires'),'custom_nodes':'.'}
        sr_env = {'DREAMHILD_'+key.upper():str(files[key]) for key in
                  ('sr_tools','kandinsky_root') if key in files}
        if sr_env:
            config['dreamhild_sr_nodes']={'base_path':str(RES/'vendor/sr'),'custom_nodes':'.'}
        signature = (str(model_root),json.dumps(config,sort_keys=True),self.compute,tuple(sr_env.items()),tiled_refine)
        if self.process and self.process.poll() is None and self.signature == signature:
            return
        self.stop()
        status(tr('Bildgenerierung wird vorbereitet …'))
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
        root = runtime_root(RUNTIMES[self.compute])
        main = root/'ComfyUI/main.py'
        args = [runtime_python(RUNTIMES[self.compute]),'-E','-s','-X','utf8','-u',main,'--listen','127.0.0.1','--port',str(port),
                '--disable-auto-launch','--offline','--disable-assets','--front-end-root',static,
                '--preview-method','latent2rgb','--models-directory',model_root,
                '--input-directory',self.input,'--output-directory',self.tempout,
                '--temp-directory',work/'temp','--user-directory',work/'user',
                '--extra-model-paths-config',config_file,'--disable-all-custom-nodes']
        custom_nodes = [] if UNIX_RUNTIME else ['ComfyUI-VOSR2']
        if tiled_refine:
            custom_nodes.append('DreamhildMultiDiffusion')
        if 'classic_first' in files:
            custom_nodes.append('ComfyUI_UltimateSDUpscale')
        if 'detail_runtime' in files:
            entry = args.index(main)
            args[entry:entry] = [RES/'assets/detail_backend.py', 'run', files['detail_runtime']]
            custom_nodes.extend(['ComfyUI-Impact-Pack', 'ComfyUI-Impact-Subpack'])
        if sr_env:
            custom_nodes.append('DreamhildSR')
        if custom_nodes:
            args.extend(['--whitelist-custom-nodes', *custom_nodes])
        env = dict(os.environ, HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',**sr_env)
        if self.compute == MPS:
            # Apple's MPS decoder can abort the server at full SDXL resolution.
            args.append('--cpu-vae')
        if self.compute == CPU:
            args.append('--cpu')
            log = TechnicalLog(ROOT/'logs/backend.log')
            threads = cpu_thread_override(env)
            if threads is not None:
                log.write(f'Dreamhild CPU: feste Threadvorgabe {threads}\n')
            else:
                if self.cpu_threads is None:
                    status(tr('CPU-Threads werden ermittelt …'))
                    self.cpu_threads = choose_cpu_threads(args[0], ROOT, env, event.is_set, log)
                threads = self.cpu_threads
            check(event)
            if threads is not None:
                env.update(dict.fromkeys(THREAD_VARIABLES, str(threads)))
        self.process = start_logged(ROOT/'logs/backend.log', [str(x) for x in args],
                                    cwd=main.parent, env=env, creationflags=NO_WINDOW)
        deadline = time.monotonic()+240
        try:
            while time.monotonic() < deadline:
                check(event)
                if self.process.poll() is not None:
                    raise RuntimeError(tr('ComfyUI konnte nicht starten. Bitte NVIDIA-Treiber prüfen. Details: logs/backend.log')
                                       if self.compute == NVIDIA else tr('ComfyUI konnte nicht starten. Details in logs/backend.log.'))
                try:
                    with self.http.open(self.url+'/',timeout=2) as reply:
                        if reply.read(1024).decode() == token:
                            devices = self.api('/system_stats').get('devices', [])
                            expected = device_type(self.compute)
                            if not devices or devices[0].get('type') != expected:
                                raise RuntimeError(tr('ComfyUI verwendet ein anderes Gerät als ausgewählt. Details in logs/backend.log.'))
                            if 'detail_runtime' in files:
                                for kind in ('FaceDetailer', 'UltralyticsDetectorProvider', 'SAMLoader'):
                                    if kind not in self.api('/object_info/'+kind):
                                        raise RuntimeError(tr('ComfyUI konnte {} nicht laden. Details in logs/backend.log.', kind))
                            self.signature=signature
                            return
                except (OSError,ValueError):
                    pass
                time.sleep(0.25)
            raise TimeoutError(tr('Zeitüberschreitung beim Start. Details: logs/backend.log'))
        except BaseException:
            self.stop()
            raise

    def render(self, graph, recipe, outdir, status, preview, event):
        titles = {n:stage_label(n,node,recipe) for n,node in graph.items()}
        redraw_tiles = {}
        # Samplers report native progress independently of the denoiser's tile sweeps.
        tiled_sampler = '52' if graph.get('55', {}).get('class_type') == 'DreamhildMultiDiffusion' else None
        sampler_value = 0
        sampler_total = graph[tiled_sampler]['inputs']['steps'] if tiled_sampler else 0
        sweep = tile_index = tile_count = 0

        def report_sweep():
            status(tr('Samplerschritte {}/{} · Durchlauf {} · Kachel {}/{}',
                      sampler_value, sampler_total, sweep, tile_index, tile_count),
                   100 * sampler_value / sampler_total)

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
            for kind in dict.fromkeys(node['class_type'] for node in graph.values()):
                if kind not in self.definitions:
                    check(event)
                    self.definitions.update(self.api('/object_info/'+kind))
            workflow = editable_workflow(graph,self.definitions,recipe.get('source'))
            task = self.api('/prompt',{'prompt':graph,'client_id':client,'extra_data':{
                'extra_pnginfo':{'workflow':workflow}}})['prompt_id']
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
                            active_node = str(data.get('display_node') or data.get('node'))
                            if active_node not in titles:
                                active_node = str(data.get('node'))
                            if active_node in titles:
                                status(titles[active_node], None)
                        elif kind == 'dreamhild_redraw_tile':
                            node_id = str(data.get('node'))
                            tile, tiles = data.get('tile'), data.get('tiles')
                            if (graph.get(node_id, {}).get('class_type') in TILED_STAGES
                                    and isinstance(tile, int) and isinstance(tiles, int) and 1 <= tile <= tiles):
                                redraw_tiles[node_id] = (tile, tiles)
                                status(tr('Kachel {} von {} wird verfeinert', tile, tiles), 100 * (tile - 1) / tiles)
                        elif kind == 'dreamhild_multidiffusion_tile':
                            node_id = str(data.get('node'))
                            tile, tiles = data.get('tile'), data.get('tiles')
                            if (node_id == tiled_sampler and isinstance(tile, int)
                                    and isinstance(tiles, int) and 1 <= tile <= tiles):
                                if tile == 1 or sweep == 0:
                                    sweep += 1
                                tile_index, tile_count = tile, tiles
                                report_sweep()
                        elif kind == 'restorenate_vosr_phase':
                            node = graph.get(str(data.get('node')), {})
                            label = VOSR_PHASES.get(data.get('phase'))
                            if label and node.get('class_type') == 'VOSR2Upscale':
                                status(tr(label), None)
                        elif kind == 'progress':
                            node_id = str(data.get('node'))
                            if node_id in titles:
                                active_node = node_id
                            else:
                                node_id = active_node
                            title = titles.get(node_id)
                            value, total = data.get('value'), data.get('max')
                            if title and isinstance(value, (int,float)) and isinstance(total, (int,float)) and total > 0:
                                stage = graph[node_id]['class_type']
                                percent = 100 * value / total
                                if node_id == tiled_sampler:
                                    sampler_value, sampler_total = int(value), int(total)
                                    if sweep:
                                        report_sweep()
                                        continue
                                if stage in TILED_STAGES and node_id in redraw_tiles:
                                    tile, tiles = redraw_tiles[node_id]
                                    message = tr('Kachel {} von {} · Schritt {:g} von {:g}', tile, tiles, value, total)
                                    percent = 100 * (tile - 1 + value / total) / tiles
                                elif stage in TILED_STAGES:
                                    # Ultimate's built-in model upscaler reports tiles before redraw starts.
                                    message = tr('{} · Kachel {:g} von {:g}', tr('Bild wird hochskaliert'), value, total)
                                elif stage in SAMPLERS:
                                    message=tr('{} · Schritt {:g} von {:g}',title,value,total)
                                elif stage in ('VOSR2Upscale','ImageUpscaleWithModel','DreamhildKandinskySR'):
                                    message=tr('{} · Kachel {:g} von {:g}',title,value,total)
                                else:
                                    message=tr('{} · {:g} von {:g}',title,value,total)
                                status(message, percent)
                        elif kind == 'execution_error':
                            raise RuntimeError(str(data.get('exception_message',tr('Fehler bei der Berechnung'))))
                        finished = kind == 'execution_success' or (kind == 'executing' and data.get('node') is None)
                if finished or (msg is None and time.monotonic()-last_poll>=1):
                    last_poll=time.monotonic()
                    # While sampling, a slow HTTP history lookup must not
                    # hold up the WebSocket carrying progress and preview frames.
                    try:
                        result=self.api('/history/'+task, timeout=12 if finished else 0.4).get(task)
                    except (TimeoutError, error.URLError) as exc:
                        if finished or (isinstance(exc, error.URLError)
                                        and not isinstance(exc.reason, TimeoutError)):
                            raise
                        # The running backend may be briefly busy. Continue
                        # receiving events and retry the fallback on the next poll.
                        continue
            if result['status']['status_str']!='success':
                raise RuntimeError(tr('Berechnung fehlgeschlagen. Details: logs/backend.log'))
            desc=result['outputs']['99']['images'][0]
            source=self.tempout/desc.get('subfolder','')/desc['filename']
            with Image.open(source) as image:
                size = image.size
                status(tr('Bild wird gespeichert · {} × {} px', *size), None)
            elapsed=time.monotonic()-started
            out = save_png(source, outdir, recipe, size)
            source.unlink(missing_ok=True)
            return out,elapsed
        except Cancelled:
            self.stop()
            raise
        finally:
            ws.close(timeout=1)
