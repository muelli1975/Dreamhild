"""Measure the live sidebar on either side of its vertical scrolling threshold."""
import os
from pathlib import Path
import sys
import tkinter as tk
from tkinter import ttk
import unittest
from offline import OfflineTestCase
from unittest.mock import patch
from tk_helpers import destroy_root
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/dreamhild'))

from app import App
from dreamhild_workflows import PROCEDURES, SD15_PIXEL


def right(widget):
    return widget.winfo_rootx() + widget.winfo_width()


@unittest.skipUnless(sys.platform in ('win32', 'darwin') or os.getenv('DISPLAY'), 'GUI display required')
class SidebarLayoutTest(OfflineTestCase):
    def test_sidebar_edges_and_scroll_transition(self):
        with TemporaryDirectory() as temp, patch('app.ROOT', Path(temp)), patch('language._current', 'de'):
            win = tk.Tk()
            self.addCleanup(destroy_root, win)
            if scale := os.getenv('DREAMHILD_TEST_DPI'):
                win.tk.call('tk', 'scaling', float(scale) / 72)
            app = App(win)
            panel = app.soft_stop.master.master
            canvas = next(w for w in panel.winfo_children() if isinstance(w, tk.Canvas))
            bar = next(w for w in panel.winfo_children() if isinstance(w, ttk.Scrollbar))
            form, = canvas.winfo_children()
            body = panel.master
            body_pack = body.pack_info()
            # Also exercise a tall window when the CI desktop is smaller.
            win.maxsize(3000, 2200)
            for language in ('de', 'en'):
                app.change_language(language)
                for method in (PROCEDURES[0], SD15_PIXEL):
                    with self.subTest(language=language, method=method):
                        app.restore(dict(model='dream', method=method, size='768 × 512',
                                         height='2160 px Höhe'))
                        win.geometry('1550x1200+0+0')
                        win.update()
                        threshold = win.winfo_height() - canvas.winfo_height() + form.winfo_reqheight()
                        panel_width = panel.winfo_width()
                        preview_x = app.canvas.winfo_rootx()
                        for height in (threshold, threshold - 1, max(win.minsize()[1], threshold - 90), threshold):
                            win.geometry(f'1550x{height}+0+0')
                            win.update()
                            missing = height - win.winfo_height()
                            if missing > 0:
                                # Cocoa caps the window at the runner's desktop height.
                                # Give its real content frame the requested viewport.
                                body.place(x=body.winfo_x(), y=body.winfo_y(), relwidth=1,
                                           height=body.winfo_height() + missing)
                                win.update()
                            visible = height < threshold
                            self.assertEqual(canvas.winfo_height(), form.winfo_reqheight() + height - threshold)
                            self.assertEqual(bool(bar.winfo_ismapped()), visible)
                            self.assertEqual(panel.winfo_width(), panel_width)
                            self.assertEqual(app.canvas.winfo_rootx(), preview_x)
                            self.assertEqual(app.modelbox.winfo_rootx(), app.start.winfo_rootx())
                            for control in (app.modelbox, app.methodbox, app.prompt):
                                self.assertEqual(right(control), bar.winfo_rootx() if visible else right(app.soft_stop))
                            if visible:
                                self.assertEqual(right(bar), right(app.soft_stop))
                                canvas.yview_moveto(1)
                                win.update()
                                self.assertGreater(canvas.yview()[0], 0)
                                self.assertAlmostEqual(canvas.yview()[1], 1)
                            else:
                                self.assertEqual(canvas.yview(), (0, 1))
                            if missing > 0:
                                body.pack(**body_pack)
                                win.update()
                        print(f'{language} {method}: sidebar {panel_width} px, '
                              f'first height without scrollbar {threshold} px', flush=True)


if __name__ == '__main__':
    unittest.main()
