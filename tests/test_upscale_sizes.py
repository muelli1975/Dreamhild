from offline import OfflineTestCase
from dreamhild_workflows import MODELS, sizes_for, PROCEDURES, output_graph
from upscale_sizes import CHOICES, FULL_HD, QHD, UHD, UHD_8K, LONG, SHORT, available, upscale_size


class UpscaleSizeTest(OfflineTestCase):
    def test_all_formats(self):
        for key in MODELS:
            for w,h in sizes_for(key):
                for i,choice in enumerate(CHOICES):
                    # Current safety limits apply even to newer native 2K formats.
                    if choice not in (LONG,SHORT) and not available((w,h),choice):
                        with self.assertRaises(ValueError):
                            upscale_size((w,h),choice,2501)
                        continue
                    a,b=upscale_size((w,h),choice,2501)
                    self.assertGreater(min(a,b),0)
                    self.assertLessEqual(abs(a*h-b*w),max(w,h)/2)
                    if i<2:self.assertEqual((a,b),(w*(2+2*i),h*(2+2*i)))
                    elif choice in (LONG,SHORT):self.assertEqual((max if choice==LONG else min)(a,b),2501)
                    else:self.assertEqual(b,{FULL_HD:1080, QHD:1440, UHD:2160, UHD_8K:4320}[choice])

    def test_4320_px_display_height(self):
        for source, target in [((768,432),(7680,4320)), ((432,768),(2430,4320)),
                               ((768,512),(6480,4320))]:
            self.assertEqual(upscale_size(source, UHD_8K), target)

    def test_reject_invalid(self):
        for pixels in ('','0','-4','1.1','x', '16385','12000','0'*5000):
            with self.assertRaises(ValueError):upscale_size((1920,1080),LONG,pixels)
        self.assertFalse(available((3840,2160),'4×'))
        self.assertFalse(available((2048,2048),'4×'))
        self.assertTrue(available((2048,2048),'2×'))
        self.assertTrue(available((1920,1080),FULL_HD))

    def test_short_edge_720_in_both_directions(self):
        from dreamhild_workflows import output_size
        for source,target in [((1536,1024),(1080,720)),((1024,1536),(720,1080)),
                              ((1080,720),(1080,720)),((768,512),(1080,720))]:
            self.assertEqual(output_size(PROCEDURES[1],SHORT,*source,720),target)
            graph=output_graph(dict(width=source[0],height=source[1],seed=0),'image.png',{'ultra':'up.pth'},
                               'ultra',target[1],False,method=PROCEDURES[1],upscale_target=target)
            self.assertEqual('20' in graph, min(source)<720)
            self.assertEqual('50' in graph, source!=target)
            if '50' in graph:
                self.assertEqual(graph['50']['inputs']['upscale_method'],'lanczos')
            else:
                self.assertEqual(graph['99']['inputs']['images'],['8',0])

    def test_graph_exact_edge(self):
        source=1920,1080
        target=upscale_size(source,LONG,3000)
        recipe=dict(width=1920,height=1080,model='z',seed=12)
        for up in ('esrplus','kandinsky','seedvr','seedvr7','ultra','vosr'):
            files=dict(esrplus2='2',seed_model='a',seed_model7='b',seed_vae='c',ultra='d')
            graph=output_graph(recipe,'x.png',files,up,target[1],False,method=PROCEDURES[1],upscale_target=target)
            self.assertEqual(tuple(graph['50']['inputs'][k] for k in ('width','height')),target)

    def test_exact_hires_output(self):
        from dreamhild_workflows import SIGNATURE, LATENT_TWO_PASS, SD15_PIXEL, output_size
        source = (768, 512)
        files = dict(ultra='up.pth', signature_first='first.pth', siax='siax.pth', checkpoint='model')
        for method, model in [(SIGNATURE,'dream'),(SD15_PIXEL,'dream'),(LATENT_TWO_PASS,'jug'),(PROCEDURES[2],'jug')]:
            recipe = dict(width=768,height=512,seed=1,model=model,positive='',negative='')
            for choice in CHOICES:
                target = output_size(method, choice, *source, 2501)
                graph = output_graph(recipe,'saved.png',files,'ultra',target[1],True,method=method,
                                     final_upscaler='vosr',upscale_target=target)
                end = graph[graph['99']['inputs']['images'][0]]
                if end['class_type'] == 'ImageScale':
                    self.assertEqual((end['inputs']['width'],end['inputs']['height']),target)
                if method == SIGNATURE and choice == UHD_8K:
                    self.assertEqual(graph['49']['class_type'],'VOSR2Upscale')

    def test_import_single_images(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from PIL import Image
        from results import open_image
        with TemporaryDirectory() as folder:
            for name in ('input.webp','input.jpg','input.png','20261217_003_JuggernautXL_01_Hires-2-Pass_48x32.png'):
                path = Path(folder)/name
                Image.new('RGB',(48,32),'green').save(path)
                group = open_image(path)
                self.assertEqual(group.base[0],path)
                self.assertEqual(group.image.size,(48,32))
                self.assertNotIn('model',group.base[1])
                recipe = dict(group.base[1],seed=0)
                graph = output_graph(recipe,'input.png',{},'vosr',4320,False,method=PROCEDURES[1])
                self.assertEqual(graph['21']['class_type'],'VOSR2Upscale')
                self.assertFalse(any(n['class_type']=='KSampler' for n in graph.values()))
