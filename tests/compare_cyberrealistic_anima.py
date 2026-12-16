"""Isolated A/B rendering of the two CyberRealistic Anima checkpoints.

No additions to Dreamhild's production catalogue; no test images are shipped.
The unquantized files are verified against the published SHA-256 values.
The first profile is a common speed baseline, the second is within the
V7 Turbo recommendation, the third is an exploratory standard V8 profile.
Neither the third profile nor CPU timings are a manufacturer/GPU benchmark.
"""
from pathlib import Path
import hashlib
import json
import os
import platform
import shutil
import sys
import threading
import time
from urllib.request import Request, urlopen

from PIL import Image, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dreamhild_workflows import sizes_for, base_graph
from engine import Engine
from storage import CAT, CPU, ROOT, Store

VERSIONS = {
    'v7': {
        'path': 'models/diffusion_models/CyberRealistic_AnimaTurbo_V7.0.safetensors',
        'url': 'https://civitai.com/api/download/models/3287420?format=SafeTensor&fp=bf16&type=Diffusion+Model',
        'sha256': 'd9daa33bbb0e7890a04e580d7c94fbeb7e723a4d0fa25ee2973c80c1564d16dc',
    },
    'v8': {
        'path': 'models/diffusion_models/CyberRealistic_Anima_V8.0.safetensors',
        'url': 'https://civitai.com/api/download/models/3477205?format=SafeTensor&fp=bf16&type=Diffusion+Model',
        'sha256': '665fcafee8fa1a6f37cd90676c1b7d2cd5dc358e9a2f7ddfd2c4c88f74b562b3',
    },
}
# Original safe test descriptions; not claimed to be creator examples.
SCENES = (
    ('portrait', 314159, 'realistic, portrait of a middle-aged woman in a grey wool coat, hazel eyes, fine skin texture, wind-tousled auburn hair, looking towards the camera, soft light from a foggy window. The interior of a quiet old library falls out of focus behind her, natural colors and subdued cinematic lighting.'),
    ('fantasy', 271828, 'painterly semi-realistic fantasy illustration. A solitary woman in a dark blue travelling cloak carries an amber lantern across a moss-covered stone bridge in an ancient woodland at twilight. Twisted tree branches frame the scene, mist gathers above the water, small ferns and wildflowers line the path, refined brushwork and rich warm-cool contrast.'),
)
PROFILES = (
    ('8steps', 8, 1.0, 'euler', 'simple'),
    ('12steps', 12, 1.5, 'er_sde', 'beta'),
    ('28steps', 28, 4.5, 'er_sde', 'beta'),
)
NEGATIVE = 'worst quality, low quality, blurry, jpeg artifacts'

def profiles(key):
    return PROFILES[:2] if key == 'v7' else PROFILES

def graph_for(recipe, files, profile):
    _, steps, cfg, sampler, scheduler = profile
    graph = base_graph(recipe, files)
    graph['6']['inputs'].update(steps=steps, cfg=cfg, sampler_name=sampler, scheduler=scheduler)
    graph['4']['inputs']['text'] = NEGATIVE if cfg > 1 else ''
    return graph

def preflight(spec):
    # Check official download availability before installing the large runtime.
    # No login, token, or alternate endpoint is used to get around access denial.
    import ssl, truststore
    context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    req = Request(spec['url'], headers={'User-Agent':'Dreamhild-Comparison/1.0', 'Range':'bytes=0-7',
                                       'Accept-Encoding':'identity'})
    with urlopen(req, timeout=45, context=context) as response:
        header = response.read(8)
        if len(header) != 8 or not 2 <= int.from_bytes(header, 'little') <= 100_000_000:
            raise RuntimeError('Official endpoint did not return a safetensors header; no generation attempted.')

def main(key):
    spec = VERSIONS[key]
    folder = ROOT/'work/cyberrealistic-anima-comparison'/key
    folder.mkdir(parents=True, exist_ok=True)
    metadata = dict(variant=key, checkpoint=Path(spec['path']).name, weight_sha256=spec['sha256'],
                    device='CPU', host=platform.platform(), processor=platform.processor(),
                    logical_cpus=os.cpu_count(), fixed_threads=os.environ.get('DREAMHILD_CPU_THREADS'),
                    width=1248, height=832, cases=[], completed=False)
    report_file = folder/'results.json'
    def persist():
        report_file.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
    persist()
    def report(message, percent=None):
        print(message, flush=True)
    event = threading.Event()
    store = Store(report, event)
    engine = Engine(CPU)
    try:
        assert sizes_for('anima')[0] == (1248, 832)
        report('Checking the official model download before installing ComfyUI.')
        preflight(spec)
        store.runtime()
        CAT['comparison_anima'] = [spec, *CAT['anima'][1:]]
        paths = store.ensure('comparison_anima')
        metadata['download_bytes'] = paths[0].stat().st_size
        persist()
        paths = dict(zip(('modern_model','modern_text','modern_vae'), paths, strict=True))
        files = {role:p.name for role,p in paths.items()}
        engine.start(paths, report, event)
        w,h = sizes_for('anima')[0]
        for profile in profiles(key):
            label, steps, cfg, sampler, scheduler = profile
            for scene, seed, prompt in SCENES:
                recipe = dict(model='anima', width=w, height=h, seed=seed, positive=prompt,
                              negative=NEGATIVE if cfg > 1 else '')
                graph = graph_for(recipe, files, profile)
                start = time.monotonic()
                path, seconds = engine.render(graph, recipe, ROOT/'work/comparison-rendered',
                                              report, lambda _:None, event)
                final = folder/f'{scene}-{label}.png'
                shutil.copyfile(path, final)
                path.unlink()
                with Image.open(final) as im:
                    assert im.size == (w,h)
                    assert max(ImageStat.Stat(im.convert('RGB')).stddev) > 2
                    native = json.loads(im.text['prompt'])
                    assert native['6']['inputs'] == graph['6']['inputs']
                    assert native['1']['inputs']['unet_name'] == files['modern_model']
                metadata['cases'].append(dict(scene=scene, seed=seed, positive=prompt, negative=recipe['negative'],
                    profile=label, steps=steps, cfg=cfg, sampler=sampler, scheduler=scheduler,
                    render_seconds=round(seconds,2), total_seconds=round(time.monotonic()-start,2),
                    first_render=len(metadata['cases'])==0, image=final.name,
                    sha256=hashlib.sha256(final.read_bytes()).hexdigest()))
                persist()
                report(f'Completed {key} {scene} {label}: {seconds:.2f} seconds.')
        metadata['completed'] = True
    except Exception as exc:
        # Keep the stage and exception class but avoid recording signed CDN URLs.
        metadata['failure'] = type(exc).__name__
        metadata['http_status'] = getattr(exc, 'code', None)
        persist()
        raise
    finally:
        engine.stop()
        persist()

if __name__ == '__main__':
    main(sys.argv[1])
