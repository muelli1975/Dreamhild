"""Regression checks through the same Tk menus used in the Windows build."""
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import ttk
from offline import OfflineTestCase
from unittest.mock import patch
from tk_helpers import destroy_root

from app import App, WORK_SIZE
from builtin_presets import BUILTIN_PRESETS, preset_key
from controls_help import GUIDE_COLUMNS
from dreamhild_workflows import BASE_METHODS, METHOD_NAMES, MODELS, ULTIMATE, method_groups, methods_for
from language import tr
from preset_files import change_file
import upscale_sizes as sizes


class AuditControls(OfflineTestCase):
    captures = None

    def setUp(self):
        super().setUp()
        try:
            self.window = tk.Tk()
        except tk.TclError as exc:
            if self.captures:
                raise
            self.skipTest(str(exc))
        self.addCleanup(destroy_root, self.window)
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch('app.ROOT', self.root))
        self.enterContext(patch('prompt_assistant.ROOT', self.root))
        change_file(self.root/'presets', 'Defekt', {'method': []}, existing=False)
        self.enterContext(patch('language._current', 'de'))
        self.ui = App(self.window)
        # Match App.finish_close before Tk destroys the first child.
        self.addCleanup(setattr, self.ui, 'closing', True)

    def choose(self, menu, key):
        widget, index = menu.choices[key]
        widget.invoke(index)

    def test_base_preserves_output_choice_and_custom_length(self):
        for model in ('jug', 'dream'):
            self.ui.model.set(MODELS[model])
            self.ui.sync_model()
            for base in set(BASE_METHODS).intersection(methods_for(model)):
                for target in (*sizes.CHOICES, WORK_SIZE):
                    with self.subTest(model=model, base=base, target=target):
                        self.choose(self.ui.method_menu, ULTIMATE)
                        self.choose(self.ui.size_menu, target)
                        self.ui.side_pixels.set('1800')
                        self.choose(self.ui.method_menu, base)
                        state = self.ui.state()
                        self.assertEqual(state['height'], target)
                        self.ui.restore(state)
                        self.choose(self.ui.method_menu, ULTIMATE)
                        self.assertEqual(self.ui.height.get(), target)
                        if target in sizes.CUSTOM:
                            self.assertEqual(self.ui.side_pixels.get(), '1800')

    def test_invalid_import_and_help_in_both_languages(self):
        help_text = next(text for column in GUIDE_COLUMNS for _, rows in column
                         for label, text in rows if label == 'F1')
        for language in ('de', 'en'):
            self.ui.change_language(language)
            self.choose(self.ui.profile_menu, preset_key('Standard'))
            previous = self.ui.state()
            menu = self.ui.profile_menu
            menu.invoke(menu.index('Defekt'))
            self.assertIn('Defekt', self.ui.status.get())
            self.assertIn('method', self.ui.status.get())
            self.assertEqual(self.ui.state(), previous)
            self.assertEqual(self.ui.profile.get(), preset_key('Standard'))
            self.assertEqual(tr(help_text), 'Bedienhilfe öffnen oder schließen' if language == 'de' else 'Open or close controls')

    def capture(self, widget, name):
        if self.captures and widget.tk.call("tk", "windowingsystem") == "win32":
            from PIL import ImageGrab
            x, y = widget.winfo_rootx(), widget.winfo_rooty()
            image = ImageGrab.grab((x, y, x + widget.winfo_width(), y + widget.winfo_height()))
            image.save(self.captures / f'Dreamhild-{name}.png')

    def layouts(self):
        for lang in ('de', 'en'):
            self.ui.change_language(lang)
            for width, height in ((self.window.minsize()[0], 555), (1280, 860)):
                self.window.geometry(f'{width}x{height}+0+0')
                self.window.update()
                yield f'{lang}-{width}'

    def check_width(self, button, labels):
        probe = ttk.Menubutton(button.master, style=button.cget('style'), width=0)
        try:
            for label in labels:
                probe.configure(text=label)
                self.assertGreaterEqual(button.winfo_width(), probe.winfo_reqwidth(), label)
        finally:
            probe.destroy()

    def test_method_and_output_menus(self):
        app = self.ui
        for layout in self.layouts():
            self.assertEqual(set(app.model_menu.choices), set(app.available_models.values()))
            self.check_width(app.modelbox, app.available_models.values())
            for key, name in app.available_models.items():
                self.choose(app.model_menu, name)
                self.window.update_idletasks()
                methods = tuple(m for _, group in method_groups(key) for m in group)
                self.assertEqual(tuple(app.method_menu.choices), tuple(methods))
                for method in methods:
                    menu, index = app.method_menu.choices[method]
                    label = tr(METHOD_NAMES[method])
                    self.assertEqual(menu.entrycget(index, 'label'), label)
                    self.choose(app.method_menu, method)
                    self.assertEqual(app.state()['method'], method)
                    self.assertEqual(app.method_display.get(), label)
                self.check_width(app.methodbox, (tr(METHOD_NAMES[m]) for m in methods))
            self.choose(app.profile_menu, preset_key('Standard'))
            self.choose(app.method_menu, ULTIMATE)
            self.window.update()
            for button, menu in ((app.upbox, app.up_menu), (app.final_box, app.final_menu)):
                self.assertTrue(button.winfo_ismapped())
                self.assertEqual(set(menu.choices), {'Lanczos', *app.available_upscalers.values()})
                for label in menu.choices:
                    self.choose(menu, label)
                    self.window.update_idletasks()
                    self.assertEqual(button.cget('text'), label)
                    self.assertGreaterEqual(button.winfo_width(), button.winfo_reqwidth(), (layout, label))
            self.capture(self.window, 'methods-' + layout)

    def test_preset_menu(self):
        for layout in self.layouts():
            for name, state in BUILTIN_PRESETS.items():
                key = preset_key(name)
                menu, index = self.ui.profile_menu.choices[key]
                self.assertEqual(menu.entrycget(index, 'label'), tr(name))
                self.choose(self.ui.profile_menu, key)
                self.window.update()
                self.assertEqual(self.ui.profile.get(), key)
                self.assertEqual(self.ui.state(), state)
            self.capture(self.window, 'presets-' + layout)

    def test_assistant_fields(self):
        self.ui.open_assistant()
        assistant = self.ui.assistant
        for size in ('480x420', '820x680'):
            assistant.geometry(size + '+0+0')
            self.window.update()
            for field, bar in ((assistant.chat, assistant.chat_scroll), (assistant.entry, assistant.entry_scroll)):
                self.assertTrue(field.winfo_ismapped() and bar.winfo_ismapped())
                self.assertEqual(field.winfo_rootx() + field.winfo_width(), bar.winfo_rootx())
                self.assertEqual((field.winfo_rooty(), field.winfo_height()),
                                 (bar.winfo_rooty(), bar.winfo_height()))
            self.assertEqual(assistant.chat.winfo_rootx(), assistant.entry.winfo_rootx())
            self.assertEqual(assistant.chat_scroll.winfo_rootx(), assistant.entry_scroll.winfo_rootx())
            self.assertEqual(str(assistant.chat['state']), 'disabled')
            self.assertEqual(str(assistant.entry['state']), 'normal')
            self.capture(assistant, 'assistant-fields-' + size)
