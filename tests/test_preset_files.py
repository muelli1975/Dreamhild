import json
from hashlib import sha256
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from unittest.mock import patch
from preset_files import change_file, load_files
from builtin_presets import (BUILTIN_PRESETS, BUILTIN_PROMPTS, CPU_PRESETS, custom_labels,
                             preset_key, reserved_name, saved_preset_key, selected_preset)
from dreamhild_workflows import (
    MODELS, UPSCALERS, PROCEDURES, LCM_BASE, LCM_LATENT, LATENT_TWO_PASS, base_graph, output_graph,
    methods_for, selected_height, target_size, uses_upscaler,
)
from prompting import START_PROMPT


class PresetFilesTest(unittest.TestCase):
    def test_standard_preset_and_saved_fairy_prompt(self):
        self.assertEqual(tuple(BUILTIN_PROMPTS), ('Fee im nächtlichen Wald', 'Fuchsfrau'))
        self.assertEqual(BUILTIN_PROMPTS['Fee im nächtlichen Wald'], {'prompt': START_PROMPT, 'negative': ''})
        self.assertEqual(tuple(BUILTIN_PRESETS), ('Standard', *CPU_PRESETS, 'StereoFine'))
        standard = BUILTIN_PRESETS['Standard']
        self.assertEqual(standard, dict(model=MODELS['jug'], size='1216 × 832', method=PROCEDURES[0],
                                        glasses=False, height='2160 px Höhe', up=UPSCALERS['ultra'],
                                        final_up=UPSCALERS['ultra'], seed='', variants=1,
                                        prompt=START_PROMPT, negative=''))

    def test_stereofine_factory_preset(self):
        preset = BUILTIN_PRESETS['StereoFine']
        self.assertEqual(preset, dict(model=MODELS['illsemi'], size='1216 × 832',
                                      method=LATENT_TWO_PASS, glasses=True,
                                      height='2160 px Höhe', up=UPSCALERS['ultra'],
                                      final_up=UPSCALERS['ultra'], seed='', variants=1,
                                      prompt=preset['prompt'], negative=preset['negative']))
        self.assertIn(preset['method'], methods_for('illsemi'))
        self.assertEqual(sha256(preset['prompt'].encode('utf-8')).hexdigest(),
                         '33e4a457d94454976e957d63fcdccf925b1f0a6217162fde5f0ef88a4b27d6b4')
        self.assertEqual(sha256(preset['negative'].encode('utf-8')).hexdigest(),
                         '90178aebcb705748ac99cc5b1a21cee752b30b3dad6efa1e143e698177194172')
        self.assertTrue(reserved_name('StereoFine'))
        self.assertEqual(selected_preset(preset_key('StereoFine'), {}), preset)

    def test_bundled_cpu_presets(self):
        base, hires = (BUILTIN_PRESETS[name] for name in CPU_PRESETS)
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

    def test_fox_woman_prompt_pair(self):
        pair = BUILTIN_PROMPTS['Fuchsfrau']
        self.assertEqual(set(pair), {'prompt', 'negative'})
        cpu_presets = BUILTIN_PRESETS
        for name in CPU_PRESETS:
            self.assertEqual(pair['prompt'], cpu_presets[name]['prompt'])
            self.assertEqual(cpu_presets[name]['negative'], pair['negative'])
        negative = set(pair['negative'].split(', '))
        self.assertIn('human ears', negative)
        self.assertIn('extra ears', negative)
        self.assertIn('visible ears', negative)
        self.assertIn('cropped', negative)
        self.assertIn('fox ears instead of human ears, only fox ears visible above the hair', pair['prompt'])
        # The factory prompt is a normal editable value when copied to a new name.
        with TemporaryDirectory() as tmp:
            destination = Path(tmp)
            change_file(destination, '.json', 'Mein Prompt', dict(pair), existing=False)
            self.assertEqual(load_files(destination, '.json'), {'Mein Prompt': pair})

    def test_scoped_factory_and_custom_selection(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            self.assertEqual(load_files(folder, '.json'), {})
            imported=dict(BUILTIN_PRESETS['Standard'], seed='123')
            change_file(folder, '.json', 'Standard', imported, existing=False)
            custom=load_files(folder, '.json')
            self.assertEqual(selected_preset(preset_key('Standard'), custom), BUILTIN_PRESETS['Standard'])
            self.assertEqual(selected_preset(preset_key('Standard', custom=True), custom), imported)
            self.assertEqual(saved_preset_key('Standard', custom), preset_key('Standard', custom=True))
            self.assertEqual(saved_preset_key('Standard', {}), preset_key('Standard'))
            for key in (preset_key('Standard'), preset_key('Standard', custom=True)):
                self.assertEqual(saved_preset_key(key, custom), key)
            change_file(folder, '.json', 'Standard', None, existing=True)
            self.assertEqual(load_files(folder, '.json'), {})
            self.assertEqual(selected_preset(preset_key('Standard'), {}), BUILTIN_PRESETS['Standard'])

    def test_reserved_names_and_localized_collision_labels(self):
        for name in ('Standard', 'standard', *CPU_PRESETS, 'Model defaults', 'Eigene Einstellungen'):
            self.assertTrue(reserved_name(name))
        for name in ('Fuchsfrau', 'Fox woman', 'Fee im nächtlichen Wald', 'Fairy in the nocturnal forest'):
            self.assertTrue(reserved_name(name, prompt_only=True))
        self.assertFalse(reserved_name('Mein neues Preset'))
        self.assertFalse(reserved_name('Standard', prompt_only=True))
        for lang, suffix in (('de', 'eigenes Preset'), ('en', 'custom preset')):
            with patch('language._current', lang):
                collision={'Standard': {}, f'Standard ({suffix})': {}}
                labels=dict(custom_labels(collision, ('Standard',)))
                self.assertEqual(labels['Standard'], f'Standard ({suffix} 2)')
                self.assertEqual(labels[f'Standard ({suffix})'], f'Standard ({suffix})')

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
