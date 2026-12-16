"""Isolated Windows CPU comparison, not a production model or workflow.

LCM author: https://huggingface.co/latent-consistency/lcm-lora-sdv1-5
Native sampler: https://comfyanonymous.github.io/ComfyUI_examples/lcm/
Native Hires: https://comfyanonymous.github.io/ComfyUI_examples/2_pass_txt2img/
"""
from pathlib import Path
import hashlib
import json
import shutil
import sys
import threading
from PIL import Image, ImageStat

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from dreamhild_workflows import BASE, MODELS, SD15_LATENT, base_graph, output_graph, sizes_for
from embeddings import active
from engine import Engine
from prompting import EXAMPLES
from storage import CAT, CPU, ROOT, Store

LCM = {
    'path':'models/loras/LCM-LoRA-SD15.safetensors',
    'size':134621556,
    'sha256':'8f90d840e075ff588a58e22c6586e2ae9a6f7922996ee6649a7f01072333afe4',
    'url':'https://huggingface.co/latent-consistency/lcm-lora-sdv1-5/resolve/cf2fced511dbe7e26c8d1d397e728fbab875db4b/pytorch_lora_weights.safetensors?download=true',
}
CASES = (
    ('normal-base',False,None),
    ('lcm-base',True,None),
    ('normal-hires',False,0.55),
    ('lcm-hires-055',True,0.55),
    ('lcm-hires-065',True,0.65),
)

def comparison_graph(recipe,checkpoint,lora,accelerated,denoise):
    files={'checkpoint':checkpoint}
    if denoise is None:
        graph=base_graph(recipe,files)
    else:
        graph=output_graph(recipe,'unused.png',files,'lanczos',recipe['height']*2,True,
                           method=SD15_LATENT,fresh=True)
    if accelerated:
        # Keep the checkpoint's CLIP skip and actual user prompt. LCM's CFG=1
        # bypasses negative guidance; don't pretend its negative prompt is active.
        graph['80']={'class_type':'LoraLoaderModelOnly','inputs':{
            'model':['1',0],'lora_name':lora,'strength_model':1.0}}
        for slot in ('6','16'):
            if slot in graph:
                graph[slot]['inputs'].update(model=['80',0],steps=4,cfg=1.0,
                    sampler_name='lcm',scheduler='sgm_uniform',
                    denoise=1.0 if slot=='6' else denoise)
    return graph

def main(key):
    if key not in ('dream','photon','rev','cyber'):
        raise ValueError(key)
    folder=ROOT/'work/lcm-comparison'/key
    folder.mkdir(parents=True,exist_ok=True)
    def report(message,percent=None):
        print(message,flush=True)
    event=threading.Event()
    store=Store(report,event)
    CAT['comparison_lcm']=[LCM]
    store.runtime()
    checkpoint=store.ensure(key)[0]
    lora,=store.ensure('comparison_lcm')
    example=EXAMPLES[key][0]
    for name in sorted(active(example.get('negative',''))):
        store.ensure(name)
    w,h=sizes_for(key)[0]
    recipe=dict(model=key,checkpoint=MODELS[key],width=w,height=h,seed=42,
                positive=example['prompt'],negative=example.get('negative',''))
    rows=[]
    engine=Engine(CPU)
    try:
        # A fresh process for every case avoids reused sampler outputs and lets
        # the same CPU thread count be retained. OS disk cache may still differ.
        for label,accelerated,denoise in CASES:
            engine.stop()
            engine.start({'checkpoint':checkpoint},report,event)
            graph=comparison_graph(recipe,checkpoint.name,lora.name,accelerated,denoise)
            path,seconds=engine.render(graph,recipe,ROOT/'work/qa',report,lambda image:None,event)
            final=folder/f'{label}.png'
            shutil.copyfile(path,final)
            with Image.open(final) as im:
                size=(w,h) if denoise is None else (w*2,h*2)
                assert im.size==size
                assert max(ImageStat.Stat(im.convert('RGB')).stddev)>2
                native=json.loads(im.text['prompt'])
                for slot in ('6','16'):
                    if slot in graph:
                        assert native[slot]['inputs']==graph[slot]['inputs']
            row=dict(case=label,seconds=round(seconds,2),size=size,source=example['source'],
                     positive=recipe['positive'],negative=recipe['negative'],negative_active=not accelerated,
                     seed=42,base=graph['6']['inputs'],refine=graph.get('16',{}).get('inputs'),
                     sha256=hashlib.sha256(final.read_bytes()).hexdigest())
            rows.append(row)
            (folder/'timings.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
            print(label,seconds,size,flush=True)
    finally:
        engine.stop()
if __name__=='__main__':
    main(sys.argv[1])
