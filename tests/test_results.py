import json
from pathlib import Path
import tempfile
from offline import OfflineTestCase
from unittest.mock import patch
from PIL import Image, PngImagePlugin
from results import read_base, ResultImageCache, SettingsOnly
from preview import viewport


class PreviewTests(OfflineTestCase):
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

class ResultCacheTests(OfflineTestCase):
    def test_return_to_variant_and_replace_or_remove_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = [Path(tmp) / name for name in ('a.png', 'b.png')]
            Image.new('RGB', (32, 24), 'red').save(a)
            Image.new('RGB', (32, 24), 'blue').save(b)
            cache = ResultImageCache()
            with patch('results.Image.open', wraps=Image.open) as decode:
                first, second = cache.read(a), cache.read(b)
                self.assertIs(cache.read(a), first)
                self.assertIs(cache.read(b), second)
                self.assertEqual(decode.call_count, 2)
                b.replace(a)
                self.assertEqual(cache.read(a).getpixel((0, 0)), (0, 0, 255))
                self.assertEqual(decode.call_count, 3)
                with self.assertRaises(FileNotFoundError):
                    cache.read(b)

    def test_budget_evicts_least_recently_viewed_and_skips_oversize(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp) / f'{i}.png' for i in range(4)]
            for path in paths[:3]:
                Image.new('RGB', (8, 8)).save(path)
            Image.new('RGB', (16, 16)).save(paths[3])
            cache = ResultImageCache(max_bytes=2 * 8 * 8 * 4)
            first, second = cache.read(paths[0]), cache.read(paths[1])
            self.assertIs(cache.read(paths[0]), first)
            cache.read(paths[2])
            self.assertIs(cache.read(paths[0]), first)
            self.assertIsNot(cache.read(paths[1]), second)
            self.assertIsNot(cache.read(paths[3]), cache.read(paths[3]))
            cache.clear()
            self.assertFalse(cache.entries)
