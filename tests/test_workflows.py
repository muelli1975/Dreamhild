import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import storage
from dreamhild_workflows import ULTIMATE, base_graph, output_graph, target_size

RECIPE = dict(model='pony', seed=0, positive='watchmaker', negative='watermark', width=1216, height=832)
FILES = dict(checkpoint='Pony.safetensors',ultra='4x-UltraSharp.pth',seed_model='seed.safetensors',seed_vae='vae.safetensors')

class Workflows(unittest.TestCase):
    def assert_connected(self,g):
        visited=set()
        def visit(k):
            if k in visited:return
            visited.add(k)
            for x in g[k]['inputs'].values():
                if isinstance(x,list):visit(x[0])
        visit('99')
        self.assertEqual(set(g),visited)

    def test_z_image_base_and_regular_upscale(self):
        from dreamhild_workflows import Z_SIZES, Z_MODELS, PROCEDURES, methods_for
        for model in Z_MODELS:
            files = dict(z_model='model', z_text='text', z_vae='vae')
            base = base_graph(dict(RECIPE,model=model), files)
            self.assertEqual(base['10']['inputs']['shift'], {'z':3.0, 'zanime':3.5}[model])
            self.assertEqual(base['6']['inputs']['model'], ['10',0])
            self.assertEqual(methods_for(model), (*PROCEDURES[:2], ULTIMATE))
            for w,h in Z_SIZES:
                recipe = dict(RECIPE,model=model,width=w,height=h)
                for up,expected in [('esrplus','2x'),('ultra',FILES['ultra'])]:
                    graph = output_graph(recipe,'saved.png',dict(FILES,esrplus2='2x',esrplus4='4x'),
                                         up,2*h,False,method=PROCEDURES[1])
                    self.assert_connected(graph)
                    self.assertEqual(graph['20']['inputs']['model_name'],expected)
                    self.assertEqual(graph['21']['inputs']['image'],['8',0])
                    self.assertEqual(graph['50']['inputs']['width'],2*w)
                    self.assertFalse(any(n['class_type']=='KSampler' for n in graph.values()))

    def test_ultimate_all_checkpoints_and_output_sizes(self):
        from app import App
        from dreamhild_workflows import DISTILLED, MODELS, SD15, sizes_for
        from output_names import variant_label
        from results import saved_variant
        from unittest.mock import Mock
        steps = {'z': 9, 'zanime': 8, 'schnell': 4, 'flux': 4,
                 'flux3': 16, 'qwen2512': 8, 'anima': 8}
        self.assertEqual(set(steps), set(DISTILLED))
        from contextlib import nullcontext
        store = Mock()
        store.queue_missing.return_value = nullcontext()
        store.ensure.side_effect = lambda key: [Path(s['path']) for s in storage.CAT[key]]
        for key in MODELS:
            w, h = sizes_for(key)[0]
            recipe = dict(RECIPE, model=key, width=w, height=h, method=ULTIMATE, seed=193)
            files = {role: path.name for role, path in App.prepare(
                None, store, ['dream_checkpoint' if key == 'dream' else key, 'ultra', 'clear']).items()}
            base = base_graph(recipe, files)
            for factor, final in ((1, 'lanczos'), (2, None), (3, 'clear')):
                for fresh in (True, False):
                    with self.subTest(model=key, factor=factor, fresh=fresh):
                        graph = output_graph(recipe, 'saved.png', files, 'ultra', h * factor,
                                             True, method=ULTIMATE, fresh=fresh, final_upscaler=final)
                        self.assert_connected(graph)
                        params = graph['47']['inputs']
                        tile = 512 if key in SD15 else 1024
                        self.assertEqual((params['tile_width'], params['tile_height']), (tile, tile))
                        self.assertEqual((params['mode_type'], params['tile_padding'], params['mask_blur'],
                                          params['seam_fix_mode']), ('Chess', 32, 8, 'None'))
                        if key in ('z', 'zanime'):
                            self.assertEqual(graph['2']['inputs']['type'], 'lumina2')
                            self.assertEqual(graph['2']['inputs']['clip_name'], 'qwen_3_4b.safetensors')
                            self.assertEqual(graph['3']['inputs']['clip'], ['2', 0])
                            self.assertEqual(params['positive'], ['3', 0])
                            self.assertEqual(graph['11']['inputs']['vae_name'], 'ae.safetensors')
                            self.assertEqual(params['vae'], ['11', 0])
                        self.assertEqual(params['upscale_by'], 2)
                        self.assertEqual(params['seed'], recipe['seed'])
                        self.assertEqual(params['vae'], base['7']['inputs']['vae'])
                        self.assertEqual(graph[params['image'][0]]['inputs']['image'], 'saved.png')
                        self.assertEqual(graph[params['upscale_model'][0]]['inputs']['model_name'], files['ultra'])
                        if key == 'flux':
                            self.assertEqual(graph['47']['class_type'], 'UltimateSDUpscaleGuider')
                            self.assertEqual(graph['13'], base['13'])
                            self.assertEqual(graph['14'], base['14'])
                            self.assertEqual(graph['15']['class_type'], 'Flux2Scheduler')
                            self.assertEqual(graph['15']['inputs']['steps'], 16)
                            self.assertEqual(graph['16']['inputs']['step'], 12)
                            self.assertEqual(params['sigmas'], ['16', 1])
                        else:
                            self.assertEqual(params['steps'], steps.get(key, 20))
                            self.assertEqual(params['denoise'], .25)
                            for field in ('model', 'positive', 'negative', 'sampler_name', 'scheduler', 'cfg'):
                                self.assertEqual(params[field], base['6']['inputs'][field])
                        if factor == 2:
                            self.assertEqual(graph['99']['inputs']['images'], ['47', 0])
                        else:
                            resize = graph['54']['inputs']
                            self.assertEqual((resize['width'], resize['height']), (w*factor, h*factor))
                            self.assertEqual(resize['image'], ['47' if factor == 1 else '56', 0])
                        label = variant_label(dict(recipe, upscaler='ultra', final_upscaler=final))
                        reopened = saved_variant({'model': key}, 1, label)
                        self.assertEqual((reopened['method'], reopened.get('final_upscaler')), (ULTIMATE, final))

    def test_base_model_presets(self):
        for model in ('pony','illsemi'):
            g=base_graph(dict(RECIPE,model=model),FILES['checkpoint'])
            self.assert_connected(g)
            self.assertEqual(g['6']['inputs']['seed'],0)
            self.assertEqual(g['6']['inputs']['steps'],30)
            self.assertEqual('2' in g,model=='pony')
            self.assertNotIn('LoraLoader',str(g))

    def test_new_checkpoints_share_sdxl_refinement_and_dmd2(self):
        from dreamhild_workflows import LATENT, TURBO, PROCEDURES, sizes_for
        from preload_models import IMAGE_GROUPS
        from results import checkpoint_key
        groups = dict(IMAGE_GROUPS)
        for key, group, sampler, scheduler, cfg in (
                ('ill', 'Illustrious', 'dpmpp_2m_sde', 'exponential', 5),
                ('pony', 'Pony', 'dpmpp_2m_sde', 'karras', 5),

                ('perfect', 'Illustrious', 'euler_ancestral', 'normal', 6),
                ('illsemi', 'Illustrious', 'dpmpp_sde', 'karras', 5),
                ('cyberxl', 'SDXL', 'dpmpp_2m_sde', 'karras', 4.5),
                ('ponysemi', 'Pony', 'euler_ancestral', 'normal', 7),
                ('ponyultra', 'Pony', 'dpmpp_2m_sde', 'karras', 6.5),
                ('dreamxl', 'SDXL', 'dpmpp_2s_ancestral', 'normal', 8),
                ('alb', 'SDXL', 'dpmpp_2m_sde_heun', 'exponential', 7),
                ('art', 'SDXL', 'dpmpp_2m_sde_heun', 'exponential', 5)):
            with self.subTest(key=key):
                self.assertIn(key, groups[group])
                self.assertEqual(sizes_for(key)[0], (1216, 832))
                spec, = storage.CAT[key]
                self.assertEqual(checkpoint_key(Path(spec['path']).name), key)
                self.assertRegex(spec['url'], r'^https://huggingface\.co/.+/resolve/[0-9a-f]{40}/')
                self.assertEqual(len(bytes.fromhex(spec['sha256'])), 32)
                files = dict(FILES, checkpoint=Path(spec['path']).name, dmd='dmd2.safetensors')
                recipe = dict(RECIPE, model=key)
                def settings(node):
                    return tuple(node['inputs'][k] for k in ('steps','cfg','sampler_name','scheduler','denoise'))
                steps = {'alb':40, 'ponysemi':24, 'art':28}.get(key,30)
                base = base_graph(recipe,files)
                self.assertEqual(settings(base['6']), (steps,cfg,sampler,scheduler,1))
                self.assertEqual('2' in base, group=='Pony')
                for method, node, strength in ((LATENT,'16',.6),(PROCEDURES[2],'52',.30)):
                    graph = output_graph(recipe,'saved.png',files,'ultra',2160,True,method=method)
                    self.assertEqual(settings(graph[node]), (15,cfg,sampler,scheduler,strength))
                graph = output_graph(dict(recipe,base_pass='dmd'),'saved.png',files,'ultra',
                                     1248,True,method=TURBO,fresh=True)
                self.assertEqual(settings(graph['6']), (8,1.5,'euler_ancestral','beta',1))
                self.assertEqual(settings(graph['16']), (4,1.5,'euler_ancestral','beta',.6))
                self.assertEqual(graph['15']['inputs']['scale_by'],1.5)
                self.assertEqual(graph['10']['inputs']['strength_model'],.5)

    def test_flux_base_sizes(self):
        from dreamhild_workflows import sizes_for
        sizes = sizes_for('flux')
        self.assertEqual(sizes[0], (1536, 1024))
        self.assertIn((1024, 1536), sizes)
        files = dict(flux_model='flux', flux_text='qwen', flux_vae='vae')
        for width, height in sizes:
            with self.subTest(width=width, height=height):
                graph = base_graph(dict(RECIPE, model='flux', width=width, height=height), files)
                for kind in ('EmptyFlux2LatentImage', 'Flux2Scheduler'):
                    inputs = next(n['inputs'] for n in graph.values() if n['class_type']==kind)
                    self.assertEqual((inputs['width'], inputs['height']), (width, height))

    def test_two_pass_latent_routes_and_samplers(self):
        from dreamhild_workflows import (BASE, LATENT_TWO_PASS, MODELS, SDXL_MODELS, ILLUSTRIOUS_MODELS,
                                         PONY_MODELS, SIZES, WORK_SIZE, methods_for, selected_height, uses_upscaler)
        for key in MODELS:
            recipe = dict(RECIPE, model=key, seed=274)
            if key not in (*SDXL_MODELS, *ILLUSTRIOUS_MODELS, *PONY_MODELS):
                self.assertNotIn(LATENT_TWO_PASS, methods_for(key))
                with self.assertRaises(ValueError):
                    output_graph(recipe,'saved.png',FILES,'ultra',2160,True,method=LATENT_TWO_PASS)
                continue
            self.assertIn(LATENT_TWO_PASS, methods_for(key))
            for fresh in (True, False):
                for w,h in SIZES:
                    recipe.update(width=w, height=h)
                    target = selected_height(LATENT_TWO_PASS, WORK_SIZE, w, h)
                    self.assertEqual(target, 2*h)
                    self.assertFalse(uses_upscaler(LATENT_TWO_PASS,w,h,target))
                    graph = output_graph(recipe,'saved.png',FILES,'ultra',target,True,
                                         method=LATENT_TWO_PASS,fresh=fresh)
                    self.assert_connected(graph)
                    self.assertEqual('8' in graph,not fresh)
                    self.assertEqual('14' in graph,not fresh)
                    self.assertEqual('6' in graph,fresh)
                    self.assertEqual(graph['15']['inputs']['samples'],['6' if fresh else '14',0])
                    self.assertEqual(graph['18']['inputs']['samples'],['16',0])
                    self.assertEqual(graph['17']['inputs']['samples'],['19',0])
                    self.assertEqual(graph['99']['inputs']['images'],['17',0])
                    self.assertEqual(sum(n['class_type']=='VAEDecode' for n in graph.values()),1)
                    self.assertNotIn('20',graph)
                    for zoom,sampler,factor,strength in [('15','16',1.5,.55),('18','19',2,.45)]:
                        self.assertEqual(graph[zoom]['class_type'],'LatentUpscale')
                        scale=graph[zoom]['inputs']
                        self.assertEqual((scale['width'],scale['height'],scale['upscale_method']),
                                         (int(w*factor),int(h*factor),'nearest-exact'))
                        values=graph[sampler]['inputs']
                        self.assertEqual(values['latent_image'],[zoom,0])
                        self.assertEqual((values['seed'], values['steps'], values['denoise']),(274,15,strength))
                        self.assertEqual((values['cfg'],values['sampler_name'],values['scheduler']),BASE[key][1:4])

    def test_cyberillustrious_11_and_two_pass_output(self):
        from dreamhild_workflows import LATENT_TWO_PASS, MODELS, uses_upscaler
        spec, = storage.CAT['illsemi']
        self.assertTrue(MODELS['illsemi'].endswith('V1.1'))
        self.assertEqual(Path(spec['path']).name, 'CyberIllustrious_Semi-Real_V1.1.safetensors')
        self.assertEqual(spec['sha256'],'850275de7d8f7e2916377c1519d1fb26eb869bfdde6c3c1975b23dd02f7cbdb2')
        for up in ('ultra','seedvr','vosr','lanczos'):
            for target in (1080,2160):
                recipe = dict(RECIPE, model='illsemi')
                graph = output_graph(recipe,'unused.png',FILES,'ultra',target,True,method=LATENT_TWO_PASS,fresh=True,final_upscaler=up)
                self.assert_connected(graph)
                for k in ('6','16','19'):
                    values=graph[k]['inputs']
                    self.assertEqual((values['cfg'],values['sampler_name'],values['scheduler']),(5,'dpmpp_sde','karras'))
                self.assertEqual(graph['50']['inputs']['height'],target)
                self.assertEqual(uses_upscaler(LATENT_TWO_PASS,1216,832,target),target>1664)
                if target==1080 or up=='lanczos':
                    self.assertEqual(graph['50']['inputs']['image'],['17',0])
                elif up=='seedvr':
                    self.assertEqual(graph['40']['inputs']['image'],['17',0])
                    self.assertEqual(graph['50']['inputs']['image'],['48',0])
                else:
                    self.assertEqual(graph['21']['inputs']['image'],['17',0])
                    self.assertEqual(graph['50']['inputs']['image'],['21',0])

    def test_same_input_all_output_graphs(self):
        for up in ('ultra','vosr','seedvr'):
            for refine in (True,False):
                g=output_graph(RECIPE,'one.png',FILES,up,2160,refine)
                self.assert_connected(g)
                self.assertEqual(g['8']['inputs']['image'],'one.png')
                self.assertEqual(g['50']['inputs']['width'],3157)
                self.assertEqual(g['50']['inputs']['height'],2160)
                if up=='seedvr':
                    tiles = dict(tile_size=512, overlap=128, temporal_size=4096, temporal_overlap=8)
                    self.assertEqual(g['44'],dict(class_type='VAEEncodeTiled',inputs=dict(vae=['42',0],pixels=['41',0],**tiles)))
                    self.assertEqual(g['47'],dict(class_type='VAEDecodeTiled',inputs=dict(vae=['42',0],samples=['46',0],**tiles)))
                if refine:
                    self.assertEqual(g['51'],dict(class_type='VAEEncode',inputs=dict(vae=['1',2],pixels=['50',0])))
                    self.assertEqual(g['53'],dict(class_type='VAEDecode',inputs=dict(vae=['1',2],samples=['52',0])))
                    self.assertEqual(g['52']['inputs']['steps'],15)
                    self.assertEqual(g['52']['inputs']['denoise'],0.30)
                else:self.assertNotIn('CheckpointLoaderSimple',str(g))
        self.assertEqual(target_size(832,1216,2160),(1478,2160))
        self.assertEqual(target_size(1216,832,0),(1216,832))

    def test_sdxl_upscaler_hires_tiles_vae_at_working_size(self):
        from dreamhild_workflows import PROCEDURES, SDXL_MODELS
        tiles = dict(tile_size=512, overlap=64, temporal_size=64, temporal_overlap=8)
        for key in SDXL_MODELS:
            for output_upscaler in ('ultra', 'seedvr'):
                with self.subTest(key=key, output_upscaler=output_upscaler):
                    graph = output_graph(dict(RECIPE, model=key), 'base.png', FILES, 'ultra', 4320, True,
                                         method=PROCEDURES[2], final_upscaler=output_upscaler)
                    self.assert_connected(graph)
                    self.assertEqual(graph['50']['inputs']['height'], 2160)
                    self.assertEqual(graph['51'], dict(class_type='VAEEncodeTiled',
                                     inputs=dict(pixels=['50', 0], vae=['1', 2], **tiles)))
                    self.assertEqual(graph['53'], dict(class_type='VAEDecodeTiled',
                                     inputs=dict(samples=['52', 0], vae=['1', 2], **tiles)))
                    self.assertEqual(graph['52']['class_type'], 'KSampler')
                    self.assertEqual(graph['54']['inputs']['height'], 4320)
                    if output_upscaler == 'seedvr':
                        self.assertEqual(graph['64']['class_type'], 'VAEEncodeTiled')
                    else:
                        self.assertEqual(graph['56']['class_type'], 'ImageUpscaleWithModel')

    def test_seedvr_tiles_both_stages_in_both_orientations(self):
        from dreamhild_workflows import PROCEDURES
        for size in ((3840, 2160), (2160, 3840), (7680, 4320), (4320, 7680)):
            with self.subTest(size=size):
                graph = output_graph(RECIPE, 'source.png', FILES, 'seedvr', size[1], False,
                                     method=PROCEDURES[1], upscale_target=size)
                self.assertEqual(graph['44']['class_type'], 'VAEEncodeTiled')
                self.assertEqual(graph['47']['class_type'], 'VAEDecodeTiled')

    def test_model_graphs_and_turbo(self):
        from dreamhild_workflows import MODELS, TURBO, LATENT, methods_for, BASE, Z_MODELS, sizes_for
        files=dict(FILES,flux_clip='clip',flux_text='qwen',flux_vae='vae',flux_model='flux',z_text='qwen',z_vae='ae',z_model='z',dmd='dmd',modern_model='m',modern_text='t',modern_vae='v',modern_enhancer='e',modern_lora='l')
        for key in MODELS:
            recipe=dict(RECIPE,model=key)
            graph=base_graph(recipe,files)
            self.assert_connected(graph)
            if key=='flux':
                self.assertEqual(graph['15']['inputs']['steps'],4)
                self.assertEqual(graph['13']['inputs']['cfg'],1.0)
            elif key == 'schnell':
                self.assertEqual(graph['1'], dict(class_type='UNETLoader', inputs=dict(unet_name='flux', weight_dtype='default')))
                self.assertEqual(sizes_for(key)[0], (1536, 1024))
                params = graph['6']['inputs']
                self.assertEqual((params['steps'],params['cfg'],params['sampler_name'],params['scheduler'],params['denoise']),
                                 (4,1,'euler','simple',1))
            elif key in ('anima','qwen2512','flux3'):
                self.assertEqual(graph['6']['inputs']['steps'],16 if key=='flux3' else 8)
                self.assertEqual(graph['6']['inputs']['cfg'],1.0)
            else:self.assertEqual(graph['6']['inputs']['steps'],BASE[key][0])
            if key in Z_MODELS:
                for width, height in sizes_for(key):
                    with self.subTest(model=key, size=(width, height)):
                        direct = base_graph(dict(recipe,width=width,height=height),files)
                        self.assertEqual((direct['5']['inputs']['width'],direct['5']['inputs']['height']), (width,height))
                        self.assertEqual(direct['99']['inputs']['images'], ['7',0])
                        self.assertFalse(any(n['class_type']=='ImageCrop' for n in direct.values()))
                        self.assertEqual((width % 16, height % 16),(0,0))
                for width,height in ((1920,1080),(1080,1920)):
                    self.assertNotIn((width,height),sizes_for(key))
                    with self.assertRaises(ValueError):
                        base_graph(dict(recipe,width=width,height=height),files)
            for method in (LATENT,TURBO):
                if method not in methods_for(key):
                    continue
                recipe['base_pass']='dmd' if method==TURBO else 'normal'
                for fresh in (True,False):
                    graph=output_graph(recipe,'base.png',files,'ultra',2160,True,method=method,fresh=fresh)
                    self.assert_connected(graph)
                    self.assertEqual(graph['15']['inputs']['scale_by'],1.5)
                    self.assertEqual('6' in graph,fresh)
                    self.assertEqual(graph['16']['inputs']['steps'],4 if method==TURBO else 15)
                    if method==TURBO:
                        self.assertEqual(graph['10']['inputs']['strength_model'],.5)
                        if fresh:self.assertEqual(graph['6']['inputs']['steps'],8)

    def test_vosr_factor_uses_the_image_sent_to_the_node(self):
        from dreamhild_workflows import LATENT, TURBO, PROCEDURES
        files = dict(FILES, dmd='dmd.safetensors')
        for method in (LATENT, TURBO, PROCEDURES[1]):
            hires = method in (LATENT, TURBO)
            for fresh in (False, True):
                for width,height,target,expected in [(1216,832,2160,2 if hires else 3),
                                                     (1216,832,1080,1 if hires else 2),
                                                     (832,1216,2160,2),
                                                     (1024,1024,1536,1 if hires else 2)]:
                    with self.subTest(method=method,fresh=fresh,size=(width,height),target=target):
                        recipe = dict(RECIPE,width=width,height=height,
                                      base_pass='dmd' if method==TURBO else 'normal')
                        graph = output_graph(recipe,'saved.png',files,'vosr',target,
                                             method!=PROCEDURES[1],method=method,fresh=fresh,final_upscaler='vosr')
                        if expected == 1:
                            self.assertNotIn('21',graph)
                            if target == 1.5 * height:
                                self.assertEqual(graph['99']['inputs']['images'],['17',0])
                                self.assertNotIn('50',graph)
                                continue
                            else:
                                self.assertEqual(graph['50']['inputs']['image'],['17',0])
                        else:
                            vosr = graph['21']['inputs']
                            self.assertEqual(vosr['image'], ['17' if hires else '8',0])
                            self.assertEqual(vosr['upscale'], expected)
                        self.assertEqual((graph['50']['inputs']['width'],graph['50']['inputs']['height']),
                                         target_size(width,height,target))

    def test_sdxl_pixel_hires_refines_at_2160_before_output(self):
        from dreamhild_workflows import PROCEDURES, uses_upscaler
        from output_names import variant_label
        from results import saved_variant
        method = PROCEDURES[2]
        files = dict(FILES, detail_foot='foot.pt')
        for model in ('jug', 'pony', 'illsemi'):
            for width, height in ((1216,832), (832,1216), (1024,1024)):
                recipe = dict(RECIPE, model=model, width=width, height=height, feet=True)
                working = target_size(width,height,2160)
                for target in (1080,1440,2160,4320):
                    with self.subTest(model=model, size=(width,height), output=target):
                        graph = output_graph(recipe,'saved.png',files,'ultra',target,True,
                                             method=method,final_upscaler='vosr')
                        self.assert_connected(graph)
                        before = graph['50']['inputs']
                        self.assertEqual((before['width'],before['height']), working)
                        self.assertTrue(uses_upscaler(method,width,height,target))
                        self.assertEqual(graph['51']['inputs']['pixels'], ['50',0])
                        self.assertEqual(graph['redraw-foot']['inputs']['image'], ['53',0])
                        if target == 4320:
                            node = graph['56']['inputs']
                            self.assertEqual(node['image'], ['redraw-foot',0])
                            self.assertEqual(graph['56']['class_type'], 'VOSR2Upscale')
                        else:
                            self.assertNotIn('56',graph)
                        if target == 2160 and working[0] % 8 == 0:
                            self.assertEqual(graph['99']['inputs']['images'], ['redraw-foot',0])
                        else:
                            end = graph['54']['inputs']
                            self.assertEqual(end['upscale_method'], 'lanczos')
                            self.assertEqual((end['width'],end['height']), target_size(width,height,target))
                            self.assertEqual(end['image'], ['56' if target > 2160 else 'redraw-foot',0])
        variant = dict(RECIPE, method=method, upscaler='ultra', final_upscaler='vosr')
        restored = saved_variant(RECIPE,1,variant_label(variant))
        self.assertEqual([restored[k] for k in ('method','upscaler','final_upscaler')],
                         [method,'ultra','vosr'])

    def test_hires_output_and_selected_upscaler(self):
        from dreamhild_workflows import (LATENT, TURBO, SD15_LATENT, SD15_PIXEL, SIZES,
            SD15_SIZES, WORK_SIZE, selected_height, uses_upscaler)
        for method in (LATENT,TURBO,SD15_LATENT,SD15_PIXEL):
            sd15=method in (SD15_LATENT,SD15_PIXEL)
            for w,h in (SD15_SIZES if sd15 else SIZES):
                recipe=dict(RECIPE,width=w,height=h,model='dream' if sd15 else 'jug')
                work=selected_height(method,WORK_SIZE,w,h)
                self.assertEqual(work,2*h if sd15 else 3*h//2)
                for target in (1080,work,2160):
                    expected=method==SD15_PIXEL or target>work
                    self.assertEqual(uses_upscaler(method,w,h,target),expected)
                    graph=output_graph(recipe,'saved.png',dict(FILES,dmd='dmd'),'ultra',target,True,method=method)
                    self.assertEqual('20' in graph,expected)
                    if target==work:
                        self.assertEqual(graph['99']['inputs']['images'],['53' if method==SD15_PIXEL else '17',0])
                    else:
                        self.assertEqual(graph['54' if method==SD15_PIXEL else '50']['inputs']['height'],target)

    def test_new_sd15_checkpoints_and_hires(self):
        from dreamhild_workflows import (SIGNATURE, SD15_LATENT, SD15_PIXEL, PROCEDURES,
                                         SD15_SIZES, methods_for, sizes_for, LCM_METHODS)
        for key, steps, cfg, sampler in (
                ('rev',30,8.5,'dpmpp_2m'), ('cyber',30,5,'dpmpp_sde')):
            spec, = storage.CAT[key]
            self.assertTrue(spec['path'].endswith('.safetensors'))
            self.assertEqual(len(bytes.fromhex(spec['sha256'])),32)
            files = dict(FILES, checkpoint=Path(spec['path']).name)
            self.assertEqual(sizes_for(key), SD15_SIZES)
            self.assertEqual(methods_for(key), (*PROCEDURES[:2],SD15_LATENT,SD15_PIXEL,*LCM_METHODS,ULTIMATE,SIGNATURE))
            recipe = dict(RECIPE,model=key,width=768,height=512)
            for w,h in SD15_SIZES:
                recipe.update(width=w, height=h)
                g = base_graph(recipe,files)
                self.assert_connected(g)
                self.assertEqual(g['1']['inputs']['ckpt_name'],files['checkpoint'])
                self.assertEqual(g['7']['inputs']['vae'],['1',2])
                self.assertEqual(g['3']['inputs']['clip'], ['2',0] if key=='rev' else ['1',1])
                if key=='rev':
                    self.assertEqual(g['2']['inputs']['stop_at_clip_layer'],-2)
                params = g['6']['inputs']
                self.assertEqual((params['steps'],params['cfg'],params['sampler_name'],params['scheduler']),
                                 (steps,cfg,sampler,'karras'))

    def test_common_sd15_passes(self):
        from dreamhild_workflows import BASE, SD15, SD15_LATENT, SD15_PIXEL, SD15_SIZES
        for key in SD15:
            for w,h in SD15_SIZES:
                recipe = dict(RECIPE,model=key,width=w,height=h)
                for method, fresh, node in [(SD15_LATENT,True,'16'),(SD15_LATENT,False,'16'),(SD15_PIXEL,False,'52')]:
                    graph=output_graph(recipe,'saved.png',FILES,'ultra',2160,True,method=method,fresh=fresh)
                    self.assert_connected(graph)
                    params=graph[node]['inputs']
                    self.assertEqual((params['steps'],params['denoise']), (20, .55) if method==SD15_LATENT else (15, .35))
                    self.assertEqual((params['cfg'],params['sampler_name'],params['scheduler']), BASE[key][1:4])
                    self.assertEqual(graph['20']['inputs']['model_name'], FILES['ultra'])
                    self.assertFalse(any(n['class_type']=='UltimateSDUpscale' for n in graph.values()))
                    if method == SD15_PIXEL:
                        self.assertEqual(graph['54']['inputs']['image'],['56',0])
                        self.assertEqual(graph['56']['inputs']['upscale_model'],['20',0])
                        self.assertEqual(graph['56']['inputs']['image'],['53',0])
                        small=output_graph(recipe,'saved.png',FILES,'ultra',h*2,True,method=method)
                        self.assertNotIn('56',small)
                        size=graph['50']['inputs']
                        self.assertEqual((size['width'],size['height'],size['image']),(w*2,h*2,['21',0]))
                    else:
                        self.assertEqual(graph['15']['inputs']['scale_by'],2)
                        self.assertEqual(graph['21']['inputs']['image'],['17',0])

    def test_original_sd15_chains(self):
        from dreamhild_workflows import SIGNATURE,PROCEDURES,methods_for
        files=dict(FILES,signature_first='original.pth',siax='siax.pth')
        for model,steps,cfg,sampler,strength in [
                ('dream',15,9,'dpmpp_2m_sde',.5), ('photon',10,6,'dpmpp_2m',.45),
                ('rev',36,8.5,'dpmpp_2m',.55),
                ('cyber',12,5,'dpmpp_sde',.30)]:
            recipe=dict(RECIPE,model=model,width=768,height=512)
            self.assertIn(SIGNATURE,methods_for(model))
            g=output_graph(recipe,'saved.png',files,'vosr',2160,True,method=SIGNATURE)
            self.assert_connected(g)
            self.assertEqual((g['41']['inputs']['height'],g['48']['inputs']['height']),(1024,2160))
            self.assertEqual(g['45']['inputs']['model_name'],'original.pth')
            self.assertEqual(g['47']['class_type'],'UltimateSDUpscale')
            tile=g['47']['inputs']
            self.assertEqual((tile['upscale_model'],tile['upscale_by']),
                             (['40',0],1.5))
            self.assertEqual(sum(n['class_type']=='UltimateSDUpscale' for n in g.values()),1)
            self.assertEqual(g['40']['inputs']['model_name'],'siax.pth')
            self.assertEqual(g['50']['inputs']['model_name'],files['ultra'])
            self.assertEqual((g['39']['inputs']['image'],g['42']['inputs']['pixels'],g['47']['inputs']['image'],
                              g['49']['inputs']['image'],g['48']['inputs']['image']),
                             (['8',0],['41',0],['20',0],['47',0],['49',0]))
            fresh=output_graph(recipe,'unused.png',files,None,2160,True,method=SIGNATURE,fresh=True)
            self.assert_connected(fresh)
            self.assertNotIn('8',fresh)
            self.assertEqual(fresh['39']['inputs']['image'],['7',0])
            self.assertEqual(fresh['7']['inputs']['samples'],['6',0])
            for graph in (fresh,g):
                self.assertEqual(graph['3']['inputs']['clip'], ['2',0] if model=='rev' else ['1',1])
                self.assertEqual(graph['10']['inputs']['steps'],steps)
                siax = graph['47']['inputs']
                self.assertEqual((siax['tile_width'], siax['tile_height'], siax['mode_type']), (512, 512, 'Chess'))
                self.assertEqual((siax['steps'], siax['denoise']), (20, .20))
            for params in (tile,g['10']['inputs']):
                self.assertEqual((params['steps'],params['cfg'],params['sampler_name'],params['scheduler'],params['seed']),
                                 (20 if params is tile else steps,cfg,sampler,'karras',recipe['seed']))
            self.assertEqual(g['10']['inputs']['denoise'],strength)
            with self.assertRaises(ValueError):
                output_graph(recipe,'saved.png',files,'vosr',2160,True)

    def test_sd15_aspect_ratios(self):
        from dreamhild_workflows import SIGNATURE, sizes_for
        files=dict(FILES,signature_first='original.pth',siax='siax.pth')
        for model in ('dream','photon','rev','cyber'):
            self.assertEqual(sizes_for(model)[0],(768,512))
            for w,h,output_w in [(768,512,3240),(768,432,3840),(432,768,1215)]:
                self.assertIn((w,h),sizes_for(model))
                recipe=dict(RECIPE,model=model,width=w,height=h)
                base=base_graph(recipe,files)['5']['inputs']
                self.assertEqual((base['width'],base['height']),(w,h))
                for fresh in (True,False):
                    graph=output_graph(recipe,'saved.png',files,None,2160,True,method=SIGNATURE,fresh=fresh)
                    end=graph['48']['inputs']
                    self.assertEqual((end['width'],end['height'],end['crop']),(output_w,2160,'disabled'))

    def test_independent_sd15_upscalers(self):
        from dreamhild_workflows import SIGNATURE, SD15_PIXEL, UPSCALERS
        recipe=dict(RECIPE,model='dream',width=768,height=512)
        files={key:key+'.pth' for key in UPSCALERS}
        files.update(FILES,seed_model7='seed7.safetensors',signature_first=files['nmkd8'],esrplus2='2x',esrplus4='4x')
        for method in (SD15_PIXEL,SIGNATURE):
            for first in (UPSCALERS if method==SD15_PIXEL else [None]):
                for final in UPSCALERS:
                    with self.subTest(method=method,first=first,final=final):
                        g=output_graph(recipe,'saved.png',files,first,2160,True,
                                       method=method,final_upscaler=final)
                        self.assert_connected(g)
                        # No cyclic links, including when both passes use SeedVR2.
                        pending=set(g)
                        while pending:
                            ready={n for n in pending if not any(isinstance(v,list) and v[0] in pending
                                   for v in g[n]['inputs'].values())}
                            self.assertTrue(ready)
                            pending-=ready
                        loaders=[json.dumps(n,sort_keys=True) for n in g.values() if 'Loader' in n['class_type']]
                        self.assertEqual(len(loaders),len(set(loaders)))
                        classic=method==SIGNATURE
                        out=g['48' if classic else '54']['inputs']
                        source=['47' if classic else '53',0]
                        self.assertEqual((out['width'],out['height']),(3240,2160))
                        if final=='lanczos':
                            self.assertEqual(out['image'],source)
                        elif final in ('seedvr','seedvr7'):
                            self.assertEqual(g['60']['inputs']['image'],source)
                            self.assertEqual(out['image'],['68',0])
                        else:
                            op=g[out['image'][0]]['inputs']
                            self.assertEqual(op['image'],source)
                            if final=='kandinsky':
                                self.assertEqual(op['factor'],2 if classic else 4)
                            elif final=='vosr':
                                self.assertEqual(op['upscale'],2 if classic else 3)
                            else:
                                name=files[final] if final!='esrplus' else ('2x' if classic else '4x')
                                self.assertEqual(g[op['upscale_model'][0]]['inputs']['model_name'],name)

    def test_no_final_model_for_smaller_or_equal_sd15_target(self):
        from dreamhild_workflows import SIGNATURE, SD15_PIXEL
        files=dict(checkpoint='a',signature_first='first',siax='second')
        for method,height,target,source in [(SIGNATURE,768,2160,'47'),(SIGNATURE,720,2160,'47'),
                                            (SD15_PIXEL,768,1080,'53'),(SD15_PIXEL,768,1536,'53')]:
            recipe=dict(RECIPE,model='dream',width=512,height=height)
            g=output_graph(recipe,'image.png',files,'lanczos',target,True,method=method,final_upscaler='seedvr')
            self.assert_connected(g)
            self.assertNotIn('SeedVR2',str(g))
            saved=g['99']['inputs']['images'][0]
            if height*(3 if method==SIGNATURE else 2)==target:
                self.assertEqual(saved,source)
            else:
                self.assertEqual(g[saved]['inputs']['image'],[source,0])
                self.assertEqual(g[saved]['inputs']['upscale_method'],'lanczos')

    def test_file_verification_and_reuse(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp, patch.object(storage,'ROOT',Path(tmp)):
            model=Path(tmp)/'models'/'checkpoints'/'Pony.safetensors'
            model.parent.mkdir(parents=True)
            model.write_bytes(b'correct')
            spec=dict(path='models/checkpoints/Pony.safetensors',size=7,
                      sha256=hashlib.sha256(b'correct').hexdigest())
            store=storage.Store(lambda _:None,threading.Event())
            with patch.dict(storage.CAT,test=[spec]):
                self.assertEqual(store.ensure('test'),[model])
                model.write_bytes(b'WRONG!!')
                with self.assertRaises(ValueError):store.ensure('test')

    def test_manifests(self):
        for key in ('runtime','ultra','vosr','seedvr','pony','illsemi'):
            for s in storage.CAT[key]:
                self.assertEqual(len(bytes.fromhex(s['sha256'])),32)
                self.assertTrue(s['url'].startswith('https://'))
                self.assertNotIn('civitai',s['url'])
        self.assertEqual(len(storage.CAT['vosr']),5)
        self.assertEqual(len(storage.CAT['seedvr']),2)

if __name__=='__main__':unittest.main()
