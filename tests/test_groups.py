"""Existing Dreamhild groups round-trip through the normal PNG reader and naming code."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image, PngImagePlugin

from dreamhild_workflows import (base_graph, CLASSIC, LATENT_TWO_PASS, MODELS, PROCEDURES,
                                 SD15_PIXEL, sizes_for)
from output_names import result_group, save_png
from results import read_group, SettingsOnly
from storage import CAT


def make_base(folder, key='dream', seed=11):
    w,h = sizes_for(key)[0]
    recipe = dict(model=key, width=w, height=h, positive='a blue glass apple',
                  negative='', seed=seed)
    filename = Path(CAT[key][0]['path']).name
    graph = base_graph(recipe, dict(checkpoint=filename, z_model=filename, z_text='t',
                                     z_vae='v', flux_model=filename, flux_text='t', flux_vae='v'))
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text('prompt', json.dumps(graph))
    source = folder/'temporary.png'
    Image.new('RGB',(w,h),'blue').save(source, pnginfo=metadata)
    return save_png(source,folder,recipe,(w,h))


def make_variant(base, **options):
    source = base.parent/'temporary.png'
    Image.new('RGB',(128,96),'red').save(source)
    return save_png(source,base.parent,dict(source=base.name,**options),(128,96))


class ResultGroups(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def test_select_base_or_any_member_and_ignore_other_jobs(self):
        a = make_base(self.folder,'z')
        b = make_base(self.folder,'z',seed=11)
        make_variant(b,method=PROCEDURES[1],upscaler='ultra')
        files = [a, make_variant(a,method=PROCEDURES[1],upscaler='seedvr7'),
                 make_variant(a,method=PROCEDURES[1],upscaler='kandinsky')]
        for index, path in enumerate(files):
            group = read_group(path)
            self.assertEqual(group.selected,index)
            self.assertEqual(group.base[0],a)
            self.assertEqual([x[0][0] for x in group.variants],files[1:])
            self.assertEqual(group.base[1]['positive'],'a blue glass apple')
            self.assertEqual(group.base[1]['seed'],11)
            self.assertEqual(group.image.getpixel((0,0)),(0,0,255))
            self.assertEqual(group.selected_image is None,index==0)
            if index:
                self.assertEqual(group.selected_image.getpixel((0,0)),(255,0,0))

    def test_numeric_order_gaps_invalid_files_and_older_label(self):
        base = make_base(self.folder)
        prefix = result_group(base)
        bad = self.folder/(prefix+'_01_Lanczos_10x10.png')
        bad.write_bytes(b'bad PNG')
        for n in (100,12,2):
            Image.new('RGB',(10,10)).save(self.folder/f'{prefix}_{n:02d}_Old-Model_10x10.png')
        Image.new('RGB',(20,10)).save(self.folder/f'{prefix}_05_Lanczos_10x10.png')
        group = read_group(base)
        self.assertEqual([v[1]['file_number'] for v,_ in group.variants],[2,12,100])
        self.assertEqual(group.variants[0][0][1]['saved_label'],'Old-Model')
        with self.assertRaises(OSError):
            read_group(bad)

    def test_lut_with_copied_base_metadata_never_replaces_the_original(self):
        base = make_base(self.folder)
        lut = save_png(base,self.folder,dict(source=base.name,method='lut',
                       lut={'id':'portra160nc','strength':60}),sizes_for('dream')[0])
        group = read_group(lut)
        self.assertEqual(group.base[0],base)
        self.assertEqual(group.selected,1)
        self.assertEqual(group.variants[0][0][1]['lut'],{'id':'portra160nc','strength':60})
        base.unlink()
        with self.assertRaises(SettingsOnly):
            read_group(lut)

    def test_reopened_refinements_and_separate_upscalers(self):
        for model,method,up,final in [('illsemi',LATENT_TWO_PASS,'ultra',None),
                                      ('dream',CLASSIC,None,'seedvr'),
                                      ('dream',SD15_PIXEL,'remacri','seedvr7'),
                                      ('real',PROCEDURES[2],'clear',None)]:
            base = make_base(self.folder,model)
            variant = make_variant(base,method=method,upscaler=up,final_upscaler=final)
            saved = read_group(variant).variants[0][0][1]
            self.assertEqual((saved['method'],saved.get('upscaler'),saved.get('final_upscaler')),
                             (method,up,final))

    def test_literal_imported_stem(self):
        base = make_base(self.folder).rename(self.folder/'Nacht [2].Blau.png')
        variant = make_variant(base,method=PROCEDURES[1],upscaler='seedvr')
        self.assertEqual(read_group(variant).base[0],base)
        self.assertEqual(read_group(base).variants[0][0][0],variant)
