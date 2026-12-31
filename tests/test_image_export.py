from pathlib import Path
from tempfile import TemporaryDirectory
from offline import OfflineTestCase

from PIL import Image, PngImagePlugin

from image_export import FORMATS, export_copy


class ImageExportTest(OfflineTestCase):
    def test_profile_order(self):
        self.assertEqual(list(FORMATS), ['JPEG 90 · 4:4:4', 'JPEG 95 · 4:4:4',
            'PNG', 'TIFF', 'AVIF', 'WebP Standard', 'WebP verlustfrei'])

    def test_profiles_copy_and_privacy(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            source = root/'source.png'
            info = PngImagePlugin.PngInfo()
            info.add_text('workflow','sample graph')
            info.add_text('prompt','private prompt')
            Image.new('RGB',(64,48),'turquoise').save(source,pnginfo=info)
            original = source.read_bytes()
            for profile,(suffix,_) in FORMATS.items():
                with self.subTest(profile=profile):
                    dest = root/('copy'+suffix)
                    export_copy(source,dest,profile,lambda:None)
                    with Image.open(dest) as result:
                        self.assertEqual(result.size,(64,48))
                        if profile=='PNG':
                            self.assertEqual(original,dest.read_bytes())
                        else:
                            self.assertTrue(result.info.get('icc_profile'))
                            self.assertNotIn('workflow',result.info)
                            self.assertNotIn('prompt',result.info)
                    self.assertEqual(original,source.read_bytes())
            with self.assertRaises(ValueError):
                export_copy(source, source, 'PNG', lambda:None)
