"""Existing Dreamhild groups round-trip through the normal PNG reader and naming code."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from offline import OfflineTestCase
from unittest.mock import patch

from PIL import Image, PngImagePlugin

from dreamhild_workflows import (base_graph, SIGNATURE, LATENT_TWO_PASS, MODELS, PROCEDURES,
                                 SD15_LATENT, SD15_PIXEL, sizes_for)
from output_names import result_group, save_png
from results import open_image, read_base, read_group, SettingsOnly
from storage import CAT


def make_base(folder, key='dream', seed=11, filename=None):
    w,h = sizes_for(key)[0]
    recipe = dict(model=key, width=w, height=h, positive='a blue glass apple',
                  negative='', seed=seed)
    filename = filename or Path(CAT[key][0]['path']).name
    graph = base_graph(recipe, dict(checkpoint=filename, z_model=filename, z_text='t',
                                     z_vae='v', flux_model=filename, flux_clip='clip', flux_text='t', flux_vae='v'))
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text('prompt', json.dumps(graph))
    source = folder/'temporary.png'
    Image.new('RGB',(w,h),'blue').save(source, pnginfo=metadata)
    return save_png(source,folder,recipe,(w,h))


def make_variant(base, **options):
    source = base.parent/'temporary.png'
    Image.new('RGB',(128,96),'red').save(source)
    return save_png(source,base.parent,dict(source=base.name,**options),(128,96))


class ResultGroups(OfflineTestCase):
    def setUp(self):
        super().setUp()
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def test_single_png_decodes_once_and_preserves_orientation(self):
        path = self.folder/'external.png'
        orientation = Image.Exif()
        orientation[274] = 6
        image = Image.new('RGB', (32, 16))
        image.putpixel((0, 0), (255, 0, 0))
        image.save(path, exif=orientation)
        decodes = []
        load = PngImagePlugin.PngImageFile.load

        def count_load(source, *args, **kwargs):
            if source.tile:
                decodes.append(source.size)
            return load(source, *args, **kwargs)

        with patch.object(PngImagePlugin.PngImageFile, 'load', count_load):
            result = open_image(path)
        self.assertEqual(decodes, [(32, 16)])
        self.assertEqual(result.image.size, (16, 32))
        self.assertEqual(result.image.getpixel((15, 0)), (255, 0, 0))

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

    def test_retired_z_image_bf16_is_not_mapped_to_fp8(self):
        path = make_base(self.folder, 'z', filename='z_image_turbo_bf16.safetensors')
        with self.assertRaises(SettingsOnly) as exc:
            read_group(path)
        self.assertEqual(exc.exception.values['positive'], 'a blue glass apple')
        self.assertEqual(exc.exception.values['seed'], 11)

    def test_signature_and_ultimate_names_are_distinct(self):
        from results import saved_variant
        from dreamhild_workflows import METHOD_NAMES, ULTIMATE
        self.assertNotIn('Hires Fix · Ultimate', METHOD_NAMES)
        base = {'model': 'dream'}
        for label, method in [('Signature', SIGNATURE), ('UltimateSDUpscale', ULTIMATE), ('Ultimate', 'view')]:
            self.assertEqual(saved_variant(base, 1, label)['method'], method)

    def test_numeric_order_gaps_invalid_files_and_unknown_label(self):
        base = make_base(self.folder)
        prefix = result_group(base)
        bad = self.folder/(prefix+'_01_Lanczos_10x10.png')
        bad.write_bytes(b'bad PNG')
        for n in (100,12,2):
            Image.new('RGB',(10,10)).save(self.folder/f'{prefix}_{n:02d}_Old-Model_10x10.png')
        Image.new('RGB',(20,10)).save(self.folder/f'{prefix}_05_Lanczos_10x10.png')
        group = read_group(base)
        self.assertEqual([v[1]['file_number'] for v,_ in group.variants],[2,12,100])
        self.assertEqual(group.variants[0][0][1], dict(method='view', file_number=2, saved_label='Old-Model'))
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
        group = read_group(lut)
        self.assertIsNone(group.base)
        self.assertIsNone(group.image)
        self.assertEqual(group.selected,0)
        self.assertEqual(group.selected_image.size,sizes_for('dream')[0])

    def test_reopened_refinements_and_separate_upscalers(self):
        for model,method,up,final in [('illsemi',LATENT_TWO_PASS,None,'ultra'),
                                      ('dream',SIGNATURE,None,'seedvr'),
                                      ('dream',SD15_PIXEL,'remacri','seedvr7'),
                                      ('real',PROCEDURES[2],'clear',None)]:
            base = make_base(self.folder,model)
            variant = make_variant(base,method=method,upscaler=up,final_upscaler=final)
            saved = read_group(variant).variants[0][0][1]
            self.assertEqual((saved['method'],saved.get('upscaler'),saved.get('final_upscaler')),
                             (method,up,final))

    def test_sd15_hires_with_foot_refinement_reopens_with_correct_method(self):
        base = make_base(self.folder, 'dream')
        source = self.folder/'render.png'
        for detail in (False, True):
            for method, node in ((SD15_LATENT, 'LatentUpscaleBy'), (SD15_PIXEL, 'ImageScale')):
                with self.subTest(detail=detail, method=method):
                    meta = PngImagePlugin.PngInfo()
                    meta.add_text('prompt', json.dumps({'15': {'class_type': node}}))
                    Image.new('RGB', (16, 12)).save(source, pnginfo=meta)
                    role = 'final_upscaler' if method == SD15_LATENT else 'upscaler'
                    recipe = dict(source=base.name, method=method, detail=detail, feet=True, **{role: 'ultra'})
                    path = save_png(source, self.folder, recipe, (16, 12))
                    group = read_group(path)
                    saved = group.variants[group.selected - 1][0][1]
                    self.assertEqual(saved['method'], method)
                    self.assertEqual(saved[role], 'ultra')
                    self.assertTrue(saved['feet'])
                    self.assertEqual(saved.get('detail', False), detail)
                    self.assertEqual(path.read_bytes(), source.read_bytes())

    def test_literal_imported_stem(self):
        base = make_base(self.folder).rename(self.folder/'Nacht [2].Blau.png')
        variant = make_variant(base,method=PROCEDURES[1],upscaler='seedvr')
        self.assertEqual(read_group(variant).base[0],base)
        self.assertEqual(read_group(base).variants[0][0][0],variant)

    def test_all_upscalers_and_methods_with_and_without_base(self):
        from collections import defaultdict
        from dreamhild_workflows import (UPSCALERS, LATENT, LATENT_METHODS, SD15_LATENT, TURBO, output_graph)
        from seeds import png_values
        for key,methods in [('real',[PROCEDURES[2],LATENT,LATENT_TWO_PASS,TURBO]),
                            ('dream',[SD15_PIXEL,SD15_LATENT,SIGNATURE])]:
            base=make_base(self.folder,key)
            recipe=read_base(base)[0]
            files=defaultdict(lambda:'test.pth',checkpoint=Path(CAT[key][0]['path']).name,
                              seed_model='seedvr2_3b.safetensors',seed_model7='seedvr2_7b.safetensors')
            cases=[(m,None if m==SIGNATURE else 'ultra') for m in methods]
            if key=='real':
                cases.extend((PROCEDURES[1],up) for up in UPSCALERS)
            variants=[]
            for method,up in cases:
                graph=output_graph(recipe,base.name,files,up,2160,method!=PROCEDURES[1],method=method)
                meta=PngImagePlugin.PngInfo()
                data=json.dumps(graph)
                meta.add_text('prompt',data)
                if up in ('seedvr','seedvr7'):
                    self.assertEqual(png_values({'prompt':data}),{'seed':11})
                source=self.folder/'render.png'
                Image.new('RGB',(16,12),'orange').save(source,pnginfo=meta)
                role = 'final_upscaler' if method in LATENT_METHODS else 'upscaler'
                variants.append(save_png(source,self.folder,dict(source=base.name,method=method,**{role:up}),(16,12)))
            for missing in (False,True):
                if missing:
                    base.unlink()
                for index,path in enumerate(variants):
                    with self.subTest(path=path,missing=missing):
                        group=read_group(path)
                        self.assertEqual(group.base is None,missing)
                        self.assertEqual(group.selected,index+int(not missing))
                        self.assertEqual([v[0] for v,_ in group.variants],variants)
                        self.assertEqual(group.selected_image.size,(16,12))
                        if not missing:
                            self.assertEqual(group.variants[index][0][1]['method'],cases[index][0])

    def test_numbering_alone_links_mixed_versions_and_missing_base(self):
        base=make_base(self.folder)
        group=result_group(base)
        first=make_variant(base,method=PROCEDURES[1],upscaler='seedvr')
        second=make_variant(base,method=PROCEDURES[1],upscaler='kandinsky')
        # A foreign or obsolete workflow field must never override the file number.
        info=PngImagePlugin.PngInfo()
        info.add_text('workflow',json.dumps({'extra':{'dreamhild':{'id':'a'*32,'role':'base'}}}))
        Image.new('RGB',(128,96)).save(second,pnginfo=info)
        for i,path in enumerate((base,first,second)):
            result=read_group(path)
            self.assertEqual(result.selected,i)
            self.assertEqual(result.base[0],base)
            self.assertEqual([x[0][0] for x in result.variants],[first,second])
        renamed=base.rename(self.folder/'Mein Foto.png')
        self.assertFalse(read_group(renamed).variants)
        for i,path in enumerate((first,second)):
            result=read_group(path)
            self.assertIsNone(result.base)
            self.assertEqual(result.selected,i)
            self.assertEqual(len(result.variants),2)
        renamed.rename(base)
        duplicate=self.folder/f'{group}_00_Base-DMD2_768x512.png'
        duplicate.write_bytes(base.read_bytes())
        self.assertIsNone(read_group(second).base)
        duplicate.unlink()
        self.assertEqual(read_group(second).base[0],base)

    def test_unusable_base_keeps_numbered_variants_viewable(self):
        base=make_base(self.folder)
        variant=make_variant(base,method=PROCEDURES[1],upscaler='kandinsky')
        base.write_bytes(b'broken')
        self.assertIsNone(read_group(variant).base)
        with self.assertRaises(OSError):
            read_group(base)
