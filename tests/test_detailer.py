from unittest import TestCase
from dreamhild_workflows import (BASE_METHODS, CLASSIC, DETAIL_MODELS, LATENT_METHODS, LATENT_TWO_PASS, LCM_METHODS,
                                 PROCEDURES, SD15_PIXEL, methods_for, output_graph,
                                 ordinary_method, sizes_for)
from output_names import variant_label
from results import saved_variant

FILES = dict(checkpoint='test.safetensors', glasses='glasses', ultra='up', siax='siax', classic_first='first',
             dmd='dmd', lcm='lcm', detail_face='face_yolov8m.pt', detail_hand='hand_yolov8s.pt',
             detail_sam='sam_vit_b_01ec64.pth', detail_foot='foot_yolov8x_v2.pt')


class Detailer(TestCase):
    def test_seedvr_large_encode_with_and_without_foot_redraw(self):
        files = dict(FILES, seed_vae='seed-vae', seed_model='3b', seed_model7='7b')
        for choice in ('seedvr', 'seedvr7'):
            for fresh in (False, True):
                for feet, height, width, encoder in (
                    (True, 4320, 6314, 'VAEEncodeTiled'),
                    (False, 4320, 6314, 'VAEEncodeTiled'),
                    (True, 2160, 3157, 'VAEEncode'),
                ):
                    with self.subTest(choice=choice, fresh=fresh, feet=feet, height=height):
                        recipe = dict(model='art', seed=17, width=1216, height=832,
                                      positive='photo', negative='', detail=True, feet=feet)
                        graph = output_graph(recipe, 'base.png', files, choice, height, True,
                                             method=LATENT_TWO_PASS, fresh=fresh)
                        resize = graph['40']['inputs']
                        self.assertEqual(resize['image'], ['redraw-foot' if feet else 'redraw-face', 0])
                        self.assertEqual((resize['width'], resize['height'], resize['upscale_method']),
                                         (width + width % 2, height, 'lanczos'))
                        self.assertEqual(graph['44']['class_type'], encoder)
                        self.assertEqual(graph['44']['inputs']['pixels'], ['41', 0])
                        self.assertEqual(graph['45']['inputs']['vae_conditioning'], ['44', 0])
                        self.assertEqual(graph['46']['inputs']['latent_image'], ['44', 0])
                        self.assertEqual(graph['47']['class_type'], 'VAEDecode')
                        self.assertEqual(graph['50']['inputs']['width'], width)

    def test_graph_order_and_result_labels_for_all_supported_procedures(self):
        for key in DETAIL_MODELS:
            for method in methods_for(key):
                for fresh in (True, False):
                    with self.subTest(key=key, method=method, fresh=fresh):
                        w,h = sizes_for(key)[0]
                        recipe = dict(model=key,width=w,height=h,positive='photo',negative='blur',glasses=True,
                                      seed=17,detail=True,feet=True, method=method,upscaler='ultra')
                        if method in LCM_METHODS:
                            recipe['base_pass']='lcm'
                        elif method.startswith('DMD2'):
                            recipe['base_pass']='dmd'
                        graph = output_graph(recipe,'source.png',FILES,'ultra',2160,method!=PROCEDURES[1],
                                             method=method,fresh=fresh)
                        def ancestors(slot):
                            found = set()
                            def visit(node):
                                if node in found:
                                    return
                                found.add(node)
                                for value in graph[node]['inputs'].values():
                                    if isinstance(value,list):
                                        visit(value[0])
                            visit(slot)
                            return found
                        self.assertEqual(set(graph),ancestors('99'))
                        for part, strength in [('face',.35),('hand',.50),('foot',.40)]:
                            params = graph['redraw-'+part]['inputs']
                            self.assertEqual(params['steps'], 20)
                            self.assertEqual(params['denoise'], strength)
                            self.assertEqual(graph['detect-'+part]['inputs']['model_name'],'bbox/'+FILES['detail_'+part])
                            self.assertEqual(params['seed'],17)
                        self.assertEqual(graph['face-sam'], dict(class_type='SAMLoader', inputs=dict(
                            model_name='sam_vit_b_01ec64.pth', device_mode='AUTO')))
                        self.assertEqual(graph['redraw-face']['inputs']['sam_model_opt'], ['face-sam',0])
                        self.assertEqual(graph['redraw-face']['inputs']['bbox_crop_factor'], 1.5)
                        self.assertNotIn('face-sam', ancestors('redraw-hand'))
                        self.assertNotIn('sam_model_opt', graph['redraw-hand']['inputs'])
                        self.assertEqual(graph['redraw-hand']['inputs']['bbox_crop_factor'], 2.5)
                        self.assertIn('redraw-hand',ancestors('redraw-face'))
                        self.assertEqual(graph['redraw-foot']['inputs']['image'], ['redraw-face',0])
                        self.assertNotIn('sam_model_opt', graph['redraw-foot']['inputs'])
                        self.assertEqual(sum(n['class_type']=='FaceDetailer' for n in graph.values()),3)
                        if method in (*BASE_METHODS, PROCEDURES[1]):
                            self.assertEqual(graph['redraw-hand']['inputs']['image'],['8',0])
                        if method == CLASSIC:
                            self.assertIn('redraw-hand',ancestors('47'))
                            self.assertIn('redraw-foot',ancestors('47'))
                            self.assertEqual(graph['redraw-hand']['inputs']['image'], ['20', 0])
                        elif method in LATENT_METHODS:
                            self.assertEqual(graph['redraw-hand']['inputs']['image'], ['17',0])
                        elif method == PROCEDURES[2] or ordinary_method(method)==SD15_PIXEL:
                            self.assertEqual(graph['redraw-hand']['inputs']['image'], ['53',0])
                        elif method == PROCEDURES[1]:
                            self.assertIn('redraw-face',ancestors('21'))
                        label = variant_label(recipe)
                        loaded = saved_variant(dict(model=key),1,label,latent=method in LATENT_METHODS)
                        self.assertTrue(loaded['detail'])
                        self.assertTrue(loaded['feet'])
                        self.assertEqual(loaded['method'],method)

    def test_feet_independent_and_steps_match_across_devices(self):
        for key in ('dream', 'jug'):
            for compute in ('cpu', 'nvidia', 'amd'):
                for detail, feet in ((False, True), (True, False), (True, True)):
                    with self.subTest(key=key, compute=compute, detail=detail, feet=feet):
                        recipe = dict(model=key, width=768, height=512, positive='p', negative='n', seed=1,
                                      detail=detail, feet=feet, compute=compute, method=PROCEDURES[0])
                        files = {k:v for k,v in FILES.items() if not k.startswith('detail_')}
                        if detail:
                            files.update({k:FILES[k] for k in ('detail_face','detail_hand','detail_sam')})
                        if feet:
                            files['detail_foot'] = FILES['detail_foot']
                        graph = output_graph(recipe, 'base.png', files, 'lanczos', 0, False, method=recipe['method'])
                        self.assertEqual('face-sam' in graph, detail)
                        self.assertEqual('redraw-foot' in graph, feet)
                        self.assertEqual({n['inputs']['steps'] for n in graph.values()
                                          if n['class_type']=='FaceDetailer'}, {20})
                        self.assertEqual(sum(n['class_type']=='SaveImage' for n in graph.values()), 1)
                        loaded = saved_variant({'model':key},1,variant_label(recipe))
                        self.assertEqual(bool(loaded.get('feet')), feet)
                        self.assertEqual(bool(loaded.get('detail')), detail)
