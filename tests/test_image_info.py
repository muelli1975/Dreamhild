import json
from pathlib import Path
import tempfile
from offline import OfflineTestCase
from unittest.mock import patch

from PIL import Image, PngImagePlugin

from image_info import image_information
from dreamhild_workflows import signature_graph


class ImageInformation(OfflineTestCase):
    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'selected.png'

    def save(self, graph):
        meta = PngImagePlugin.PngInfo()
        meta.add_text('prompt', json.dumps(graph))
        Image.new('RGB', (32, 24)).save(self.path, pnginfo=meta)

    def test_selected_signature_uses_recorded_passes_even_for_older_images(self):
        recipe = dict(model='photon', seed=73, positive='p', negative='n', width=768, height=512)
        files = dict(checkpoint='photon.safetensors', signature_first='first.pth', siax='siax.pth')
        graph = signature_graph(recipe, 'base.png', files, height=1536, final_upscaler=None)
        graph['unrelated'] = dict(class_type='UpscaleModelLoader', inputs=dict(model_name='other.pth'))
        for size, mode, label in ((512, 'Chess', 'Schachbrett'), (768, 'Linear', 'Zeilenweise')):
            graph['47']['inputs'].update(tile_width=size, tile_height=size, mode_type=mode)
            self.save(graph)
            with patch('language._current', 'de'):
                info = image_information(self.path)
            for value in ('selected.png', '32 × 24', 'photon.safetensors', 'Seed · 73', 'first.pth',
                          'siax.pth', '20 Schritte', 'Denoise 0,20', f'{size} × {size}', label):
                self.assertIn(value, info)
            self.assertNotIn('other.pth', info)
        with patch('language._current', 'en'):
            self.assertIn('Tile pass · 20 steps · Denoise 0.20', image_information(self.path))

    def test_sampler_step_count_in_both_languages(self):
        for steps in (0, 1, 2):
            self.save({'1': dict(class_type='KSampler', inputs=dict(steps=steps)),
                       '2': dict(class_type='SaveImage', inputs=dict(images=['1', 0]))})
            for code, unit in (('de', 'Schritt' if steps == 1 else 'Schritte'),
                               ('en', 'step' if steps == 1 else 'steps')):
                with self.subTest(code=code, steps=steps), patch('language._current', code):
                    self.assertIn(f'Sampler · {steps} {unit}', image_information(self.path).splitlines())

    def test_plain_image_shows_only_file_facts(self):
        Image.new('RGB', (20, 10)).save(self.path)
        with patch('language._current', 'de'):
            self.assertEqual(image_information(self.path),
                             'selected.png\nPNG · 20 × 10 px\n\nKeine auslesbaren Generierungsdaten.')
