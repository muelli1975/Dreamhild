import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from preset_files import BUNDLED_PRESETS, CPU_PRESETS, change_file, copy_bundled_presets, load_files
from dreamhild_workflows import (
    MODELS, UPSCALERS, PROCEDURES, LCM_BASE, LCM_LATENT, base_graph, output_graph,
    methods_for, selected_height, target_size, uses_upscaler,
)
from prompting import START_PROMPT


class PresetFilesTest(unittest.TestCase):
    def test_standard_preset_and_saved_fairy_prompt(self):
        root = Path(__file__).resolve().parents[1]
        entries = load_files(root / 'prompts', '.json')
        self.assertEqual(entries['Fee im nächtlichen Wald'], {'prompt': START_PROMPT, 'negative': ''})
        self.assertNotIn('Standard', entries)
        standard = load_files(root / 'presets', '.json')['Standard']
        self.assertEqual(standard, dict(model=MODELS['jug'], size='1216 × 832', method=PROCEDURES[0],
                                        glasses=False, height='2160 px Höhe', up=UPSCALERS['ultra'],
                                        final_up=UPSCALERS['ultra'], seed='', variants=1,
                                        prompt=START_PROMPT, negative=''))

    def test_bundled_cpu_presets(self):
        source = Path(__file__).resolve().parents[1] / 'presets'
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            local = root / 'source'
            shutil.copytree(source, local)
            change_file(local, '.json', 'Personal test', {'prompt': 'private'}, existing=False)
            destination = root / 'package' / 'presets'
            copy_bundled_presets(local, destination)
            entries = load_files(destination, '.json')
            self.assertEqual(tuple(entries), BUNDLED_PRESETS)
            self.assertEqual(entries['Standard'], load_files(source, '.json')['Standard'])
            base, hires = (entries[name] for name in CPU_PRESETS)
            self.assertEqual(base, dict(hires, method=LCM_BASE))
            self.assertEqual(hires['method'], LCM_LATENT)
            self.assertEqual(base, dict(model=MODELS['dream'], size='768 × 512', glasses=False,
                                        height='2160 px Höhe', up=UPSCALERS['clear'], final_up=UPSCALERS['clear'],
                                        seed='', variants=1, prompt=base['prompt'], negative=base['negative'], method=LCM_BASE))
            self.assertTrue(base['prompt'].strip())
            recipe = dict(model='dream', width=768, height=512, positive=base['prompt'],
                          negative=base['negative'], seed=42, base_pass='lcm')
            files = {'checkpoint': 'dream.safetensors', 'lcm': 'lcm.safetensors', 'clear': 'clear.pth'}
            graph = base_graph(recipe, files)
            self.assertEqual(graph['6']['inputs']['steps'], 6)
            self.assertFalse(any(n['class_type'] == 'UpscaleModelLoader' for n in graph.values()))
            for entry, expected in ((base, (768, 512)), (hires, (3240, 2160))):
                method = entry['method']
                self.assertIn(method, methods_for('dream'))
                height = selected_height(method, entry['height'], 768, 512)
                self.assertEqual(target_size(768, 512, height), expected)
                self.assertEqual(uses_upscaler(method, 768, 512, height), method == LCM_LATENT)
            graph = output_graph(recipe, 'base.png', files, 'clear', 2160, True,
                                 method=LCM_LATENT, fresh=True)
            self.assertEqual(graph['16']['inputs']['steps'], 4)
            self.assertEqual(graph['16']['inputs']['denoise'], .55)
            self.assertEqual(graph['20']['inputs']['model_name'], files['clear'])
            self.assertEqual((graph['50']['inputs']['width'], graph['50']['inputs']['height']), (3240, 2160))
            change_file(destination, '.json', CPU_PRESETS[0], None, existing=True)
            self.assertNotIn(CPU_PRESETS[0], load_files(destination, '.json'))

    def test_fox_woman_prompt_pair(self):
        root = Path(__file__).resolve().parents[1]
        pair = load_files(root / 'prompts', '.json')['Fuchsfrau']
        self.assertEqual(set(pair), {'prompt', 'negative'})
        cpu_presets = load_files(root / 'presets', '.json')
        for name in CPU_PRESETS:
            self.assertEqual(pair['prompt'], cpu_presets[name]['prompt'])
            self.assertEqual(cpu_presets[name]['negative'], pair['negative'])
        negative = set(pair['negative'].split(', '))
        self.assertIn('human ears', negative)
        self.assertIn('extra ears', negative)
        self.assertIn('visible ears', negative)
        self.assertIn('cropped', negative)
        self.assertIn('fox ears instead of human ears, only fox ears visible above the hair', pair['prompt'])
        with TemporaryDirectory() as tmp:
            destination = Path(tmp)
            shutil.copyfile(root / 'prompts' / 'Fuchsfrau.json', destination / 'Fuchsfrau.json')
            self.assertEqual(load_files(destination, '.json'), {'Fuchsfrau': pair})

    def test_share_replace_and_delete(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for ext, value, updated in [('.json', {'prompt': 'Nächtlicher Wald', 'negative': 'fog'}, {}),
                                        ('.txt', 'Erste Zeile\nZweite Zeile', 'Grün')]:
                source, recipient = root / 'first', root / 'other'
                change_file(source, ext, 'Porträt', value, existing=False)
                with self.assertRaises(FileExistsError):
                    change_file(source, ext, 'Porträt', updated, existing=False)
                recipient.mkdir(exist_ok=True)
                shutil.copyfile(source / ('Porträt' + ext), recipient / ('Kopie' + ext))
                self.assertEqual(load_files(recipient, ext), {'Kopie': value})
                change_file(source, ext, 'Porträt', updated, existing=True)
                self.assertEqual(load_files(source, ext)['Porträt'], updated)
                change_file(source, ext, 'Porträt', None, existing=True)
                self.assertEqual(load_files(source, ext), {})

    def test_invalid_files_and_names(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'broken.json').write_text('{')
            (folder / 'valid.json').write_text(json.dumps({'method': 'm'}))
            self.assertEqual(list(load_files(folder, '.json')), ['valid'])
            for name in ('../../x', 'CON', 'NUL.txt', 'x:y', 'VALID'):
                with self.assertRaises(OSError):
                    change_file(folder, '.json', name, {}, existing=False)
