"""Follow menu selections across workflows and inspect the graph submitted to ComfyUI."""
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
import unittest
from unittest.mock import Mock, patch
from contextlib import nullcontext

import app
from builtin_presets import BUILTIN_PRESETS
from dreamhild_workflows import (
    CLASSIC, LATENT, LATENT_TWO_PASS, LCM_BASE, LCM_PIXEL, MODELS, PROCEDURES,
    SD15_PIXEL, TURBO, TURBO_BASE, UPSCALERS, methods_for, ordinary_method,
)


class UpscalerRoles(unittest.TestCase):
    def setUp(self):
        try:
            window = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(window.destroy)
        self.root = Path(self.enterContext(TemporaryDirectory()))
        for name in ('app.ROOT', 'prompt_assistant.ROOT'):
            self.enterContext(patch(name, self.root))
        self.enterContext(patch('app.supported_models', return_value=MODELS))
        self.enterContext(patch('app.supported_upscalers', return_value=UPSCALERS))
        self.enterContext(patch('app.runtime_ready', return_value=True))
        self.enterContext(patch('app.available_path', return_value=True))
        self.ui = app.App(window)
        self.addCleanup(self.ui.engine.stop)

    def choose(self, menu, value):
        owner, index = menu.choices[value]
        owner.invoke(index)

    def test_submit_after_switching_methods(self):
        ui = self.ui
        store = Mock()
        store.queue_missing.side_effect = lambda *args: nullcontext()
        store.ensure.side_effect = lambda key: [Path(s['path']) for s in app.CAT[key]]
        ui.run = lambda work, **kw: work(store)
        ui.gpu_for_inference = lambda **kw: nullcontext()
        ui.engine.start = Mock()
        ui.engine.input = self.root
        image = self.root / 'base.png'
        image.touch()
        ui.engine.render = Mock(return_value=(image, 0))
        for model in MODELS:
            self.choose(ui.model_menu, MODELS[model])
            methods = methods_for(model)
            for method in methods:
                with self.subTest(model=model, method=method):
                    self.choose(ui.method_menu, PROCEDURES[1])
                    ui.height.set('2×')
                    self.choose(ui.up_menu, UPSCALERS['seedvr'])
                    self.choose(ui.method_menu, method)
                    if method != PROCEDURES[1]:
                        ui.height.set('2160 px Höhe')
                    output_primary = method in (PROCEDURES[1], LATENT, LATENT_TWO_PASS, TURBO)
                    self.assertIs(ui.up_menu.selection, ui.final_up if output_primary else ui.up)
                    self.assertEqual((ui.up.get(), ui.final_up.get()), (UPSCALERS['ultra'], UPSCALERS['seedvr']))
                    ui.engine.render.reset_mock()
                    ui.submit(False)
                    graph, recipe = ui.engine.render.call_args.args[:2]
                    if method in (PROCEDURES[0], LCM_BASE, TURBO_BASE):
                        self.assertNotIn('method', recipe)
                        continue
                    self.assertEqual(recipe['method'], method)
                    primary = ordinary_method(method)
                    loaders = [n['inputs']['model_name'] for n in graph.values() if n['class_type']=='UpscaleModelLoader']
                    if primary in (SD15_PIXEL, PROCEDURES[2]):
                        self.assertEqual(recipe['upscaler'], 'ultra')
                        self.assertIn('4x-UltraSharp.pth', loaders)
                    if primary in (SD15_PIXEL, CLASSIC):
                        self.assertEqual(recipe['final_upscaler'], 'seedvr')
                    elif primary != PROCEDURES[2]:
                        self.assertEqual(recipe['upscaler'], 'seedvr')
                    seedvr = any(n['inputs'].get('unet_name') == Path(app.CAT['seedvr'][0]['path']).name
                                 for n in graph.values())
                    self.assertEqual(seedvr, primary != PROCEDURES[2])

    def test_legacy_and_saved_presets(self):
        ui = self.ui
        defaults = dict(BUILTIN_PRESETS['Standard'], model=MODELS['dream'], size='768 × 512')
        ui.restore(dict(defaults, method=PROCEDURES[1], up=UPSCALERS['seedvr']))
        self.assertEqual(ui.upbox.cget('text'), UPSCALERS['seedvr'])
        for method in (SD15_PIXEL, LCM_PIXEL):
            self.choose(ui.method_menu, method)
            self.assertEqual(ui.upbox.cget('text'), UPSCALERS['ultra'])
            self.assertEqual(ui.final_box.cget('text'), UPSCALERS['seedvr'])
        self.choose(ui.up_menu, UPSCALERS['clear'])
        self.choose(ui.method_menu, PROCEDURES[1])
        saved = ui.state()
        ui.restore(defaults)
        ui.restore(saved)
        self.choose(ui.method_menu, SD15_PIXEL)
        self.assertEqual(ui.upbox.cget('text'), UPSCALERS['clear'])
        self.assertEqual(ui.final_box.cget('text'), UPSCALERS['seedvr'])

    def test_summary_only_contains_dimensions(self):
        ui = self.ui
        for model, method in [('pony', PROCEDURES[2]), ('dream', CLASSIC)]:
            self.choose(ui.model_menu, MODELS[model])
            self.choose(ui.method_menu, method)
            ui.refresh()
            self.assertRegex(ui.summary.get(), r'^(Ausgabe|Output)\s+\d+ × \d+ px$')
