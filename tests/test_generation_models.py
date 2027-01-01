"""Contract checks for the native ComfyUI workflows."""
import json
from pathlib import Path
from offline import OfflineTestCase
from unittest.mock import Mock
from threading import Event

from app import App, SIZE_LABELS
from dreamhild_workflows import ULTIMATE, MODELS, methods_for, PROCEDURES, sizes_for, base_graph
from generation_models import NEW_MODELS, NEW_ROLES
from preload_models import IMAGE_GROUPS
from prompting import EXAMPLES, NEGATIVE, POSITIVE
from results import checkpoint_key
from seeds import png_values
from storage import CAT

class GenerationModels(OfflineTestCase):
    def test_exact_catalog_and_pinned_bundles(self):
        self.assertEqual(len(MODELS),25)
        self.assertEqual(len(IMAGE_GROUPS),8)
        self.assertFalse({'par','zavy','rv','ponyrealism','rv_hires','ernie'} & CAT.keys())
        self.assertNotIn('ernie', MODELS)
        self.assertNotIn('ernie', EXAMPLES)
        self.assertFalse(any('ernie' in spec['path'].lower() for specs in CAT.values() for spec in specs))
        from contextlib import nullcontext
        store = Mock()
        store.queue_missing.return_value = nullcontext()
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
        for key, shared in (('beyond','z'), ('realanima','anima')):
            self.assertEqual(CAT[key][1:], CAT[shared][1:])
            self.assertNotEqual(CAT[key][0]['sha256'], CAT[shared][0]['sha256'])
            self.assertEqual(checkpoint_key(Path(CAT[key][0]['path']).name), key)
            self.assertEqual(methods_for(key), PROCEDURES[:2])
        self.assertEqual(CAT['qwen2512'][2],CAT['anima'][2])
        self.assertEqual(CAT['schnell'][3],CAT['z'][2])
        for mapping in (MODELS, CAT, EXAMPLES, NEGATIVE, POSITIVE, NEW_MODELS, NEW_ROLES):
            self.assertNotIn('chroma', mapping)
        for retired in ('Chroma1-HD-fp8mixed.safetensors',
                        'Chroma1-HD-flash-heun-fp8_scaled_original_full.safetensors'):
            self.assertIsNone(checkpoint_key(retired))
        self.assertFalse(any('chroma' in spec['path'].lower() for specs in CAT.values() for spec in specs))
        self.assertNotIn('krea2',CAT)
        self.assertNotIn('krea2',MODELS)
        self.assertNotIn('krea2',EXAMPLES)
        self.assertFalse(any('krea' in spec['path'].lower() for specs in CAT.values() for spec in specs))
        self.assertEqual(CAT['flux3'][2],CAT['flux'][2])

    def test_pony_realism_ultra_exact_checkpoint_and_sampling(self):
        from dreamhild_workflows import LATENT, LATENT_TWO_PASS, TURBO_BASE, TURBO, output_graph
        from preload_models import NOTES, MODEL_PAGES
        from output_names import MODEL_NAMES
        spec, = CAT['ponyultra']
        basename = 'ponyRealism_V23ULTRA.safetensors'
        self.assertEqual(spec['path'], 'models/checkpoints/' + basename)
        self.assertEqual(spec['size'], 6938040706)
        self.assertEqual(spec['sha256'], '06b76e07b79f3955fe7c0beb15b5b6043c895c39cbdb9f66a9c9bed402f5a302')
        self.assertEqual(spec['url'], 'https://huggingface.co/75dhsx/ZyloO/resolve/2e6b90b07b62b507ef84ad8efdffdb7a88a1f333/' + basename + '?download=true')
        self.assertEqual(checkpoint_key(basename), 'ponyultra')
        self.assertIsNone(checkpoint_key('ponyRealism_V23.safetensors'))
        self.assertIsNone(checkpoint_key('PonyRealism_v2.3_VAE.safetensors'))
        self.assertEqual(NOTES['ponyultra'], 'FAIPL · Pony-Basis')
        self.assertTrue(MODEL_PAGES['ponyultra'].endswith('modelVersionId=1920896'))
        self.assertEqual(MODEL_NAMES['ponyultra'], 'PonyRealism')
        self.assertEqual(methods_for('ponyultra'), (*PROCEDURES, LATENT, LATENT_TWO_PASS, ULTIMATE, TURBO_BASE, TURBO))
        from contextlib import nullcontext
        store = Mock()
        store.queue_missing.return_value = nullcontext()
        store.ensure.return_value = [Path(spec['path'])]
        self.assertEqual(App.prepare(None,store,['ponyultra']), {'checkpoint':Path(spec['path'])})
        for w,h in sizes_for('ponyultra'):
            with self.subTest(size=(w,h)):
                recipe=dict(model='ponyultra',width=w,height=h,seed=42,positive='a red scarf',negative='blur')
                graph=base_graph(recipe,basename)
                sampler=graph['6']['inputs']
                self.assertEqual((sampler['steps'],sampler['cfg'],sampler['sampler_name'],sampler['scheduler'],sampler['denoise']),
                                 (30,6.5,'dpmpp_2m_sde','karras',1))
                self.assertEqual(graph['2']['inputs'], dict(clip=['1',1],stop_at_clip_layer=-2))
                self.assertEqual(graph['3']['inputs']['clip'], ['2',0])
                self.assertEqual(graph['4']['inputs']['clip'], ['2',0])
                self.assertEqual(png_values({'prompt':json.dumps(graph)}),
                                 dict(size=(w,h),base=True,seed=42,positive='a red scarf',negative='blur',checkpoint=basename))
                hires=output_graph(recipe,'saved.png',{'checkpoint':basename},'ultra',2*h,True,method=LATENT_TWO_PASS)
                for index,strength in (('16',.55),('19',.45)):
                    inputs=hires[index]['inputs']
                    self.assertEqual((inputs['steps'],inputs['cfg'],inputs['sampler_name'],inputs['scheduler'],inputs['denoise']),
                                     (15,6.5,'dpmpp_2m_sde','karras',strength))

    def test_agreed_model_default_sizes(self):
        # Explicit independent expectations, not derived from the production lists.
        expected = {
            'real': (1216, 832), 'jug': (1216, 832),
            'art': (1216, 832), 'night': (1216, 832), 'cyberxl': (1216, 832),
            'dreamxl': (1216, 832), 'ill': (1216, 832), 'illsemi': (1216, 832),
            'perfect': (1216, 832), 'pony': (1216, 832), 'ponysemi': (1216, 832),
            'ponyultra': (1216, 832),
            'dream': (768, 512), 'photon': (768, 512), 'rev': (768, 512),
            'cyber': (768, 512), 'z': (1536, 1024), 'zanime': (1536, 1024), 'beyond': (1536, 1024),
            'flux': (1248, 832), 'schnell': (1248, 832), 'flux3': (1248, 832),
            'qwen2512': (1584, 1056), 'anima': (1248, 832), 'realanima': (1248, 832),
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

    def test_flux_restore_automatic_size_manual_choice_and_preset(self):
        for key in ('flux', 'schnell'):
            for explicit in (False, True, None):
                with self.subTest(model=key, size_explicit=explicit):
                    app = Mock(prompt_model=key, available_models=MODELS, available_upscalers={})
                    app.model_available.side_effect = lambda value: value in MODELS
                    app.model.get.return_value = MODELS[key]
                    app.format.set.side_effect = lambda value: setattr(app.format.get, 'return_value', value)
                    App.restore(app, {'model': key, 'size': '1536 × 1024'}, size_explicit=explicit)
                    self.assertEqual(app.format.get(), '1248 × 832' if explicit is False else '1536 × 1024')
                    self.assertEqual(app.size_explicit, explicit is not False)

    def test_graph_and_metadata_each_supported_size(self):
        expected={'flux3':(16,'flux3','EmptyFlux2LatentImage'),
                  'qwen2512':(8,'qwen_image','EmptySD3LatentImage'),
                  'realanima':(23,'stable_diffusion','EmptyLatentImage'),
                  'anima':(8,'stable_diffusion','EmptyLatentImage')}
        for key,(steps,clip,latent) in expected.items():
            files={role:Path(spec['path']).name for role,spec in zip(NEW_ROLES[key],CAT[key],strict=True)}
            for w,h in sizes_for(key):
                with self.subTest(key=key,size=(w,h)):
                    self.assertEqual((w%16,h%16),(0,0))
                    recipe=dict(model=key,width=w,height=h,positive='A sign reads "WINTER".',negative='',seed=42)
                    graph=base_graph(recipe,files)
                    sampler=graph['6']['inputs']
                    cfg, name = (4,'er_sde') if key=='realanima' else (1,'euler')
                    self.assertEqual((sampler['steps'],sampler['cfg'],sampler['sampler_name'],sampler['scheduler'],sampler['denoise']),(steps,cfg,name,'simple',1))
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
        # Check each complete list independently of the workflow definitions.
        sdxl = [(1216,832),(832,1216),(1024,1024),(1152,896),(896,1152),
                (1344,768),(768,1344),(1536,640),(640,1536)]
        sd15 = [(768,512),(512,768),(512,512),(640,512),(512,640),
                (768,576),(576,768),(768,432),(432,768)]
        z = [(1536,1024),(1024,1536),(1216,832),(832,1216),(1248,832),(832,1248),
             (1024,1024),(1152,896),(896,1152),(1152,864),(864,1152),
             (1280,720),(720,1280),(1344,768),(768,1344),(1920,1088),(1088,1920),
             (1344,576),(576,1344)]
        z_turbo = [*z[:7],(1280,1280),*z[7:11],(1472,1104),(1104,1472),
                   *z[11:15],(1536,864),(864,1536),*z[15:]]
        beyond = [*z_turbo[:10],(1440,1120),(1120,1440),*z_turbo[10:],(1680,720),(720,1680)]
        perfect = [*sdxl[:2],(1440,960),(960,1440),(1536,1024),(1024,1536),*sdxl[2:]]
        flux = [(1248,832),(832,1248),(1536,1024),(1024,1536),(1024,1024),(1280,720),(720,1280)]
        one_mp = [(1248,832),(832,1248),(1024,1024),(1184,880),(880,1184),
                  (1360,768),(768,1360),(1568,672),(672,1568)]
        qwen = [(1584,1056),(1056,1584),(1328,1328),(1472,1104),(1104,1472),(1664,928),(928,1664)]
        families = {'SDXL':sdxl, 'Illustrious':sdxl,'Pony':sdxl,'SD 1.5':sd15,
                    'Z-Image':z,'FLUX':flux,'Qwen-Image':qwen,'Anima':one_mp}
        overrides = {'z':z_turbo, 'beyond':beyond, 'perfect':perfect, 'flux3':one_mp}
        for family,keys in IMAGE_GROUPS:
            for key in keys:
                with self.subTest(model=key):
                    expected = overrides.get(key, families[family])
                    self.assertEqual(sizes_for(key),expected)
                    self.assertTrue(all(f'{w} × {h}' in SIZE_LABELS for w,h in expected))
                    self.assertEqual(len(expected),len(set(expected)))
                    alignment = 8 if family=='SD 1.5' else 16
                    self.assertTrue(all(w%alignment==0 and h%alignment==0 for w,h in expected))
                    for index,(w,h) in enumerate(expected):
                        if w>h and (h,w) in expected:
                            self.assertEqual(expected[index+1],(h,w))
