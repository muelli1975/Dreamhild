"""Contract checks for the three new native ComfyUI workflows."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock
from threading import Event

from app import App
from dreamhild_workflows import MODELS, methods_for, PROCEDURES, sizes_for, base_graph
from generation_models import NEW_MODELS, NEW_ROLES
from preload_models import IMAGE_GROUPS
from prompting import EXAMPLES
from results import checkpoint_key
from seeds import png_values
from storage import CAT

class GenerationModels(TestCase):
    def test_exact_catalog_and_pinned_bundles(self):
        self.assertEqual(len(MODELS),23)
        self.assertEqual(len(IMAGE_GROUPS),8)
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
                self.assertEqual(EXAMPLES[key],[])
        self.assertEqual(CAT['qwen2512'][2],CAT['anima'][2])
        self.assertEqual(CAT['flux3'][2],CAT['flux'][2])

    def test_graph_and_metadata_each_supported_size(self):
        expected={'flux3':(16,'flux3','EmptyFlux2LatentImage'),
                  'qwen2512':(8,'qwen_image','EmptySD3LatentImage'),
                  'anima':(8,'stable_diffusion','EmptyLatentImage')}
        for key,(steps,clip,latent) in expected.items():
            files={role:Path(spec['path']).name for role,spec in zip(NEW_ROLES[key],CAT[key],strict=True)}
            for w,h in sizes_for(key):
                with self.subTest(key=key,size=(w,h)):
                    self.assertEqual((w%16,h%16),(0,0))
                    recipe=dict(model=key,width=w,height=h,positive='A sign reads "WINTER".',negative='',seed=42)
                    graph=base_graph(recipe,files)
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
