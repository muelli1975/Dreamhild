import hashlib
from io import BytesIO
import tempfile
from pathlib import Path
from threading import Event
from offline import OfflineTestCase
from unittest.mock import patch
import storage
from preload_models import inspect_files
from seeds import MAX_SEED, parse_seed, seed_from_metadata, variation_seeds


class Preloads(OfflineTestCase):
    def test_scan_only_writes_changed_choices_and_respects_user_input(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from tkinter import Tcl, BooleanVar
        from preload_models import PreloadDialog
        root = Tcl()
        changes = []
        values = {}
        for name in ('missing', 'present', 'chosen', 'bundled', 'stale'):
            value = BooleanVar(root, name in ('chosen', 'stale'))
            value.trace_add('write', lambda *args, k=name: changes.append((k, values[k].get())))
            values[name] = value
        dialog = SimpleNamespace(timer=None, values=values, plans={}, errors={},
                                 app=SimpleNamespace(runtime_key='runtime'),
                                 touched={'chosen', 'bundled'}, bundled_controls={'bundled': Mock()},
                                 update_total=Mock(), after=Mock(), poll=Mock())
        with patch('preload_models.Thread'):
            PreloadDialog.scan(dialog)
        self.assertEqual(changes, [('stale', False)])
        for name in values:
            pending = {} if name in ('present', 'bundled') else {'file': 5}
            dialog.queue.put(('plan', (name, pending)))
        dialog.queue.put(('done', None))
        with patch('preload_models.set_control_state') as state:
            PreloadDialog.poll(dialog)
            state.assert_called_once_with(dialog.bundled_controls['bundled'], 'disabled')
        self.assertEqual(changes, [('stale', False), ('present', True), ('bundled', True)])
        self.assertTrue(values['chosen'].get())
        self.assertIsNone(dialog.timer)

    def test_decimal_download_units(self):
        from preload_models import amount
        for size, expected in ((0, '0 Byte'), (999, '999 Byte'), (1000, '1.0 kB'),
                               (24_655, '24.7 kB'), (1_000_000, '1.0 MB'),
                               (999_900_000, '999.9 MB'), (1_000_000_000, '1.0 GB'),
                               (6_938_040_706, '6.9 GB')):
            with self.subTest(size=size):
                self.assertEqual(amount(size), expected)

    def test_image_group_coverage(self):
        from preload_models import IMAGE_GROUPS, ASSISTANTS, EXTRAS, OPTIONAL_UPSCALERS, LABELS
        from dreamhild_workflows import MODELS
        images=[k for _,keys in IMAGE_GROUPS for k in keys]
        self.assertCountEqual(images,list(MODELS))
        self.assertEqual(len(images),25)
        self.assertEqual([title for title,_ in IMAGE_GROUPS],['SDXL','Illustrious','Pony','SD 1.5','Z-Image','FLUX','Qwen-Image','Anima'])
        for title,keys in IMAGE_GROUPS:
            names=[MODELS[k].split(' · ')[0].casefold() for k in keys]
            self.assertEqual(names,sorted(names),title)
        self.assertEqual(dict(IMAGE_GROUPS)['Pony'],('pony','ponysemi','ponyultra'))
        self.assertEqual(dict(IMAGE_GROUPS)['Z-Image'],('beyond','zanime','z'))
        self.assertEqual(dict(IMAGE_GROUPS)['Anima'],('anima','realanima'))
        self.assertEqual(dict(IMAGE_GROUPS)['FLUX'],('schnell','flux','flux3'))
        self.assertEqual(OPTIONAL_UPSCALERS,('kandinsky','seedvr','seedvr7','vosr'))
        expected_extras = ('glasses','dmd','lcm')
        if not storage.UNIX_RUNTIME:
            expected_extras += ('detail_face_hand', 'detail_sam', 'detail_foot', 'detailer')
        self.assertEqual(EXTRAS, expected_extras)
        all_keys=images+list(OPTIONAL_UPSCALERS)+list(ASSISTANTS)+list(EXTRAS)
        self.assertTrue(set(all_keys) <= LABELS.keys())
        self.assertFalse(any(s['path'].startswith('models/upscale_models/') for k in all_keys for s in storage.CAT[k]))

    def test_schnell_fp8_without_gguf_dependency(self):
        from app import App
        from results import checkpoint_key
        from unittest.mock import Mock
        specs = storage.CAT['schnell']
        self.assertEqual(len(specs), 4)
        self.assertEqual(specs[0]['path'], 'models/diffusion_models/flux1-schnell-fp8-e4m3fn.safetensors')
        self.assertEqual(specs[0]['size'], 11891329784)
        self.assertEqual(specs[0]['sha256'], 'bbdfba27fed8ff3be237523fb37b83821a6c4bbaa1db43ef9288767d0e4042fb')
        self.assertTrue(all(s['path'].endswith('.safetensors') for s in specs))
        self.assertEqual(specs[-1], storage.CAT['z'][2])
        from contextlib import nullcontext
        store = Mock()
        store.queue_missing.side_effect = lambda keys, approved: nullcontext()
        store.ensure.side_effect = lambda key: [Path(s['path']) for s in storage.CAT[key]]
        files = App.prepare(None, store, ['schnell'])
        self.assertEqual(set(files), {'flux_model', 'flux_clip', 'flux_text', 'flux_vae'})
        self.assertEqual(checkpoint_key(files['flux_model'].name), 'schnell')
        self.assertIsNone(checkpoint_key('flux1-schnell-Q4_K_M.gguf'))
        self.assertTrue(any(Path(s['path']).name.startswith('gguf-') for s in storage.CAT['kandinsky']))

    def test_shared_upscaler_order(self):
        from upscalers import GROUPS, UPSCALERS
        self.assertEqual([heading for heading, _ in GROUPS], ['ESRGAN', 'DAT', 'MoSR', 'RealPLKSR', 'SPAN', 'SwinIR', 'Generative Upscaler'])
        self.assertCountEqual([key for _, group in GROUPS for key in group]+['lanczos'], UPSCALERS.keys())
        self.assertEqual(GROUPS[-1][1], ('kandinsky','seedvr','seedvr7','vosr'))

    def test_included_files_cover_classic_and_ultimate(self):
        from dreamhild_workflows import SD15
        from upscalers import GROUPS
        from unittest.mock import Mock
        store=Mock()
        store.ensure.side_effect=lambda k: [Path(s['path']) for s in storage.CAT[k]]
        classic=[k for _,group in GROUPS[:-1] for k in group]
        expected={s['path'] for k in classic+[m+'_hires' for m in SD15] for s in storage.CAT[k]}
        files=storage.bundled_upscalers(store)
        self.assertEqual(set(files),expected)
        self.assertEqual(storage.CAT['photon_hires'],storage.CAT['esr4'] + storage.CAT['siax'])
        self.assertEqual(Path(storage.CAT['esr4'][0]['path']).name, 'RealESRGAN_x4.pth')
        self.assertEqual(len(files),21)
        self.assertTrue(all(Path(p).parent==Path('models/upscale_models') for p in files))

    def test_assistants_only_download_runtime_once(self):
        for suffix in ('','_cuda'):
            keys=['assistant'+suffix,'assistant_gemma'+suffix]
            self.assertEqual(storage.CAT[keys[0]][1:],storage.CAT['assistant'+suffix+'_custom'])
            self.assertEqual(storage.CAT[keys[0]][1:],storage.CAT[keys[1]][1:])
            def tiny(spec):
                data=spec['path'].encode()
                return dict(spec,size=len(data),sha256=hashlib.sha256(data).hexdigest())
            catalog={k:[tiny(s) for s in storage.CAT[k]] for k in keys}
            with tempfile.TemporaryDirectory() as d, patch.object(storage,'ROOT',Path(d)), patch.dict(storage.CAT,catalog):
                downloaded=[]
                def download(spec):
                    path=Path(d)/spec['path']
                    path.parent.mkdir(parents=True,exist_ok=True)
                    path.write_bytes(spec['path'].encode())
                    downloaded.append(spec['path'])
                    return path
                for key in keys:
                    store=storage.Store(lambda _:None,Event())
                    store.download=download
                    store.ensure(key)
                self.assertCountEqual(downloaded,{s['path'] for specs in catalog.values() for s in specs})

    def test_original_hires_bundles(self):
        from app import App
        from dreamhild_workflows import SIGNATURE, output_graph
        from preload_models import LABELS
        from unittest.mock import Mock
        from contextlib import nullcontext
        store = Mock()
        store.queue_missing.side_effect = lambda keys, approved: nullcontext()
        store.ensure.side_effect = lambda key: [Path(spec['path']) for spec in storage.CAT[key]]
        for key,first in [('rev','remacri'),('cyber','nickel')]:
            bundle = key+'_hires'
            self.assertIn(bundle,LABELS)
            paths = App.prepare(None,store,[key,bundle])
            self.assertEqual(paths['signature_first'], Path(storage.CAT[first][0]['path']))
            self.assertEqual(paths['siax'], Path(storage.CAT['siax'][0]['path']))
            self.assertNotIn('ultra',paths)
            self.assertEqual(len(storage.CAT[bundle]),len(set(paths.values())-{paths['checkpoint']}))
            paths = App.prepare(None,store,[key,bundle,'ultra'])
            recipe=dict(model=key,seed=1,width=768,height=512,positive='sunset',negative='')
            graph=output_graph(recipe,'saved.png',{k:v.name for k,v in paths.items()},None,2160,True,method=SIGNATURE)
            self.assertEqual(graph['49']['inputs']['upscale_model'],['50',0])
            self.assertEqual(sum(n['class_type']=='UpscaleModelLoader' for n in graph.values()),len(set(paths.values())-{paths['checkpoint']}))

    def test_partial_bytes_resume_and_verified_local(self):
        data=b'0123456789'*10000
        def resume(request, **kwargs):
            self.assertEqual(request.get_header('Range'), 'bytes=1234-')
            response = BytesIO(data[1234:])
            response.status = 206
            response.headers = {'Content-Range': f'bytes 1234-{len(data)-1}/{len(data)}'}
            return response

        with (tempfile.TemporaryDirectory() as d, patch.object(storage, 'ROOT', Path(d)),
              patch.object(storage, 'urlopen', side_effect=resume) as get):
            path = Path(d)/'test.pth'
            spec = dict(path=path.name, size=len(data), sha256=hashlib.sha256(data).hexdigest(),
                        url='https://fixture.invalid/test')
            with patch.dict(storage.CAT, test=[spec]):
                Path(str(path)+'.part').write_bytes(data[:1234])
                store = storage.Store(lambda _: None, Event())
                self.assertEqual(inspect_files('test',store.event), {path.name:len(data)-1234})
                store.ensure('test')
                self.assertEqual(path.read_bytes(), data)
                self.assertEqual(inspect_files('test',store.event), {})
                path.write_bytes(b'X'*len(data))
                self.assertEqual(inspect_files('test',store.event), {})
                with self.assertRaises(ValueError):
                    store.ensure('test')
                get.assert_called_once()

    def test_variation_sequence_and_png(self):
        self.assertEqual(variation_seeds(MAX_SEED,3),[MAX_SEED,0,1])
        self.assertEqual(len(set(variation_seeds(None,100))),100)
        self.assertIsNone(parse_seed(str(MAX_SEED+1)))
        self.assertEqual(seed_from_metadata({'prompt':'{"1":{"class_type":"KSampler","inputs":{"seed":9}}}'}),9)

    def test_metadata_only_scan_and_content_check_before_use(self):
        from queue import Queue
        from preload_models import scan_models
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'before'
            root.mkdir()
            specs={}
            for name,size in [('large',4),('cached',3),('small',2)]:
                data=name[0].encode()*(size*1024**2)
                (root/name).write_bytes(data)
                specs[name]=[dict(path=name,size=len(data),sha256=hashlib.sha256(data).hexdigest())]
            with patch.object(storage,'ROOT',root):
                self.assertTrue(storage.Store(lambda _:None,Event()).verify(root/'cached',specs['cached'][0]))
            root=root.rename(Path(d)/'moved')
            specs['shared']=specs['large']
            specs['pair']=[*specs['large'],dict(specs['small'][0],path='absent')]
            events=Queue()
            with patch.object(storage,'ROOT',root),patch.dict(storage.CAT,specs):
                with patch.object(Path,'open',side_effect=AssertionError('List opened a file')):
                    scan_models(specs,Event(),events)
                for name in ('large','cached','small','shared'):
                    self.assertEqual(events.get_nowait(),('plan',(name,{})))
                self.assertEqual(events.get_nowait(),('plan',('pair',{'absent':2*1024**2})))
                self.assertEqual(events.get_nowait(),('done',None))
                store=storage.Store(lambda _:None,Event())
                self.assertTrue(store.verify(root/'cached',specs['cached'][0]))
                with (root/'cached').open('r+b') as f:
                    f.write(b'X')
                self.assertEqual(inspect_files('cached',Event()),{})
                with self.assertRaises(ValueError):store.ensure('cached')
                (root/'small').write_bytes(b'x')
                with self.assertRaises(ValueError):inspect_files('small',Event())
                (root/'small').rename(root/'small.part')
                self.assertEqual(inspect_files('small',Event()),{'small':2*1024**2-1})
                (root/'small.part').write_bytes(b'y'*(2*1024**2))
                self.assertEqual(inspect_files('small',Event()),{'small':0})
                cancel=Event()
                cancel.set()
                scan_models(specs,cancel,events)
                self.assertEqual(events.get_nowait(),('done',None))
