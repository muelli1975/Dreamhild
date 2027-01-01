"""Measure the rendered information symbol alongside the zoom control."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import tkinter as tk
import unittest
from offline import OfflineTestCase
from unittest.mock import patch
from tk_helpers import destroy_root

from PIL import ImageGrab

from app import App, info_symbol
from theme import TEXT, DISABLED


class InfoGeometry(OfflineTestCase):
    def test_ring_and_stem_scale_together_and_only_the_color_changes(self):
        for size in (18, 22, 23, 27, 36):
            active, disabled = (info_symbol(size, ink) for ink in (TEXT, DISABLED))
            self.assertEqual(active.size, (size, size))
            self.assertNotEqual(active.tobytes(), disabled.tobytes())
            alpha = active.getchannel('A')
            self.assertEqual(alpha.tobytes(), disabled.getchannel('A').tobytes())
            mid = size // 2
            for y in (1, round(size * .28), round(size * .60), size - 2):
                self.assertGreater(alpha.getpixel((mid, y)), 100)
            self.assertLess(alpha.getpixel((size // 4, mid)), 15)
            self.assertLess(alpha.getpixel((0, 0)), 15)


@unittest.skipUnless(sys.platform == 'win32', 'Checks the Windows button rendering')
class InfoButton(OfflineTestCase):
    def test_symbol_at_desktop_scales(self):
        self.enterContext(patch('language._current', 'de'))
        for scale in (1, 1.25, 1.5):
            with self.subTest(scale=scale), TemporaryDirectory() as tmp, patch('app.ROOT', Path(tmp)):
                window = tk.Tk()
                try:
                    window._display_dpi = round(96 * scale)
                    window.tk.call('tk', 'scaling', scale * 96 / 72)
                    # The desktop sweep separately verifies actual Windows DPI.
                    # Keep sync_dpi from replacing this test's simulated scale.
                    with patch('windows_dpi.sync_dpi'):
                        app = App(window)
                    self.assertEqual(window._display_dpi, round(96 * scale))
                    window.geometry("1100x720+0+0")
                    window.update()
                    button = app.info_button
                    self.assertEqual(button.cget('text'), '')

                    def measure(state, threshold):
                        button.configure(state=state)
                        window.update()
                        x, y = button.winfo_rootx(), button.winfo_rooty()
                        w, h = button.winfo_width(), button.winfo_height()
                        inside = ImageGrab.grab((x+2, y+2, x+w-2, y+h-2), all_screens=True).convert('L')
                        box = inside.point(lambda v: 255 if v >= threshold else 0).getbbox()
                        self.assertIsNotNone(box, (button.cget('style'), state, scale))
                        l, t, r, b = box
                        return r-l, b-t, (l+2, t+2, w-r-2, h-b-2)

                    for state, threshold in [('normal', 110), ('disabled', 66)]:
                        w, h, margins = measure(state, threshold)
                        for extent in (w, h):
                            self.assertLessEqual(abs(extent-round(18*scale)), 2)
                        self.assertGreaterEqual(min(margins), 2)
                        left, top, right, bottom = margins
                        self.assertLessEqual(abs(left-right), 2 * scale)
                        self.assertLessEqual(abs(top-bottom), 2 * scale)
                        self.assertEqual(button.winfo_height(), app.zoom_button.winfo_height())
                        self.assertEqual(button.winfo_height(), app.fit_button.winfo_height())
                finally:
                    destroy_root(window)
