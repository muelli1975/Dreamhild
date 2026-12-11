import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import storage
from dreamhild_workflows import base_graph, output_graph, target_size

RECIPE = dict(model='pony', seed=0, positive='watchmaker', negative='watermark', width=1216, height=832)
FILES = dict(checkpoint='Pony.safetensors',ultra='4x-UltraSharp.pth',seed_model='seed.safetensors',seed_vae='vae.safetensors')

class Workflows(unittest.TestCase):
    def assert_connected(self,g):
        visited=set()
        def visit(k):
            if k in visited:return
            visited.add(k)
            for x in g[k]['inputs'].values():
                if isinstance(x,list):visit(x[0])
        visit('99')
        self.assertEqual(set(g),visited)

    def test_base_model_presets(self):
        for model in ('pony','semi11'):
            g=base_graph(dict(RECIPE,model=model),FILES['checkpoint'])
            self.assert_connected(g)
            self.assertEqual(g['6']['inputs']['seed'],0)
            self.assertEqual(g['6']['inputs']['steps'],30)
            self.assertEqual('2' in g,model=='pony')
            self.assertNotIn('LoraLoader',str(g))

    def test_same_input_all_output_graphs(self):
        for up in ('ultra','vosr','seedvr'):
            for refine in (True,False):
                g=output_graph(RECIPE,'one.png',FILES,up,2160,refine)
                self.assert_connected(g)
                self.assertEqual(g['8']['inputs']['image'],'one.png')
                self.assertEqual(g['50']['inputs']['width'],3157)
                self.assertEqual(g['50']['inputs']['height'],2160)
                if refine:
                    self.assertEqual(g['52']['inputs']['steps'],15)
                    self.assertEqual(g['52']['inputs']['denoise'],0.30)
                else:self.assertNotIn('CheckpointLoaderSimple',str(g))
        self.assertEqual(target_size(832,1216,2160),(1478,2160))
        self.assertEqual(target_size(1216,832,0),(1216,832))

    def test_model_graphs_and_turbo(self):
        from dreamhild_workflows import MODELS, TURBO, LATENT, methods_for, BASE
        files=dict(FILES,z_text='qwen',z_vae='ae',z_model='z',dmd='dmd')
        for key in MODELS:
            recipe=dict(RECIPE,model=key)
            graph=base_graph(recipe,files)
            self.assert_connected(graph)
            self.assertEqual(graph['6']['inputs']['steps'],BASE[key][0])
            if key=='z':
                graph=base_graph(dict(recipe,width=1920,height=1080),files)
                self.assertEqual(graph['5']['inputs']['height'],1088)
                self.assertEqual(graph['12']['inputs']['height'],1080)
            for method in (LATENT,TURBO):
                if method not in methods_for(key):
                    continue
                recipe['base_pass']='dmd' if method==TURBO else 'normal'
                for fresh in (True,False):
                    graph=output_graph(recipe,'base.png',files,'ultra',2160,True,method=method,fresh=fresh)
                    self.assert_connected(graph)
                    self.assertEqual(graph['15']['inputs']['scale_by'],1.5)
                    self.assertEqual('6' in graph,fresh)
                    self.assertEqual(graph['16']['inputs']['steps'],4 if method==TURBO else (25 if key=='real' else 15))
                    if method==TURBO:
                        self.assertEqual(graph['10']['inputs']['strength_model'],.5)
                        if fresh:self.assertEqual(graph['6']['inputs']['steps'],8)

    def test_file_verification_and_reuse(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp, patch.object(storage,'ROOT',Path(tmp)):
            model=Path(tmp)/'external'/'checkpoints'/'Pony_alt.safetensors'
            model.parent.mkdir(parents=True)
            model.write_bytes(b'correct')
            spec=dict(path='models/checkpoints/Pony.safetensors',aliases=[model.name],size=7,
                      sha256=hashlib.sha256(b'correct').hexdigest())
            store=storage.Store(lambda _:None,threading.Event())
            with patch.dict(storage.CAT,test=[spec]):
                self.assertEqual(store.ensure('test',model.parents[1]),[model])
                model.write_bytes(b'WRONG!!')
                with self.assertRaises(ValueError):store.ensure('test',model.parents[1])

    def test_manifests(self):
        for key in ('runtime','ultra','vosr','seedvr','pony','semi11'):
            for s in storage.CAT[key]:
                self.assertEqual(len(bytes.fromhex(s['sha256'])),32)
                self.assertTrue(s['url'].startswith('https://'))
                self.assertNotIn('civitai',s['url'])
        self.assertEqual(len(storage.CAT['vosr']),5)
        self.assertEqual(len(storage.CAT['seedvr']),2)

if __name__=='__main__':unittest.main()
