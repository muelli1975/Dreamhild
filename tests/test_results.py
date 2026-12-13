import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image, PngImagePlugin
from results import read_base, SettingsOnly
from preview import viewport


class PreviewTests(unittest.TestCase):
    def test_small_images_fit_at_native_size_but_allow_manual_zoom(self):
        for zoom,expected in [(1,(160,96)),(2,(320,192))]:
            box,size=viewport((160,96),(800,600),False,(.5,.5),zoom)
            self.assertEqual(box,(0,0,160,96))
            self.assertEqual(size,expected)

    def test_compare_pixels_and_pan(self):
        box,size = viewport((3157,2160),(800,600),True,(1,1))
        self.assertEqual(box,(2357,1560,3157,2160))
        self.assertEqual(size,(800,600))
        box,size = viewport((1216,832),(800,600),False,(0,0))
        self.assertEqual(size,(800,547))
        self.assertEqual(tuple(round(x) for x in box),(0,0,1216,832))

    def test_does_not_infer_a_base_from_an_unrelated_png_field(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'sample.png'
            info=PngImagePlugin.PngInfo()
            info.add_text('dreamhild',json.dumps(dict(width=1216,height=832,seed=0,model='pony',
                                                       subject='sky',positive='sky',negative='')))
            Image.new('RGB',(1216,832)).save(path,pnginfo=info)
            with self.assertRaises(SettingsOnly) as result:
                read_base(path)
            self.assertEqual(result.exception.values,{})
