"""Run optional upscalers through the real portable Windows Comfy runtime."""
from pathlib import Path
import sys
import subprocess
import threading
import time
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import App
from engine import Engine
from dreamhild_workflows import output_graph, PROCEDURES
import storage


def main(key):
    event = threading.Event()
    last = 0

    def report(message, *args):
        nonlocal last
        if ' MB' not in message or time.monotonic() - last > 10:
            print(message, flush=True)
            last = time.monotonic()

    store = storage.Store(report, event)
    store.runtime()
    files = App.prepare(None, store, [key])
    engine = Engine(storage.CPU)
    try:
        engine.start(files, report, event)
        img = Image.new('RGB', (128, 128), 'navy')
        ImageDraw.Draw(img).ellipse((15, 20, 100, 108), fill='red')
        img.save(engine.input/'test.png')
        recipe = dict(model='z', width=128, height=128, seed=7, positive='a red apple', negative='')
        graph = output_graph(recipe, 'test.png', {k:p.name for k,p in files.items()}, key, 256, False)
        for name in set(n['class_type'] for n in graph.values()):
            assert name in engine.api('/object_info/'+name), name
        if key == 'kandinsky':
            # Verify the full GGUF and compatible VAE on the CPU runner. The baked
            # transformer itself requires CUDA BF16 and must not run here.
            python = storage.runtime_root('runtime')/'python_embeded/python.exe'
            probe = """
import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from kandinsky_image_sr.quantization import load_quantized_pipeline
root=Path(sys.argv[2])
pipe=load_quantized_pipeline(str(root),next(root.glob('*.gguf')),'cpu')
assert pipe.transformer.config.baked_visual_modulation
for factor,expected in [(2,.15),(4,.244)]:
    assert pipe._resolve_timestep(factor,None,4)==expected
print('Kandinsky Q8 transformer, VAE and default creativity verified (CUDA render required).')
"""
            subprocess.run([python, '-I', '-X', 'utf8', '-c', probe, files['sr_tools'],
                            files['kandinsky_root']], check=True)
            return
        if key == 'seedvr7':
            # Avoid expanding a 7B transformer on a memory-limited CPU runner.
            for kind, field, role in [('UNETLoader','unet_name','seed_model7'),('VAELoader','vae_name','seed_vae')]:
                info = engine.api('/object_info/'+kind)[kind]['input']['required']
                assert files[role].name in info[field][0]
            print('SeedVR2 7B weights, VAE and ComfyUI graph nodes verified (no render).')
            return
        path, elapsed = engine.render(graph, dict(recipe, source='test.png', method=PROCEDURES[1], upscaler=key),
                                      storage.ROOT/'work/qa', report, lambda _:None, event)
        with Image.open(path) as out:
            assert out.size == (256, 256)
            assert 'prompt' in out.text and 'workflow' in out.text
            assert max(high-low for low, high in out.convert('RGB').getextrema()) > 60
        print(key, 'render OK', elapsed)
    finally:
        engine.stop()


if __name__ == '__main__':
    main(sys.argv[1])
