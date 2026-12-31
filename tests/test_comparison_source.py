"""Exercise the comparison picker and the ordinary result selector together."""
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import ttk
from offline import OfflineTestCase
from unittest.mock import patch
from tk_helpers import destroy_root

from PIL import Image
from app import App
import ui_standard as ui
from language import tr
from dreamhild_workflows import SIGNATURE, SD15_PIXEL
from test_groups import make_base, make_variant


class ComparisonSource(OfflineTestCase):
    def test_select_independent_images_and_preserve_layout(self):
        try:
            window = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(destroy_root, window)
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
                        opener = app.open_image_button
                        self.assertEqual(caption.winfo_rootx() + caption.winfo_width() + app.px(ui.GAP_CONTROL), opener.winfo_rootx())
                        self.assertLess(abs((caption.winfo_rooty()+caption.winfo_height()/2)
                                            - (opener.winfo_rooty()+opener.winfo_height()/2)), 2)
                        self.assertGreaterEqual(caption.winfo_rootx(), app.canvas.winfo_rootx())
                        self.assertEqual((app.reference_button.winfo_width(), app.canvas.winfo_geometry()), geometry)
                    app.canvas.set_zoom(True)
                    app.canvas.divider = .37
                    choose(1)
                    self.assertIn('Signature', app.reference_menu.entrycget(1, 'label'))
                    self.assertEqual(app.reference_title,app.reference_menu.entrycget(1,'label'))
                    self.assertEqual(app.variant[0], second)
                    self.assertEqual(app.canvas.left.getpixel((0,0)), (255,0,0))
                    self.assertEqual(app.canvas.right.getpixel((0,0)), (0,128,0))
                    self.assertEqual((app.reference_button.winfo_width(),app.canvas.winfo_geometry()),geometry)
                    app.fill_reference_menu()
                    self.assertEqual(app.reference_menu.entrycget(2,'state'), 'normal')
                    choose(2)
                    self.assertEqual(app.reference_index,2)
                    self.assertFalse(app.canvas.comparing)
                    self.assertEqual(app.compare_title.cget('text'),'')
                    app.look_controls.enabled.set(True)
                    app.look_controls.refresh()
                    self.assertTrue(app.canvas.comparing)
                    self.assertEqual(app.compare_title.cget('text'),tr('LUT-Vorschau'))
                    strength = app.look_controls.strength.get()
                    app.look_controls.strength.set(0)
                    app.look_controls.refresh()
                    self.assertFalse(app.canvas.comparing)
                    app.look_controls.strength.set(strength)
                    app.look_controls.enabled.set(False)
                    app.look_controls.refresh()
                    self.assertFalse(app.canvas.comparing)
                    app.history.current(0)
                    app.select_variant()
                    app.fill_reference_menu()
                    self.assertEqual(app.reference_menu.entrycget(0,'state'), 'normal')
                    self.assertIs(app.canvas.right,app.base_image)
                    choose('')
                    self.assertIsNone(app.reference_index)
                    self.assertFalse(app.canvas.comparing)
                    app.look_controls.enabled.set(True)
                    app.look_controls.refresh()
                    self.assertTrue(app.canvas.comparing)
                    choose(2)
                    choose('')
                    self.assertTrue(app.canvas.comparing)
                    app.look_controls.enabled.set(False)
                    app.look_controls.refresh()
                    self.assertFalse(app.canvas.comparing)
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
            def live_preview():
                app.events.put(('preview',(Image.new('RGB',(16,12)),(128,96))))
                app.drain()
                window.update_idletasks()
                self.assertEqual(app.view_title.cget('text'),tr('Vorschau'))
                self.assertFalse(app.reference_button.winfo_ismapped())
                self.assertEqual(app.history.get(),'')
                self.assertEqual(app.caption.get(),'')
                self.assertTrue(app.info_button.instate(['disabled']))

            app.busy = True
            live_preview()
            app.events.put(('done','Gestoppt'))
            app.drain()
            window.update_idletasks()
            self.assertEqual(app.history.current(),3)
            self.assertTrue(app.reference_button.winfo_ismapped())
            self.assertEqual(app.reference_index,2)
            self.assertTrue(app.canvas.comparing)
            app.busy = True
            live_preview()
            new_base = make_base(Path(temp), seed=12)
            app.accept_base((new_base, dict(app.base[1], seed=12), 1.0), Image.new('RGB',(128,96)))
            window.update_idletasks()
            self.assertEqual(app.history.get(),'Base')
            self.assertEqual(app.view_title.cget('text'),'Base')
            self.assertTrue(app.info_button.instate(['!disabled']))
            app.busy = False
            open_image(new_base)
            self.assertIsNone(app.reference_image)
            self.assertFalse(app.reference_button.winfo_ismapped())
            self.assertIs(app.canvas.left, app.base_image)
            from dreamhild_workflows import LATENT_TWO_PASS, UPSCALERS
            new_base = make_base(Path(temp), key='jug', seed=13)
            detailed = make_variant(new_base, method=LATENT_TWO_PASS, detail=True, final_upscaler='seedvr')
            other = make_variant(new_base, method=LATENT_TWO_PASS, final_upscaler='ultra')
            open_image(other)
            for lang in ('de','en'):
                app.change_language(lang)
                choose(1)
                name = app.reference_menu.entrycget(1, 'label')
                self.assertEqual(app.results[1][1][0], detailed)
                self.assertEqual(app.reference_title, name)
                app.history.current(1)
                app.select_variant()
                self.assertEqual(app.history.title, name)
                self.assertIn(tr('Gesichter und Hände'), name)
                self.assertIn(UPSCALERS['seedvr'], name)
                probe = ttk.Menubutton(window, text=name, width=0, style=app.prompts_button.cget('style'))
                window.geometry(f'{window.minsize()[0]}x740')
                window.update()
                compact = app.reference_button.winfo_width()
                if compact < probe.winfo_reqwidth():
                    visible = app.reference_button.cget('text')
                    self.assertTrue(visible.endswith('…'))
                    self.assertTrue(name.startswith(visible[:-1]))
                self.assertEqual(app.reference_menu.entrycget(1,'label'),name)
                self.assertEqual(app.history['values'][1], name)
                if app.history.text_font.measure(name) > app.history.winfo_width() - app.history.inset:
                    self.assertTrue(app.history.get().endswith('…'))
                    self.assertTrue(name.startswith(app.history.get()[:-1]))
                self.assertEqual(app.history.current(), 1)
                # Posting must retain the real index even when the closed field
                # contains only its shortened display text.
                if window.tk.call('tk','windowingsystem') != 'aqua':
                    combo = str(app.history)
                    window.tk.call('ttk::combobox::Post',combo)
                    lb = window.tk.call('ttk::combobox::PopdownWindow',combo) + '.f.l'
                    self.assertEqual(window.tk.call(lb,'get',1),name)
                    self.assertEqual(tuple(map(int,window.tk.call(lb,'curselection'))),(1,))
                    window.tk.call('ttk::combobox::Unpost',combo)
                    window.tk.call('ttk::combobox::SelectEntry',combo,2)
                    window.update()
                    self.assertEqual(app.variant[0],other)
                    self.assertEqual(app.history.current(),2)
                    app.history.current(1)
                    app.select_variant()
                window.geometry(f'{window.winfo_screenwidth()}x740+0+0')
                window.update()
                self.assertGreater(app.reference_button.winfo_width(), compact)
                if app.canvas.winfo_width() >= probe.winfo_reqwidth() + app.export_button.winfo_reqwidth() + app.open_image_button.master.winfo_reqwidth() + 4:
                    self.assertGreaterEqual(app.reference_button.winfo_width(), probe.winfo_reqwidth())
                    self.assertEqual(app.reference_button.cget('text'), name)
                if app.history.text_font.measure(name) <= app.history.winfo_width() - app.history.inset:
                    self.assertEqual(app.history.get(),name)
                probe.destroy()
            app.engine.stop()
