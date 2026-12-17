from unittest import TestCase
from dreamhild_workflows import (BASE_METHODS, CLASSIC, DETAIL_MODELS, LATENT_METHODS, LCM_METHODS,
                                 PROCEDURES, SD15_PIXEL, TILED, methods_for, output_graph,
                                 ordinary_method, sizes_for)
from output_names import variant_label
from results import saved_variant

FILES = dict(checkpoint='test.safetensors', glasses='glasses', ultra='up', siax='siax', classic_first='first',
             dmd='dmd', lcm='lcm', detail_face='face_yolov8m.pt', detail_hand='hand_yolov8s.pt',
             detail_sam='sam_vit_b_01ec64.pth')


class Detailer(TestCase):
    def test_graph_order_and_result_labels_for_all_supported_procedures(self):
        for key in DETAIL_MODELS:
            for method in methods_for(key):
                for fresh in (True, False):
                    with self.subTest(key=key, method=method, fresh=fresh):
                        w,h = sizes_for(key)[0]
                        recipe = dict(model=key,width=w,height=h,positive='photo',negative='blur',glasses=True,
                                      seed=17,detail=True, method=method,upscaler='ultra')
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
                        for part, strength in [('face',.35),('hand',.50)]:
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
                        self.assertEqual(sum(n['class_type']=='FaceDetailer' for n in graph.values()),2)
                        if method in (*BASE_METHODS, PROCEDURES[1], TILED):
                            self.assertEqual(graph['redraw-hand']['inputs']['image'],['8',0])
                        if method == TILED or method == CLASSIC:
                            tiled = '53' if method == TILED else '47'
                            self.assertIn('redraw-hand',ancestors(tiled))
                            self.assertIn(tiled,ancestors('redraw-face'))
                        elif method in LATENT_METHODS:
                            self.assertEqual(graph['redraw-hand']['inputs']['image'], ['17',0])
                        elif method == PROCEDURES[2] or ordinary_method(method)==SD15_PIXEL:
                            self.assertEqual(graph['redraw-hand']['inputs']['image'], ['53',0])
                        elif method == PROCEDURES[1]:
                            self.assertIn('redraw-face',ancestors('21'))
                        label = variant_label(recipe)
                        loaded = saved_variant(recipe,1,label,latent=method in LATENT_METHODS)
                        self.assertTrue(loaded['detail'])
                        self.assertEqual(loaded['method'],method)
