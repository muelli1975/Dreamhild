"""Exercise the comparison picker and the ordinary result selector together."""
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from PIL import Image
from app import App
from language import tr
from dreamhild_workflows import SIGNATURE, SD15_PIXEL
from test_groups import make_base, make_variant


class ComparisonSource(unittest.TestCase):
    def test_select_independent_images_and_preserve_layout(self):
        try:
            window = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(window.destroy)
        with (TemporaryDirectory() as temp, patch('app.ROOT', Path(temp)),
              patch('prompt_assistant.ROOT', Path(temp)), patch('language._current', 'de')):
            app = App(window)
            def open_image(path):
                with patch('app.filedialog.askopenfilename', return_value=str(path)):
                    app.open_base()
                window.update()

            def choose(index):
                app.fill_reference_menu()
                app.reference_menu.invoke(app.reference_menu.choices[str(index)][1])
                window.update()

            base = make_base(Path(temp))
            first = make_variant(base, method=SIGNATURE)
            open_image(first)
            self.assertFalse(app.reference_button.winfo_ismapped())
            second = make_variant(base, method=SD15_PIXEL, upscaler='ultra')
            Image.new('RGB', (128,96), 'green').save(second)
            open_image(second)
            for lang in ('de', 'en'):
                app.change_language(lang)
                for width in (window.minsize()[0],1280):
                    window.geometry(f'{width}x740')
                    window.update()
                    self.assertTrue(app.reference_button.winfo_ismapped())
                    self.assertEqual(app.reference_button.cget('style'),app.prompts_button.cget('style'))
                    probe = ttk.Menubutton(window, style=app.prompts_button.cget('style'), width=0,
                                           text='99999 · LCM · Hires Fix · Upscaler')
                    self.assertGreaterEqual(app.reference_button.winfo_width(), probe.winfo_reqwidth())
                    probe.destroy()
                    geometry = app.reference_button.winfo_width(), app.canvas.winfo_geometry()
                    for active in (False, True, False):
                        app.look_controls.enabled.set(active)
                        app.look_controls.refresh()
                        window.update()
                        caption = app.compare_title
                        self.assertEqual(caption.cget('text'), tr('LUT-Vorschau' if active else 'Variante'))
                        self.assertEqual(caption.winfo_rootx() + caption.winfo_width(),
                                         app.canvas.winfo_rootx() + app.canvas.winfo_width())
                        self.assertGreaterEqual(caption.winfo_rootx(),
                                                app.export_button.winfo_rootx() + app.export_button.winfo_width())
                        self.assertEqual((app.reference_button.winfo_width(), app.canvas.winfo_geometry()), geometry)
                    app.canvas.set_zoom(True)
                    app.canvas.divider = .37
                    choose(1)
                    self.assertIn('Signature', app.reference_menu.entrycget(1, 'label'))
                    self.assertEqual(app.reference_button.cget('text'), '01 · Hires Fix · Signature')
                    self.assertEqual(app.variant[0], second)
                    self.assertEqual(app.canvas.left.getpixel((0,0)), (255,0,0))
                    self.assertEqual(app.canvas.right.getpixel((0,0)), (0,128,0))
                    self.assertEqual((app.reference_button.winfo_width(),app.canvas.winfo_geometry()),geometry)
                    app.history.current(0)
                    app.select_variant()
                    self.assertIs(app.canvas.right,app.base_image)
                    self.assertEqual(app.canvas.left.getpixel((0,0)), (255,0,0))
                    app.history.current(2)
                    app.select_variant()
                    self.assertTrue(app.canvas.actual)
                    self.assertEqual(app.canvas.divider,.37)
                    choose('')
                    self.assertIs(app.canvas.left,app.base_image)
            # A newly generated variant keeps the ordinary result label while the
            # comparison menu uses its on-disk number, including gaps in the series.
            fresh = make_variant(base, method=SD15_PIXEL, upscaler='ultra')
            numbered = fresh.with_name(fresh.name.replace('_03_', '_07_'))
            fresh.rename(numbered)
            recipe = dict(app.results[2][1][1])
            recipe.pop('file_number')
            with Image.open(numbered) as source:
                app.accept_variant((numbered, recipe, 1.0), source.copy())
            self.assertFalse(app.history['values'][3].startswith('07 · '))
            self.assertEqual(app.reference_variants()[3], 7)
            app.fill_reference_menu()
            self.assertTrue(app.reference_menu.entrycget(3, 'label').startswith('07 · '))
            choose(2)
            open_image(make_base(Path(temp), seed=12))
            self.assertIsNone(app.reference_image)
            self.assertFalse(app.reference_button.winfo_ismapped())
            self.assertIs(app.canvas.left, app.base_image)
            app.engine.stop()
