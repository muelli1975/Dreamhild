"""Measure the rendered information symbol alongside the zoom control."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from PIL import Image

from app import App


@unittest.skipUnless(sys.platform == 'win32', 'Checks the Windows symbol font and rendering')
class InfoButton(unittest.TestCase):
    def test_symbol_at_desktop_scales(self):
        from ui_review import snapshot

        self.enterContext(patch('language._current', 'de'))
        for scale in (1, 1.5):
            with self.subTest(scale=scale), TemporaryDirectory() as tmp, patch('app.ROOT', Path(tmp)):
                window = tk.Tk()
                try:
                    window.tk.call('tk', 'scaling', scale * 96 / 72)
                    app = App(window)
                    window.geometry("1100x720+0+0")
                    window.update()
                    button = app.info_button
                    style = ttk.Style(window)
                    style.configure('Previous.Input.TButton', font=('Segoe UI Symbol', 12),
                                    anchor='center', padding=(5, 0))

                    def measure(button_style, state, threshold):
                        button.configure(style=button_style, state=state)
                        window.update()
                        path = Path(tmp)/'window.png'
                        snapshot(window, path)
                        x = button.winfo_rootx() - window.winfo_rootx()
                        y = button.winfo_rooty() - window.winfo_rooty()
                        w, h = button.winfo_width(), button.winfo_height()
                        with Image.open(path) as image:
                            inside = image.crop((x+2, y+2, x+w-2, y+h-2)).convert('L')
                        box = inside.point(lambda v: 255 if v >= threshold else 0).getbbox()
                        self.assertIsNotNone(box, (button_style, state, scale))
                        l, t, r, b = box
                        return r-l, b-t, (l+2, t+2, w-r-2, h-b-2)

                    for state, threshold in [('normal', 110), ('disabled', 66)]:
                        old_w, old_h, _ = measure('Previous.Input.TButton', state, threshold)
                        w, h, margins = measure('ResultInfo.Input.TButton', state, threshold)
                        print(f'Info {scale:.0%} {state}: {old_w}x{old_h} -> {w}x{h}, margins {margins}, '
                              f'button heights {button.winfo_height()}/{app.zoom_button.winfo_height()}', flush=True)
                        self.assertGreaterEqual(w, old_w * 1.2)
                        self.assertGreaterEqual(h, old_h * 1.2)
                        self.assertGreaterEqual(min(margins), 2)
                        left, top, right, bottom = margins
                        self.assertLessEqual(abs(left-right), 2 * scale)
                        self.assertLessEqual(abs(top-bottom), 2 * scale)
                        self.assertEqual(button.winfo_height(), app.zoom_button.winfo_height())
                finally:
                    window.destroy()
