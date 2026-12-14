import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest

from PIL import Image, PngImagePlugin

from embeddings import ALTERNATIVES, NAMES, active, update
from looks import Look, apply_look, catalog, export_variant
from prompting import NEGATIVE
from storage import CAT, RES, Cancelled


class EmbeddingTests(unittest.TestCase):
    def test_cyberxl_v2(self):
        from preload_models import LABELS
        key = ALTERNATIVES['cyberxl']
        spec, = CAT[key]
        self.assertIn('v2.0', LABELS[key])
        self.assertIn('huggingface.co/cyberdelia/essential_textual_inversions/resolve/', spec['url'])
        self.assertEqual(spec['sha256'], 'b61708208326b26fc804e8540930819b47841a17524c12748edd4adab8acddb8')
        self.assertEqual(spec['size'], 360600)
        self.assertEqual(update('cyberxl', NEGATIVE['cyberxl'], key, True), 'embedding:sdxl_cyberrealistic_simpleneg')

    def test_select_individual_weighted_tokens(self):
        text = '(embedding:UnrealisticDream:0.65), (my words:1.3)'
        self.assertEqual(update('dream',text,'UnrealisticDream',True),text)
        pair = update('dream',text,'BadDream',True)
        self.assertEqual(active(pair),{'BadDream','UnrealisticDream'})
        self.assertEqual(update('dream',pair,'BadDream',False),text)
        self.assertEqual(update('dream',pair,'UnrealisticDream',False),'(my words:1.3), embedding:BadDream')
        self.assertFalse(active('embedding:BadDreamX'))
        self.assertEqual(active('embedding:BadDream.pt'),{'BadDream'})

    def test_alternatives_and_catalog(self):
        for key,name in ALTERNATIVES.items():
            text = NEGATIVE[key]+', my words'
            value = update(key,text,name,True)
            self.assertEqual(value,'embedding:'+name+', my words')
            self.assertEqual(update(key,value,name,False),text)
            custom = update(key,'my own prompt',name,True)
            self.assertEqual(update(key,custom,name,False),'my own prompt')
        for name in NAMES:
            spec, = CAT[name]
            self.assertEqual(Path(spec['path']).stem,name)
            self.assertRegex(spec['url'],r'/resolve/[0-9a-f]{40}/')
            self.assertEqual(len(bytes.fromhex(spec['sha256'])),32)
        self.assertEqual(CAT['dream_checkpoint']+CAT['BadDream']+CAT['UnrealisticDream'],CAT['dream'])


class LookTests(unittest.TestCase):
    def test_catalog(self):
        self.assertEqual(len(catalog()),50)
        image = Image.new('RGB',(16,16),(80,140,188))
        for key,entry in catalog().items():
            data = (RES/'assets/luts'/entry['file']).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(),entry['sha256'])
            self.assertEqual(apply_look(image, Look(key,100)).size,image.size)
        self.assertEqual(apply_look(image,Look(key,0)).tobytes(),image.tobytes())

    def test_lut_does_not_propagate_obsolete_identifier(self):
        import json
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            base=folder/'image.png'
            info=PngImagePlugin.PngInfo()
            metadata={'extra':{'ds':{'scale':0.75},'dreamhild':{'role':'base','id':'a'*32}}}
            info.add_text('workflow',json.dumps(metadata))
            info.add_text('prompt','{}')
            Image.new('RGB',(16,16)).save(base,pnginfo=info)
            original=base.read_bytes()
            out,_,_=export_variant(base,base,folder,{},Look('portra160nc',50),Event())
            self.assertEqual(original,base.read_bytes())
            with Image.open(out) as image:
                self.assertEqual(set(image.text),{'prompt','workflow'})
                self.assertEqual(json.loads(image.text['workflow']),{'extra':{'ds':{'scale':0.75}}})

    def test_variant_and_metadata(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            base=folder/'20261213_001_Model_00_Base_32x24.png'
            path=folder/'20261213_001_Model_01_Hires_64x48.png'
            image=Image.new('RGB',(64,48),(70,140,190))
            info=PngImagePlugin.PngInfo()
            info.add_text('prompt','{"1":"Bäume"}')
            info.add_text('workflow','{"2":"🌳"}')
            info.add_text('parameters','no')
            image.save(path,pnginfo=info)
            original=path.read_bytes()
            look=Look(next(iter(catalog())),55)
            event=Event()
            for n in (2,3):
                result,recipe,_=export_variant(path,base,folder,dict(model='dream'),look,event)
                self.assertIn(f'_0{n}_LUT-',result.name)
                with Image.open(result) as saved:
                    self.assertEqual(saved.text,{'prompt':'{"1":"Bäume"}','workflow':'{"2":"🌳"}'})
                    self.assertEqual(saved.tobytes(),apply_look(image,look).tobytes())
                    self.assertNotEqual(saved.tobytes(),image.tobytes())
            self.assertEqual(original,path.read_bytes())
            event.set()
            with self.assertRaises(Cancelled):
                export_variant(path,base,folder,{},look,event)
            self.assertEqual(len(list(folder.iterdir())),3)
