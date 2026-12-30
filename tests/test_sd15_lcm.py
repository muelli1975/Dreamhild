"""SD 1.5 LCM opt-in: production graphs, model scope, persistence and output paths."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from offline import OfflineTestCase
from app import App

from PIL import Image, PngImagePlugin

from dreamhild_workflows import (
    BASE, MODELS, SD15, SD15_LATENT, SD15_PIXEL, SD15_SIZES,
    LCM_METHODS, LCM_BASE, LCM_LATENT, LCM_PIXEL, WORK_SIZE,
    base_graph, output_graph, selected_height, uses_upscaler, methods_for,
)
from output_names import save_png, result_group
from results import read_group
from storage import CAT

LORA = Path(CAT['lcm'][0]['path']).name
FILES = {'checkpoint': 'checkpoint.safetensors', 'lcm': LORA,
         'ultra': 'ultra.pth', 'remacri': 'remacri.pth'}

def recipe(key, **overrides):
    return dict(model=key, width=768, height=512, seed=42, positive='a lantern',
                negative='watermark', **overrides)

class LCMWorkflowTests(OfflineTestCase):
    def assert_lcm(self, graph, slot, steps, denoise):
        self.assertEqual(graph['80']['inputs'], dict(model=['1',0],lora_name=LORA,strength_model=1.0))
        self.assertEqual(graph['81']['inputs'], dict(model=['80',0],sampling='lcm',zsnr=False))
        params = graph[slot]['inputs']
        self.assertEqual(params['model'],['81',0])
        self.assertEqual((params['steps'],params['cfg'],params['sampler_name'],params['scheduler'],params['denoise']),
                         (steps,1.0,'lcm','sgm_uniform',denoise))

    def test_tooltips_describe_effect_without_cfg(self):
        from unittest.mock import Mock, patch
        app = App.__new__(App)
        app.format = Mock()
        app.format.get.return_value = '768 × 512'
        app.side_pixels = Mock()
        app.side_pixels.get.return_value = "2160"
        app.height = Mock()
        app.height.get.return_value = WORK_SIZE
        app.up = Mock()
        app.final_up = Mock()
        app.up.get.return_value = app.final_up.get.return_value = '4× UltraSharp'
        for language, phrase in (('de', 'Der Negativprompt hat keine Wirkung.'),
                                 ('en', 'The negative prompt has no effect.')):
            with patch('language._current', language):
                for method in LCM_METHODS:
                    hint = app.method_hint(method)
                    self.assertIn(phrase, hint)
                    self.assertNotIn('CFG', hint)
                    self.assertIn('6', hint)
                    if method != LCM_BASE:
                        self.assertIn('6 + 4', hint)

    def test_graphs_all_models_and_sizes(self):
        for key in MODELS:
            for method in LCM_METHODS:
                self.assertEqual(method in methods_for(key), key in SD15)
        for key in SD15:
            r=recipe(key, base_pass='lcm')
            graph=base_graph(r,FILES)
            self.assert_lcm(graph,'6',6,1)
            self.assertEqual(graph['3']['inputs']['clip'], ['2',0] if key=='rev' else ['1',1])
            self.assertEqual(selected_height(LCM_BASE,WORK_SIZE,768,512),0)
            for w,h in SD15_SIZES:
                r.update(width=w,height=h)
                for method,slot,denoise in ((LCM_LATENT,'16',.55),(LCM_PIXEL,'52',.35)):
                    for fresh in (False,True):
                        for target in (1080,h*2,2160):
                            with self.subTest(key=key,size=(w,h),method=method,fresh=fresh,target=target):
                                graph=output_graph(r,'base.png',FILES,'ultra',target,True,method=method,
                                                   fresh=fresh,final_upscaler='remacri')
                                self.assert_lcm(graph,slot,4,denoise)
                                self.assertEqual(selected_height(method,WORK_SIZE,w,h),h*2)
                                self.assertEqual(uses_upscaler(method,w,h,target),method==LCM_PIXEL or target>h*2)
                                if method==LCM_LATENT:
                                    self.assertEqual(graph['15']['inputs']['samples'],['6' if fresh else '14',0])
                                    if fresh:self.assert_lcm(graph,'6',6,1)
                                else:
                                    self.assertEqual(graph['21']['inputs']['image'],['8',0])
                                    self.assertEqual(graph['52']['inputs']['latent_image'],['51',0])
                                    self.assertEqual('56' in graph,target>h*2)
                                # A reused normal procedure must not inherit the base's LoRA.
                                normal=output_graph(r,'base.png',FILES,'ultra',target,True,
                                                    method=SD15_LATENT if method==LCM_LATENT else SD15_PIXEL)
                                self.assertNotIn('80',normal)
                                self.assertEqual(normal[slot]['inputs']['cfg'],BASE[key][1])

    def test_saved_base_and_both_variants(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp); source=root/'source.png'
            r=recipe('dream',base_pass='lcm')
            files=dict(FILES,checkpoint=Path(CAT['dream'][0]['path']).name)
            def png(graph,size):
                meta=PngImagePlugin.PngInfo()
                meta.add_text('prompt',json.dumps(graph))
                Image.new('RGB',size,'blue').save(source,pnginfo=meta)
            png(base_graph(r,files),(768,512))
            base=save_png(source,root,r,(768,512))
            self.assertIn('_Base-LCM_',base.name)
            for method in (LCM_LATENT,LCM_PIXEL):
                graph=output_graph(r,base.name,files,'ultra',1024,True,method=method)
                png(graph,(1536,1024))
                variant=save_png(source,root,dict(r,source=base.name,method=method,
                                 upscaler='ultra' if method==LCM_PIXEL else None),(1536,1024))
                self.assertTrue(variant.name.startswith(result_group(base)))
                group=read_group(variant)
                self.assertEqual(group.base[1]['base_pass'],'lcm')
                self.assertEqual(group.variants[-1][0][1]['method'],method)

if __name__=='__main__':unittest.main()
