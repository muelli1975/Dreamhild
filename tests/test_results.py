import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image, PngImagePlugin
from results import read_base
from preview import viewport


class PreviewTests(unittest.TestCase):
    def test_compare_pixels_and_pan(self):
        box,size = viewport((3157,2160),(800,600),True,(1,1))
        self.assertEqual(box,(2357,1560,3157,2160))
        self.assertEqual(size,(800,600))
        box,size = viewport((1216,832),(800,600),False,(0,0))
        self.assertEqual(size,(800,547))
        self.assertEqual(tuple(round(x) for x in box),(0,0,1216,832))

    def test_reopen_old_base_and_reject_variant(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'base.png'
            recipe = dict(width=1216,height=832,seed=0,model='pony',subject='Porträt',positive='p',negative='n')
            image = Image.new('RGB',(1216,832))
            info = PngImagePlugin.PngInfo()
            info.add_text('dreamhild',json.dumps(recipe))
            image.save(path,pnginfo=info)
            read,pixels = read_base(path)
            self.assertEqual((read,pixels.size),(recipe,image.size))
            info.add_text('dreamhild',json.dumps(dict(recipe,source='base.png')))
            image.save(path,pnginfo=info)
            with self.assertRaisesRegex(ValueError,'Grundbild'):
                read_base(path)
