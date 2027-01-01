"""Follow preset choices through submission to the graph handed to ComfyUI."""
from contextlib import nullcontext
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import tkinter as tk
from types import SimpleNamespace
from offline import OfflineTestCase
from unittest.mock import Mock, patch
from tk_helpers import destroy_root

import app
from builtin_presets import BUILTIN_PRESETS
from dreamhild_workflows import (
    BASE_METHODS, LATENT_METHODS, MODELS, PROCEDURES, SD15_PIXEL, SIGNATURE, ULTIMATE,
    UPSCALERS, hires_size, methods_for, ordinary_method, sizes_for,
)
from preset_files import change_file, load_files
from upscale_sizes import SHORT


class RenderUpscalerSelection(OfflineTestCase):
    def setUp(self):
        super().setUp()
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.base_path = self.root / 'base.png'
        self.base_path.touch()

        ui = self.ui = app.App.__new__(app.App)
        ui.px = lambda value: value  # The headless fixture uses logical pixels at 100%.
        tcl = tk.Tcl()
        for field in ('model', 'profile', 'format', 'method', 'height', 'side_pixels', 'up', 'final_up',
                      'count', 'seed'):
            setattr(ui, field, tk.StringVar(tcl))
        for field in ('detail', 'feet', 'glasses'):
            setattr(ui, field, tk.BooleanVar(tcl))
        ui.available_models, ui.available_upscalers = MODELS, UPSCALERS
        ui.prompt, ui.negative = Mock(), Mock()
        ui.put_text = lambda editor, value: setattr(editor.get, 'return_value', value)
        ui.prompt_model = 'jug'
        ui.variant_count = 1
        ui.busy = ui.closing = False
        ui.waiting = []
        ui.queue_paused = False
        ui.footer_status = tk.StringVar(tcl)
        ui.status = tk.StringVar(tcl)
        ui.series = ui.queue_window = ui.base_image = None
        ui.stop_after = Event()
        ui.base = ui.variant = None
        ui.cancel = Event()
        ui.sync_model = ui.persist = Mock()
        ui.look_controls = SimpleNamespace(armed=lambda: None)
        ui.preloader = SimpleNamespace(active=False)
        ui.events = Mock()
        ui.runtime_key = app.RUNTIMES[app.NVIDIA]
        ui.output = self.root
        ui.engine = SimpleNamespace(input=self.root, start=Mock(), render=self.capture)
        ui.gpu_for_inference = lambda **kwargs: nullcontext()
        store = Mock()
        store.queue_missing.side_effect = lambda keys, approved: nullcontext()
        store.ensure.side_effect = lambda key: [Path(spec['path']) for spec in app.CAT[key]]
        store.detail_runtime.return_value = self.root
        ui.run = lambda work, **kwargs: work(store)
        for setting, value in (('UNIX_RUNTIME', False), ('runtime_ready', lambda key: True),
                               ('available_path', lambda spec: True)):
            self.enterContext(patch.object(app, setting, value))

    def capture(self, graph, recipe, *args):
        self.graphs.append((graph, recipe))
        return self.base_path, 0

    def check_submission(self, preset, *, reuse, expected_primary, expected_final):
        ui = self.ui
        ui.restore(preset)
        self.assertEqual(ui.state(), app.upscaler_roles(preset))
        self.graphs = []
        ui.submit(reuse)
        source = ui.base[1] if reuse else self.graphs[0][1]
        method = preset['method']
        if method in BASE_METHODS:
            self.assertEqual(len(self.graphs), int(not reuse))
        else:
            graph, variant = self.graphs[-1]
            self.assertEqual(variant['method'], method)
            active_names = {n['inputs']['model_name'] for n in graph.values()
                            if n['class_type'] == 'UpscaleModelLoader'}
            primary_file = Path(app.CAT['clear'][0]['path']).name
            self.assertEqual(primary_file in active_names, expected_primary)
            seed_model = Path(app.CAT['seedvr'][0]['path']).name
            self.assertEqual(any(n['inputs'].get('unet_name') == seed_model for n in graph.values()),
                             expected_final)
            if method == ULTIMATE:
                node = graph['47']['inputs']['upscale_model'][0]
                self.assertEqual(graph[node]['inputs']['model_name'], primary_file)
                self.assertEqual(variant['upscaler'], 'clear')
                self.assertNotIn('ultra', ui.job_keys)
            self.assertEqual(len(self.graphs), 1 if reuse else 2)
        self.assertEqual('clear' in ui.job_keys, expected_primary)
        self.assertEqual('seedvr' in ui.job_keys, expected_final)
        return source

    def test_preset_and_last_selection_survive_a_catalog_label_change(self):
        ui = self.ui
        ui.language, ui.assistant_model, ui.processing_group = 'de', 'qwen', 'gpu'
        ui.presets, ui.settings = {}, {}
        ui.compute = SimpleNamespace(get=lambda: app.NVIDIA)
        ui.look_controls.look = lambda: SimpleNamespace(strength=100)
        ui.gguf_path = ui.system_prompt_path = ''
        ui.use_system_prompt = False
        presets = self.root / 'presets'
        for key, label in list(MODELS.items()):
            with self.subTest(key=key), patch.object(app, 'ROOT', self.root):
                ui.model.set(label)
                state = ui.model_defaults()
                self.assertEqual(state['model'], key)
                ui.restore(state)
                change_file(presets, key, ui.state(), existing=False)
                self.assertTrue(app.App.persist(ui))
                last = json.loads((self.root / 'settings.json').read_text(encoding='utf-8'))['last']
                preset = load_files(presets)[key]
                self.assertEqual(last, preset)
                self.assertEqual(last['model'], key)
                self.assertTrue(ui.unavailable_choice(dict(model=label)))
                with patch.dict(MODELS, {key: label + ' new'}):
                    for candidate in (last, preset):
                        ui.model.set(MODELS['dream' if key == 'jug' else 'jug'])
                        self.assertFalse(ui.unavailable_choice(candidate))
                        ui.restore(candidate)
                        self.assertEqual(ui.model.get(), MODELS[key])
                        self.assertEqual(ui.prompt_model, key)
                        self.assertEqual(ui.state(), candidate)
                    for builtin in BUILTIN_PRESETS.values():
                        self.assertFalse(ui.unavailable_choice(builtin))
        for bad in (None, '', [], {}, 'invalid'):
            self.assertTrue(ui.unavailable_choice({'model': bad}))

    def test_all_model_method_pairs(self):
        for model in MODELS:
            w, h = sizes_for(model)[0]
            for method in methods_for(model):
                work_w, work_h = hires_size(method, w, h)
                for side in (min(work_w, work_h) // 2, min(work_w, work_h), min(work_w, work_h) * 2):
                    with self.subTest(model=model, method=method, side=side):
                        preset = dict(BUILTIN_PRESETS['Standard'], model=model, size=f'{w} × {h}',
                                      method=method, height=SHORT, side_pixels=str(side),
                                      up=UPSCALERS['clear'], final_up=UPSCALERS['seedvr'])
                        change_file(self.root, 'test', preset, existing=True)
                        stored = load_files(self.root)['test']
                        larger = side > min(work_w, work_h)
                        pixel = ordinary_method(method) in (SD15_PIXEL, PROCEDURES[2], ULTIMATE)
                        primary = (method == PROCEDURES[1] and larger) or (pixel and work_h > h)
                        final = larger and (pixel or method in (*LATENT_METHODS, SIGNATURE, ULTIMATE))
                        source = self.check_submission(stored, reuse=False, expected_primary=primary,
                                                       expected_final=final)
                        self.ui.base = (self.base_path, source, 0)
                        self.check_submission(stored, reuse=True, expected_primary=primary, expected_final=final)
                        self.ui.base = None

    def test_selector_bindings_for_every_procedure(self):
        # Exercise the actual refresh logic with widget calls recorded headlessly.
        ui = self.ui
        for field in ('export_button', 'info_button', 'embeddings', 'formatbox', 'detail_check', 'feet_check',
                      'size_menu', 'size_button', 'side_entry', 'side_unit', 'start', 'scaling',
                      'up_label', 'upbox', 'up_menu', 'final_label', 'final_box', 'height_label_widget',
                      'size_row', 'summary', 'apply', 'inactive_output', 'seed_button',
                      'zoom_button', 'fit_button', 'win', 'history', 'prev_button', 'next_button'):
            setattr(ui, field, Mock())
        ui.start.cget.return_value = 'Start04.Input.Primary.TButton'
        ui.size_menu.choices = {}
        ui.results = []
        ui.preview_selection = None
        ui.last_seed = None
        ui.fit_sidebar = Mock()
        ui.look_controls.update_image = lambda: None
        for model in MODELS:
            for method in methods_for(model):
                with self.subTest(model=model, method=method):
                    ui.restore(dict(BUILTIN_PRESETS['Standard'], model=model, method=method,
                                    size='{} × {}'.format(*sizes_for(model)[0]), height='4320 px Höhe',
                                    up=UPSCALERS['clear'], final_up=UPSCALERS['seedvr']))
                    ui.upbox.reset_mock()
                    ui.final_box.reset_mock()
                    ui.refresh()
                    hidden_primary = method in (*LATENT_METHODS, SIGNATURE)
                    self.assertEqual(ui.upbox.grid_remove.called, hidden_primary)
                    has_final = method not in (*BASE_METHODS, PROCEDURES[1])
                    self.assertEqual(ui.final_box.grid.called, has_final)
                    if method not in BASE_METHODS and not hidden_primary:
                        self.assertIs(ui.upbox.configure.call_args.kwargs['textvariable'],
                                      ui.final_up if method == PROCEDURES[1] else ui.up)
                    if has_final:
                        self.assertEqual(ui.final_box.configure.call_args.kwargs,
                                         dict(textvariable=ui.final_up, state='normal'))

    def test_switch_from_pure_scaling_to_hires(self):
        try:
            window = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(destroy_root, window)
        with (patch('app.ROOT', self.root), patch('prompt_assistant.ROOT', self.root), patch('language._current', 'de'),
              patch('app.supported_upscalers', return_value=UPSCALERS)):
            ui = app.App(window)
            self.addCleanup(ui.engine.stop)
            # This test destroys the window directly, outside App.finish_close.
            self.addCleanup(setattr, ui, 'closing', True)
            ui.restore(dict(BUILTIN_PRESETS['Standard'], height='4320 px Höhe'))
            from test_groups import make_base
            base = make_base(self.root, key='jug')
            with patch('app.filedialog.askopenfilename', return_value=str(base)):
                ui.open_base()
            ui.method.set(PROCEDURES[1])
            menu, index = ui.up_menu.choices[UPSCALERS['seedvr']]
            menu.invoke(index)
            self.assertEqual(ui.upbox.cget('text'), UPSCALERS['seedvr'])
            ui.method.set(ULTIMATE)
            self.assertEqual(ui.upbox.cget('text'), UPSCALERS['ultra'])
            self.assertEqual(ui.final_box.cget('text'), UPSCALERS['seedvr'])
            menu, index = ui.up_menu.choices[UPSCALERS['clear']]
            menu.invoke(index)
            ui.method.set(PROCEDURES[1])
            self.assertEqual(ui.upbox.cget('text'), UPSCALERS['seedvr'])
            self.assertTrue(ui.persist())
            settings = json.loads((self.root / 'settings.json').read_text(encoding='utf-8'))
            saved = app.processing_settings(settings)[ui.processing_group]
            ui.restore(BUILTIN_PRESETS['Standard'])
            ui.restore(saved)
            self.assertEqual(ui.upbox.cget('text'), UPSCALERS['seedvr'])
            ui.method.set(ULTIMATE)
            self.assertEqual(ui.upbox.cget('text'), UPSCALERS['clear'])
            self.assertEqual(ui.final_box.cget('text'), UPSCALERS['seedvr'])
            legacy = dict(BUILTIN_PRESETS['Standard'], method=PROCEDURES[1], up=UPSCALERS['seedvr'])
            ui.presets['old'] = legacy
            ui.profile.set('custom:old')
            ui.apply_profile()
            ui.match_preset()
            self.assertEqual(ui.profile.get(), 'custom:old')
            settings = json.loads((self.root / 'settings.json').read_text(encoding='utf-8'))
            self.assertEqual(settings['preset_selection'], 'custom:old')

    def test_released_latent_presets_retain_both_choices_and_name(self):
        ui = self.ui
        ui.defaults_button = Mock()
        name = app.preset_key('saved', custom=True)
        for method in (app.LATENT, app.LATENT_TWO_PASS, app.TURBO):
            with self.subTest(method=method):
                original = dict(BUILTIN_PRESETS['Standard'], method=method, height='4320 px Höhe',
                                up=UPSCALERS['seedvr'], final_up=UPSCALERS['seedvr'],
                                hires_up=UPSCALERS['clear'])
                change_file(self.root, 'saved', original, existing=True)
                ui.presets = load_files(self.root)
                ui.profile.set(name)
                self.check_submission(ui.presets['saved'], reuse=False,
                                      expected_primary=False, expected_final=True)
                self.assertEqual((ui.up.get(), ui.final_up.get()),
                                 (UPSCALERS['clear'], UPSCALERS['seedvr']))
                ui.match_preset()
                self.assertEqual(ui.profile.get(), name)
                ui.up.set(UPSCALERS['ultra'])
                ui.match_preset()
                self.assertNotEqual(ui.profile.get(), name)
                self.assertEqual(ui.presets['saved'], original)
                self.assertEqual(load_files(self.root)['saved'], original)
                conflict = dict(original, up=UPSCALERS['ultra'])
                self.assertEqual(app.upscaler_roles(conflict), conflict)

    def test_existing_resize_preset_then_submit_ultimate(self):
        ui = self.ui
        old = dict(BUILTIN_PRESETS['Standard'], method=PROCEDURES[1],
                   height='4320 px Höhe', up=UPSCALERS['seedvr'])
        change_file(self.root, 'resize', old, existing=True)
        ui.restore(load_files(self.root)['resize'])
        ui.method.set(ULTIMATE)
        self.graphs = []
        ui.submit(False)
        graph, variant = self.graphs[-1]
        loader = graph['47']['inputs']['upscale_model'][0]
        self.assertEqual(graph[loader]['inputs']['model_name'], Path(app.CAT['ultra'][0]['path']).name)
        self.assertEqual((variant['upscaler'], variant['final_upscaler']), ('ultra', 'seedvr'))
        self.assertIn('ultra', ui.job_keys)
        self.assertIn('seedvr', ui.job_keys)

    def test_exact_width_with_unchanged_height(self):
        # A wide 1344 × 576 canvas can gain or lose one pixel without changing
        # its rounded output height. The selector and render must use both axes.
        from upscale_sizes import LONG
        for method in methods_for('jug'):
            if method in (*BASE_METHODS, PROCEDURES[1]):
                continue
            work_w, work_h = hires_size(method, 1344, 576)
            for delta in (-1, 0, 1):
                with self.subTest(method=method, delta=delta):
                    preset = dict(BUILTIN_PRESETS['Standard'], method=method, size='1344 × 576',
                                  height=LONG, side_pixels=str(work_w + delta),
                                  up=UPSCALERS['clear'], final_up=UPSCALERS['seedvr'])
                    self.check_submission(preset, reuse=False, expected_primary=method in (PROCEDURES[2], ULTIMATE),
                                          expected_final=delta > 0)
                    graph, _ = self.graphs[-1]
                    end = graph[graph['99']['inputs']['images'][0]]
                    if delta:
                        self.assertEqual(end['class_type'], 'ImageScale')
                        self.assertEqual((end['inputs']['width'], end['inputs']['height']),
                                         (work_w + delta, work_h))
                    self.assertEqual('SeedVR2' in self.ui.method_hint(method), delta > 0)

    def test_ultimate_hires_and_output_choices(self):
        from output_names import variant_label
        from results import saved_variant

        ui = self.ui
        for model in MODELS:
            if ULTIMATE not in methods_for(model):
                continue
            width, height = sizes_for(model)[0]
            for primary, label in UPSCALERS.items():
                with self.subTest(model=model, primary=primary):
                    preset = dict(BUILTIN_PRESETS['Standard'], model=model, method=ULTIMATE,
                                  size=f'{width} × {height}', height='4×',
                                  up=label, final_up=UPSCALERS['seedvr'])
                    ui.restore(preset)
                    self.assertEqual(ui.state(), app.upscaler_roles(preset))
                    self.graphs = []
                    ui.submit(False)
                    graph, variant = self.graphs[-1]
                    tile = graph['47']
                    params = tile['inputs']
                    self.assertEqual('ultra' in ui.job_keys, primary == 'ultra')
                    if primary in ('lanczos', 'vosr', 'kandinsky', 'seedvr', 'seedvr7'):
                        self.assertTrue(tile['class_type'].endswith('NoUpscale'))
                        self.assertNotIn('upscale_model', params)
                        working = graph[params['upscaled_image'][0]]['inputs']
                        self.assertEqual((working['width'], working['height']), (2 * width, 2 * height))
                        before = graph[working['image'][0]]
                        expected = {'lanczos': 'LoadImage', 'vosr': 'VOSR2Upscale',
                                    'kandinsky': 'DreamhildKandinskySR'}.get(primary, 'SeedVR2PostProcessing')
                        self.assertEqual(before['class_type'], expected)
                        if primary in ('seedvr', 'seedvr7'):
                            self.assertEqual(graph['103']['inputs']['unet_name'], Path(app.CAT[primary][0]['path']).name)
                    else:
                        loader = graph[params['upscale_model'][0]]['inputs']
                        self.assertEqual(loader['model_name'], Path(app.CAT[primary][0]['path']).name)
                        self.assertEqual(params['upscale_by'], 2.)
                    self.assertEqual(graph['60']['inputs']['image'], ['47', 0])
                    self.assertEqual(graph['54']['inputs']['image'], ['68', 0])
                    self.assertIn(tile['class_type'], ('UltimateSDUpscale','UltimateSDUpscaleNoUpscale'))
                    reopened = saved_variant({'model': model}, 1, variant_label(variant))
                    self.assertEqual((reopened['upscaler'], reopened['final_upscaler']), (primary, 'seedvr'))

    def test_stereofine_final_stage(self):
        self.check_submission(BUILTIN_PRESETS['StereoFine'], reuse=False, expected_primary=False,
                              expected_final=True)
        graph, variant = self.graphs[-1]
        self.assertEqual(sum(n['class_type'] == 'LatentUpscale' for n in graph.values()), 2)
        self.assertNotIn('ultra', self.ui.job_keys)
        self.assertEqual(graph['40']['inputs']['image'], ['redraw-face', 0])
        self.assertIsNone(variant['upscaler'])
        self.assertEqual(variant['final_upscaler'], 'seedvr')
