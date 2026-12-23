"""Regression checks through the same Tk menus used in the Windows build."""
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
import unittest
from unittest.mock import patch

from app import App, WORK_SIZE
from builtin_presets import preset_key
from controls_help import GUIDE_COLUMNS
from dreamhild_workflows import BASE_METHODS, MODELS, ULTIMATE, methods_for
from language import tr
from preset_files import change_file
import upscale_sizes as sizes


class AuditControls(unittest.TestCase):
    def setUp(self):
        try:
            self.window = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(self.window.destroy)
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch('app.ROOT', self.root))
        self.enterContext(patch('prompt_assistant.ROOT', self.root))
        change_file(self.root/'presets', 'Defekt', {'method': []}, existing=False)
        self.ui = App(self.window)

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
