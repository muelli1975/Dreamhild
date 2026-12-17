import unittest
from dreamhild_workflows import MODELS, sizes_for, PROCEDURES, output_graph
from upscale_sizes import CHOICES, FULL_HD, UHD, UHD_8K, LONG, SHORT, available, upscale_size


class UpscaleSizeTest(unittest.TestCase):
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
                    self.assertTrue(a>w and b>h)
                    self.assertLessEqual(abs(a*h-b*w),max(w,h)/2)
                    if i<2:self.assertEqual((a,b),(w*(2+2*i),h*(2+2*i)))
                    elif choice in (LONG,SHORT):self.assertEqual((max if choice==LONG else min)(a,b),2501)
                    else:self.assertEqual(b,{FULL_HD:1080, UHD:2160, UHD_8K:4320}[choice])

    def test_4320_px_display_height(self):
        for source, target in [((768,432),(7680,4320)), ((432,768),(2430,4320)),
                               ((768,512),(6480,4320))]:
            self.assertEqual(upscale_size(source, UHD_8K), target)

    def test_reject_invalid(self):
        for pixels in ('','0','-4','1.1','x','1920', '16385','12000','0'*5000):
            with self.assertRaises(ValueError):upscale_size((1920,1080),LONG,pixels)
        self.assertFalse(available((3840,2160),'4×'))
        self.assertFalse(available((2048,2048),'4×'))
        self.assertTrue(available((2048,2048),'2×'))
        self.assertFalse(available((1920,1080),FULL_HD))

    def test_reduce_refined_only(self):
        for size in [(1080,1920),(1024,1536)]:
            self.assertFalse(available(size,FULL_HD))
            self.assertTrue(available(size,FULL_HD,allow_reduction=True))
        self.assertFalse(available((1920,1080),FULL_HD,allow_reduction=True))

    def test_graph_exact_edge(self):
        source=1920,1080
        target=upscale_size(source,LONG,3000)
        recipe=dict(width=1920,height=1080,model='z',seed=12)
        for up in ('esrplus','kandinsky','seedvr','seedvr7','ultra','vosr'):
            files=dict(esrplus2='2',seed_model='a',seed_model7='b',seed_vae='c',ultra='d')
            graph=output_graph(recipe,'x.png',files,up,target[1],False,method=PROCEDURES[1],upscale_target=target)
            self.assertEqual(tuple(graph['50']['inputs'][k] for k in ('width','height')),target)
