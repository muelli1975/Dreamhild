import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import tempfile
from pathlib import Path
from threading import Event, Thread
import unittest
from unittest.mock import patch
import storage
from preload_models import inspect_files
from seeds import MAX_SEED, parse_seed, seed_from_metadata, variation_seeds


class Preloads(unittest.TestCase):
    def test_image_group_coverage(self):
        from preload_models import IMAGE_GROUPS, ASSISTANTS, HIRES, UPSCALER_GROUPS, LABELS
        from dreamhild_workflows import MODELS
        images=[k for _,keys in IMAGE_GROUPS for k in keys]
        self.assertCountEqual(images,list(MODELS))
        self.assertEqual(dict(IMAGE_GROUPS)['Z-Image'],('z','zanime'))
        self.assertEqual(dict(IMAGE_GROUPS)['FLUX'],('flux',))
        all_keys=images+[k for _,keys in UPSCALER_GROUPS for k in keys]+list(ASSISTANTS)+list(HIRES)
        self.assertCountEqual(all_keys,list(set(LABELS)-{'runtime'}))

    def test_original_hires_bundles(self):
        from app import App
        from dreamhild_workflows import CLASSIC, output_graph
        from preload_models import LABELS
        from unittest.mock import Mock
        store = Mock()
        store.ensure.side_effect = lambda key: [Path(spec['path']) for spec in storage.CAT[key]]
        for key,first in [('rev','remacri'),('rv','ultra'),('cyber','nickel')]:
            bundle = key+'_hires'
            self.assertIn(bundle,LABELS)
            paths = App.prepare(None,store,[key,bundle])
            self.assertEqual(paths['classic_first'], Path(storage.CAT[first][0]['path']))
            self.assertEqual(paths['siax'], Path(storage.CAT['siax'][0]['path']))
            self.assertEqual(paths['ultra'], Path(storage.CAT['ultra'][0]['path']))
            self.assertEqual(len(storage.CAT[bundle]),len(set(paths.values())-{paths['checkpoint']}))
            recipe=dict(model=key,seed=1,width=768,height=512,positive='sunset',negative='')
            graph=output_graph(recipe,'saved.png',{k:v.name for k,v in paths.items()},None,2160,True,method=CLASSIC)
            self.assertEqual(graph['49']['inputs']['upscale_model'],['45' if key=='rv' else '50',0])
            self.assertEqual(sum(n['class_type']=='UpscaleModelLoader' for n in graph.values()),len(storage.CAT[bundle]))

    def test_partial_bytes_resume_and_verified_local(self):
        data=b'0123456789'*10000
        ranges=[]
        class Source(BaseHTTPRequestHandler):
            def do_GET(self):
                offset=int(self.headers['Range'][6:-1])
                ranges.append(offset)
                self.send_response(206)
                self.send_header('Content-Range',f'bytes {offset}-{len(data)-1}/{len(data)}')
                self.send_header('Content-Length',str(len(data)-offset))
                self.end_headers();self.wfile.write(data[offset:])
            def log_message(self,*_):pass
        with ThreadingHTTPServer(('127.0.0.1',0),Source) as server,tempfile.TemporaryDirectory() as d:
            Thread(target=server.serve_forever,daemon=True).start()
            path=Path(d)/'test.pth'
            spec=dict(path=path.name,size=len(data),sha256=hashlib.sha256(data).hexdigest(),
                      url=f'http://127.0.0.1:{server.server_port}/test')
            try:
                with patch.object(storage,'ROOT',Path(d)),patch.dict(storage.CAT,test=[spec]):
                    Path(str(path)+'.part').write_bytes(data[:1234])
                    store=storage.Store(lambda _:None,Event())
                    self.assertEqual(inspect_files('test',store),{path.name:len(data)-1234})
                    store.ensure('test')
                    self.assertEqual(ranges,[1234])
                    self.assertEqual(inspect_files('test',store),{})
                    path.write_bytes(b'X'*len(data))
                    with self.assertRaises(ValueError):inspect_files('test',store)
            finally:server.shutdown()

    def test_variation_sequence_and_png(self):
        self.assertEqual(variation_seeds(MAX_SEED,3),[MAX_SEED,0,1])
        self.assertEqual(len(set(variation_seeds(None,100))),100)
        self.assertIsNone(parse_seed(str(MAX_SEED+1)))
        self.assertEqual(seed_from_metadata({'prompt':'{"1":{"class_type":"KSampler","inputs":{"seed":9}}}'}),9)
