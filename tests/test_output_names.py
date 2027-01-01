from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from offline import OfflineTestCase
from unittest.mock import patch

from PIL import Image

from dreamhild_workflows import (SIGNATURE, LATENT, LATENT_TWO_PASS, MODELS, PROCEDURES, SD15_LATENT, SD15_PIXEL,
                                 TURBO, UPSCALERS)
from output_names import MODEL_NAMES, UPSCALER_NAMES, save_png, variant_label


class OutputNames(OfflineTestCase):
    def setUp(self):
        super().setUp()
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / 'output'
        self.source = Path(tmp.name) / 'render.png'
        Image.new('RGB', (12, 8), 'navy').save(self.source)
        clock = patch('output_names.date')
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.clock.today.return_value = date(2026, 12, 12)

    def save(self, size=(768,512), **recipe):
        return save_png(self.source, self.folder, recipe, size)

    def test_model_labels_are_independent_of_checkpoint_versions(self):
        for key, label in (('beyond', 'BeyondReality'), ('realanima', 'RealDream-Anima'),
                           ('dream', 'DreamShaper'), ('flux3', 'FLUX.3-Klein'), ('ponyultra', 'PonyRealism')):
            with self.subTest(key=key):
                base = self.save(model=key)
                self.assertTrue(base.name.endswith(f'_{label}_00_Base_768x512.png'))
                self.assertEqual(self.save(source=base, method=SIGNATURE).name,
                                 base.name.replace('_00_Base_', '_01_Signature_'))
                self.assertEqual(base.read_bytes(), self.source.read_bytes())

    def test_series_and_new_day(self):
        first = self.save(model='dream')
        self.assertEqual(first.name,'20261212_001_DreamShaper_00_Base_768x512.png')
        self.assertEqual(self.save((1216,832),model='real',base_pass='dmd').name,
                         '20261212_002_RealVisXL_00_Base-DMD2_1216x832.png')
        self.assertTrue(self.save(model='dream').name.startswith('20261212_003_'))
        self.clock.today.return_value = date(2026, 12, 13)
        self.assertTrue(self.save(model='dream').name.startswith('20261213_001_'))
        hires = self.save((1536,1024),source=first.name,method=SD15_LATENT)
        self.assertEqual(hires.name,'20261212_001_DreamShaper_01_Hires_1536x1024.png')
        self.assertEqual(self.save((3240,2160),source=first.name,method=SIGNATURE).name,
                         '20261212_001_DreamShaper_02_Signature_3240x2160.png')
        scaled = self.save((3240,2160),original_base=first.name,source=hires.name,
                           method=PROCEDURES[1],upscaler='ultra')
        self.assertEqual(scaled.name,'20261212_001_DreamShaper_03_UltraSharp-4x_3240x2160.png')
        self.assertEqual(first.read_bytes(),self.source.read_bytes())
        self.assertTrue(all(path.suffix=='.png' for path in self.folder.iterdir()))

    def test_reopened_base_existing_files_gaps_and_overflow(self):
        self.folder.mkdir()
        stem = '20261212_999_DreamShaper8'
        existing = self.folder / (stem + '_99_Hires_1536x1024.PNG')
        existing.write_bytes(b'preserve')
        (self.folder/'20261212_9999_Notes.png').touch()
        base = stem + '_00_Base_768x512.png'
        self.assertEqual(self.save(source=base,method=SIGNATURE).name,stem+'_100_Signature_768x512.png')
        self.assertEqual(self.save(source=base,method=SIGNATURE).name,stem+'_101_Signature_768x512.png')
        self.assertTrue(self.save(model='dream').name.startswith('20261212_1000_'))
        self.assertEqual(existing.read_bytes(),b'preserve')

    def test_imported_png_uses_literal_stem(self):
        args = dict(source='Nacht [2].Blau.png',method=PROCEDURES[1])
        self.assertEqual(self.save(**args).name,'Nacht [2].Blau_01_Lanczos_768x512.png')
        self.assertEqual(self.save(**args).name,'Nacht [2].Blau_02_Lanczos_768x512.png')
        self.assertLessEqual(len(self.save(**dict(args,source='ä'*120+'.png')).name.encode()),255)

    def test_lut_names_follow_menu_language_and_continue_numbering(self):
        from looks import catalog
        from output_names import LABEL
        base = self.save(model='dream')
        for language,field in (('de','name'),('en','name_en')):
            with patch('language._current',language):
                labels=set()
                for key,entry in catalog().items():
                    label=variant_label(dict(method='lut',lut=dict(id=key,strength=75)))
                    self.assertEqual(label,'LUT-'+entry[field].replace(' ','-')+'-75')
                    self.assertRegex(label,'^'+LABEL+'$')
                    labels.add(label)
                self.assertEqual(len(labels),50)
        with patch('language._current','de'):
            for index,name in enumerate(('Analog sanft','Dia kräftig','Teal & Orange','Preußischblau'),1):
                key=next(k for k,v in catalog().items() if v['name']==name)
                result=self.save(source=base.name,method='lut',lut=dict(id=key,strength=75))
                self.assertIn(f'_0{index}_LUT-'+name.replace(' ','-')+'-75_',result.name)
        with patch('language._current','en'):
            result=self.save(source=base.name,method='lut',lut=dict(id='portra160nc',strength=60))
            self.assertIn('_05_LUT-Soft-Analog-60_',result.name)
            self.assertIn('_06_Signature_',self.save(source=base.name,method=SIGNATURE).name)

    def test_labels(self):
        for names, choices in ((MODEL_NAMES,MODELS),(UPSCALER_NAMES,UPSCALERS)):
            self.assertEqual(names.keys(),choices.keys())
            self.assertEqual(len(set(names.values())),len(choices))
            for label in names.values():
                self.assertRegex(label,r'^[A-Za-z0-9.-]+$')
        for method,up,label in ((SD15_PIXEL,'ultra','Hires-UltraSharp-4x'),
                                (LATENT_TWO_PASS,None,'Hires-2-Pass'),
                                (LATENT_TWO_PASS,'ultra','Hires-2-Pass-UltraSharp-4x'),
                                (LATENT,None,'Hires'),(TURBO,None,'DMD2'),
                                (TURBO,'lite','DMD2-UltraSharp-V2-Lite'),
                                (PROCEDURES[2],'clear','Refine-ClearRealityV1-SPAN-4x')):
            role = 'upscaler' if method in (SD15_PIXEL, PROCEDURES[2]) else 'final_upscaler'
            self.assertEqual(variant_label(dict(method=method, **{role: up})),label)

    def test_separate_upscaler_names(self):
        self.assertEqual(variant_label(dict(method=SD15_PIXEL,upscaler='remacri',final_upscaler='seedvr')),
                         'Hires-Remacri-SeedVR2-3B-INT8')
        self.assertEqual(variant_label(dict(method=SIGNATURE,final_upscaler='vosr')), 'Signature-VOSR-2.0')

    def test_concurrent_saves_do_not_reuse_numbers(self):
        with ThreadPoolExecutor(max_workers=6) as pool:
            bases=list(pool.map(lambda key:self.save(model=key),MODELS))
            self.assertEqual(len({p.name.split('_')[1] for p in bases}),len(MODELS))
            def variant(key):
                return self.save(source=bases[0].name,method=PROCEDURES[1],upscaler=key)
            items=list(pool.map(variant,UPSCALERS))
            self.assertEqual(len({p.name.split('_')[3] for p in items}),len(UPSCALERS))
        self.assertEqual(set(self.folder.iterdir()),set(bases+items))

    def test_pending_windows_reservation_and_real_denial(self):
        mkdir = Path.mkdir
        denied = PermissionError('access denied')
        denied.winerror = 5
        def pending(path,*args,**kwargs):
            if path.name.endswith('.lock'):
                if path.name.endswith('-1.lock'):
                    (path.parent/'20261212_001_Photon_00_Base_768x512.png').write_bytes(b'other instance')
                raise denied
            return mkdir(path,*args,**kwargs)
        with patch.object(Path,'mkdir',pending):
            with self.assertRaises(PermissionError):
                self.save(model='dream')
        self.assertEqual(self.save(model='dream').name,'20261212_002_DreamShaper_00_Base_768x512.png')

    def test_failed_copy_leaves_no_output(self):
        with patch('output_names.shutil.copyfile', side_effect=OSError('full')):
            with self.assertRaises(OSError):
                self.save(model='dream')
        self.assertEqual(list(self.folder.iterdir()),[])
        self.assertTrue(self.save(model='dream').name.startswith('20261212_001_'))
