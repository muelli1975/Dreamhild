"""The optional LoRA should only affect diffusion runs with a supported checkpoint."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image, PngImagePlugin

from dreamhild_workflows import (GLASSES_MODELS, LATENT, LATENT_TWO_PASS, MODELS, PROCEDURES, TURBO,
                                base_graph, output_graph, sizes_for, use_glasses)
from results import read_base
from seeds import png_values
from storage import CAT


class Glasses(unittest.TestCase):
    def setUp(self):
        self.files = {k:Path(CAT[k][0]['path']).name for k in ('glasses','dmd')}
        self.files['checkpoint'] = Path(CAT['illsemi'][0]['path']).name
        w,h = sizes_for('illsemi')[0]
        self.recipe = dict(model='illsemi',width=w,height=h,positive='forest',negative='blur',
                           seed=917,glasses=True)

    def test_explicit_opt_in(self):
        self.assertEqual(len(GLASSES_MODELS),16)
        for key in MODELS:
            with self.subTest(key=key):
                recipe = dict(self.recipe,model=key)
                self.assertFalse(use_glasses(dict(recipe,glasses=False)))
                if key not in GLASSES_MODELS:
                    self.assertFalse(use_glasses(recipe))
                    continue
                plain = base_graph(dict(recipe,glasses=False), 'test.safetensors')
                self.assertNotIn('9',plain)
                self.assertEqual(plain['3']['inputs']['text'],'forest')
                base = base_graph(recipe,self.files)
                self.assertEqual(base['9']['inputs'],dict(model=['1',0],clip=['1',1],
                    lora_name='3DGlasses.safetensors',strength_model=1.,strength_clip=1.))
                self.assertEqual(base['6']['inputs']['model'],['9',0])
                pony = key in ('pony','ponysemi','ponyrealism','ponyv6')
                clip = ['2',0] if pony else ['9',1]
                if pony:
                    self.assertEqual(base['2']['inputs'],dict(clip=['9',1],stop_at_clip_layer=-2))
                text = 'forest, 3dglasses' if pony else '3dglasses, forest'
                self.assertEqual(base['3']['inputs'],dict(clip=clip,text=text))
                self.assertEqual(base['4']['inputs'],dict(clip=clip,text='blur'))
                self.assertEqual(recipe['positive'],'forest')
        for key in ('dream','photon','cyber','rev','rv'):
            self.assertNotIn('9',base_graph(dict(self.recipe,model=key),'plain.safetensors'))

    def test_pony_break_and_clip_skip(self):
        from prompting import POSITIVE
        for turbo in (False,True):
            positive = POSITIVE['ponyrealism'] + 'watchmaker'
            recipe = dict(self.recipe,model='ponyrealism',positive=positive)
            if turbo:
                recipe['base_pass']='dmd'
            graph=base_graph(recipe,self.files)
            self.assertEqual(graph['2']['inputs']['clip'],['10' if turbo else '9',1])
            self.assertEqual(graph['positive_0']['inputs']['text'],positive.splitlines()[0])
            self.assertEqual(graph['positive_1']['inputs']['text'],'watchmaker, 3dglasses')
            self.assertEqual(graph['positive_1']['inputs']['clip'],['2',0])
            values=png_values(dict(prompt=json.dumps(graph)))
            self.assertTrue(values['glasses'])
            self.assertEqual(values['positive'],positive+', 3dglasses')
            self.assertEqual(values.get('base_pass')=='dmd',turbo)

    def test_refine_and_dmd(self):
        for method,fresh in [(LATENT,True),(LATENT,False),(LATENT_TWO_PASS,True),(LATENT_TWO_PASS,False),(TURBO,True),(TURBO,False),(PROCEDURES[2],False)]:
            with self.subTest(method=method,fresh=fresh):
                recipe = dict(self.recipe,positive='forest, (3DGlasses:1.1)')
                turbo = method==TURBO
                if turbo:
                    recipe['base_pass']='dmd'
                graph = output_graph(recipe,'saved.png',self.files,'lanczos',2160,True,
                                     method=method,fresh=fresh)
                last = '10' if turbo else '9'
                self.assertEqual(graph['3']['inputs']['text'],recipe['positive'])
                for n in ('3','4'):
                    self.assertEqual(graph[n]['inputs']['clip'],[last,1])
                samplers=[n['inputs']['model'] for n in graph.values() if n['class_type']=='KSampler']
                self.assertEqual(samplers,[[last,0]]*(1 + fresh + (method==LATENT_TWO_PASS)))
                if turbo:
                    self.assertEqual(graph['10']['inputs']['model'],['9',0])
                    self.assertEqual(graph['10']['inputs']['clip'],['9',1])
                    self.assertEqual(graph['10']['inputs']['strength_model'],.5)
        plain=output_graph(self.recipe,'saved.png',{},'lanczos',2160,False,method=PROCEDURES[1])
        self.assertNotIn('9',plain)

    def test_comfy_base_roundtrip(self):
        from app import App

        graph=base_graph(self.recipe,self.files)
        with TemporaryDirectory() as folder:
            path=Path(folder)/'base.png'
            info=PngImagePlugin.PngInfo()
            info.add_text('prompt',json.dumps(graph))
            Image.new('RGB',(self.recipe['width'],self.recipe['height'])).save(path,pnginfo=info)
            recipe,_=read_base(path)
            self.assertTrue(use_glasses(recipe))
            for settings in (self.recipe, recipe):
                self.assertEqual(App.result_label(None, (path, settings, None), None, sizes_for('illsemi')[0]), 'Base')
            self.assertEqual(base_graph(recipe,self.files)['3']['inputs']['text'],'3dglasses, forest')
            graph['9']['inputs']['strength_model']=.5
            self.assertNotIn('glasses',png_values(dict(prompt=json.dumps(graph))))
