"""Contract checks for the native ComfyUI workflows."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock
from threading import Event

from app import App
from dreamhild_workflows import MODELS, methods_for, PROCEDURES, sizes_for, base_graph
from generation_models import NEW_MODELS, NEW_ROLES
from preload_models import IMAGE_GROUPS
from prompting import EXAMPLES, NEGATIVE
from results import checkpoint_key
from seeds import png_values
from storage import CAT

class GenerationModels(TestCase):
    def test_exact_catalog_and_pinned_bundles(self):
        self.assertEqual(len(MODELS),24)
        self.assertEqual(len(IMAGE_GROUPS),9)
        self.assertFalse({'par','zavy','rv','ponyrealism','rv_hires','ernie'} & CAT.keys())
        self.assertNotIn('ernie', MODELS)
        self.assertNotIn('ernie', EXAMPLES)
        self.assertFalse(any('ernie' in spec['path'].lower() for specs in CAT.values() for spec in specs))
        store = Mock()
        store.ensure.side_effect=lambda key:[Path(spec['path']) for spec in CAT[key]]
        for key in NEW_MODELS:
            with self.subTest(key=key):
                paths=App.prepare(None,store,[key])
                self.assertEqual(tuple(paths),NEW_ROLES[key])
                self.assertEqual(checkpoint_key(paths['modern_model'].name),key)
                self.assertEqual(methods_for(key),PROCEDURES[:2])
                for spec in CAT[key]:
                    self.assertGreater(spec['size'],0)
                    self.assertEqual(len(bytes.fromhex(spec['sha256'])),32)
                    self.assertRegex(spec['url'],r'/resolve/[0-9a-f]{40}/')
                self.assertEqual(len(EXAMPLES[key]), 3)
        self.assertEqual(CAT['qwen2512'][2],CAT['anima'][2])
        self.assertEqual(CAT['chroma'][2],CAT['schnell'][3])
        self.assertEqual(CAT['chroma'][2],CAT['z'][2])
        self.assertEqual(CAT['chroma'][0]['size'],8902172022)
        self.assertEqual(NEGATIVE['chroma'], '')
        self.assertIsNone(checkpoint_key('Chroma1-HD-fp8mixed.safetensors'))
        self.assertEqual(CAT['chroma'][1]['size'],5157348688)
        self.assertEqual(CAT['chroma'][0]['sha256'],'2318c4126c3ac33e508f24b961bd2182ea4cbe32889753729e8a21feac602cfe')
        self.assertEqual(CAT['chroma'][1]['sha256'],'a498f0485dc9536735258018417c3fd7758dc3bccc0a645feaa472b34955557a')
        self.assertNotIn('krea2',CAT)
        self.assertNotIn('krea2',MODELS)
        self.assertNotIn('krea2',EXAMPLES)
        self.assertFalse(any('krea' in spec['path'].lower() for specs in CAT.values() for spec in specs))
        self.assertEqual(CAT['flux3'][2],CAT['flux'][2])

    def test_agreed_model_default_sizes(self):
        # Explicit independent expectations, not derived from the production lists.
        expected = {
            'real': (1216, 832), 'jug': (1216, 832), 'alb': (1216, 832),
            'art': (1216, 832), 'night': (1216, 832), 'cyberxl': (1216, 832),
            'dreamxl': (1216, 832), 'ill': (1216, 832), 'illsemi': (1216, 832),
            'perfect': (1216, 832), 'pony': (1216, 832), 'ponysemi': (1216, 832),
            'dream': (768, 512), 'photon': (768, 512), 'rev': (768, 512),
            'cyber': (768, 512), 'z': (1536, 1024), 'zanime': (1536, 1024),
            'flux': (1536, 1024), 'schnell': (1536, 1024), 'flux3': (1248, 832),
            'qwen2512': (1584, 1056), 'anima': (1248, 832), 'chroma': (1536, 1024),
        }
        self.assertEqual(set(expected), set(MODELS))
        for key, size in expected.items():
            with self.subTest(model=key):
                self.assertEqual(sizes_for(key)[0], size)
                self.assertIn((size[1], size[0]), sizes_for(key))
                app = Mock()
                app.model.get.return_value = MODELS[key]
                self.assertEqual(App.model_defaults(app)['size'], f'{size[0]} × {size[1]}')

    def test_model_switch_respects_automatic_and_explicit_sizes(self):
        for previous in MODELS:
            for model in MODELS:
                if previous == model:
                    continue
                default = sizes_for(previous)[0]
                for explicit in (False, True):
                    with self.subTest(previous=previous, model=model, explicit=explicit):
                        app = Mock()
                        app.size_explicit = explicit
                        app.format.get.return_value = '{} × {}'.format(*default)
                        app.format.set.side_effect = lambda value: setattr(app.format.get, 'return_value', value)
                        retain = explicit and default in sizes_for(model)
                        expected = default if retain else sizes_for(model)[0]
                        App.switch_model_size(app, previous, model)
                        self.assertEqual(app.format.get(), '{} × {}'.format(*expected))
                        self.assertEqual(app.size_explicit, retain)

    def test_graph_and_metadata_each_supported_size(self):
        expected={'flux3':(16,'flux3','EmptyFlux2LatentImage'),
                  'qwen2512':(8,'qwen_image','EmptySD3LatentImage'),
                  'anima':(8,'stable_diffusion','EmptyLatentImage'),
                  'chroma':(8,'chroma','EmptySD3LatentImage')}
        for key,(steps,clip,latent) in expected.items():
            files={role:Path(spec['path']).name for role,spec in zip(NEW_ROLES[key],CAT[key],strict=True)}
            for w,h in sizes_for(key):
                with self.subTest(key=key,size=(w,h)):
                    self.assertEqual((w%16,h%16),(0,0))
                    recipe=dict(model=key,width=w,height=h,positive='A sign reads "WINTER".',negative='blur' if key=='chroma' else '',seed=42)
                    graph=base_graph(recipe,files)
                    if key=='chroma':
                        self.assertEqual(graph['6']['class_type'],'SamplerCustomAdvanced')
                        self.assertEqual(graph['15']['inputs'],dict(model=['10',0],scheduler='beta',steps=8,denoise=1.0))
                        self.assertEqual(graph['13']['inputs'],dict(model=['10',0],positive=['3',0],negative=['4',0],cfg=1.0))
                        self.assertEqual(graph['14']['inputs']['sampler_name'],'heun')
                        self.assertEqual(graph['10']['inputs']['shift'],1.0)
                        self.assertEqual(graph['9']['inputs'],dict(clip=['2',0],min_padding=0,min_length=0))
                        self.assertEqual(graph['4'],dict(class_type='ConditioningZeroOut',inputs=dict(conditioning=['3',0])))
                    else:
                        sampler=graph['6']['inputs']
                        self.assertEqual((sampler['steps'],sampler['cfg'],sampler['sampler_name'],sampler['scheduler'],sampler['denoise']),(steps,1,'euler','simple',1))
                    self.assertEqual(graph['2']['inputs']['type'],clip)
                    self.assertEqual(graph['5']['class_type'],latent)
                    self.assertEqual(png_values({'prompt':json.dumps(graph)}),dict(size=(w,h),base=True,seed=42,positive=recipe['positive'],negative='',checkpoint=files['modern_model']))
                    if key=='qwen2512':
                        self.assertEqual(graph['10']['inputs']['shift'],3)
                        self.assertEqual(graph['9']['inputs']['strength_model'],1)
                    if key == 'flux3':
                        self.assertEqual(graph['15']['class_type'],'TextGenerateV2')
                        self.assertEqual(graph['3']['inputs']['text'],['15',0])
                        self.assertEqual(graph['13']['inputs']['value'],recipe['positive'])

    def test_exact_supported_format_order_for_every_family(self):
        # Independent literal fixtures: existing sizes preserved, only reordered.
        sdxl = [(1216,832),(832,1216),(1024,1024),(1152,896),(896,1152),
                (1344,768),(768,1344),(1536,640),(640,1536)]
        sd15 = [(768,512),(512,768),(512,512),(640,512),(512,640),
                (768,576),(576,768),(768,432),(432,768)]
        z = [(1536,1024),(1024,1536),(1216,832),(832,1216),(1248,832),(832,1248),
             (1024,1024),(1152,896),(896,1152),(1152,864),(864,1152),
             (1280,720),(720,1280),(1344,768),(768,1344),(1920,1088),(1088,1920),
             (1344,576),(576,1344)]
        flux = [(1536,1024),(1024,1536),(1248,832),(832,1248),(1024,1024),(1280,720),(720,1280)]
        one_mp = [(1248,832),(832,1248),(1024,1024),(1184,880),(880,1184),
                  (1360,768),(768,1360),(1568,672)]
        qwen = [(1584,1056),(1056,1584),(1328,1328),(1472,1104),(1104,1472),(1664,928),(928,1664)]
        chroma = [(1536,1024),(1024,1536),(1248,832),(832,1248),(1024,1024),(1280,720),(720,1280)]
        families = {'SDXL':sdxl, 'Illustrious':sdxl,'Pony':sdxl,'SD 1.5':sd15,
                    'Z-Image':z,'FLUX':flux,'Qwen-Image':qwen,'Anima':one_mp,'Chroma':chroma}
        for family,keys in IMAGE_GROUPS:
            for key in keys:
                with self.subTest(model=key):
                    expected = one_mp if key=='flux3' else families[family]
                    self.assertEqual(sizes_for(key),expected)
                    self.assertEqual(len(expected),len(set(expected)))
                    alignment = 8 if family=='SD 1.5' else 16
                    self.assertTrue(all(w%alignment==0 and h%alignment==0 for w,h in expected))
                    for index,(w,h) in enumerate(expected):
                        if w>h and (h,w) in expected:
                            self.assertEqual(expected[index+1],(h,w))
        files = {role:Path(spec['path']).name for role,spec in zip(NEW_ROLES['chroma'],CAT['chroma'],strict=True)}
        for w,h in ((1024,768),(2056,1024),(1249,832),(2048,2048),
                    (1392,928),(928,1392),(1152,1152),(1344,1008),(1008,1344),
                    (1536,864),(864,1536), (1152,864),(864,1152)):
            with self.assertRaises(ValueError):
                base_graph(dict(model='chroma',width=w,height=h,seed=1,positive='forest',negative=''),files)
