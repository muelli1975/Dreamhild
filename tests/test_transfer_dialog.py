from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import language
from preload_models import ModelDownloads


class TransferTests(unittest.TestCase):
    def test_transfer_order_and_consent(self):
        # A previous GUI test may still own Tcl objects. Exercise the threaded
        # downloader in its own process so those objects stay on the Tk thread.
        subprocess.run([sys.executable, Path(__file__).with_name('check_transfer_order.py')], check=True, timeout=60)

    def test_progress_geometry(self):
        root = tk.Tk()
        try:
            for locale in ('de', 'en'):
                language.configure_language(locale)
                for scale in (1, 1.5):
                    root.tk.call('tk', 'scaling', scale*96/72)
                    app = SimpleNamespace(win=root, preload_button=ttk.Button(root))
                    dl = ModelDownloads(app)
                    with patch('preload_models.Thread'):
                        dl.begin(('test',))
                    w = dl.window
                    sizes = []
                    for text in ('short.bin', 'model_component_'*20+'.safetensors', 'short.bin'):
                        dl.events.put(('status',text))
                        dl.tick()
                        root.update()
                        sizes.append((w.winfo_width(), w.winfo_height(), dl.stop.winfo_rootx(),
                                      dl.stop.winfo_rooty(), dl.bar.winfo_rooty()))
                        self.assertEqual(dl.detail.full_text, text)
                    self.assertEqual(sizes, [sizes[0]]*3)
                    self.assertLess(dl.hide.winfo_rootx(), dl.stop.winfo_rootx())
                    dl.dismiss()
                    self.assertEqual(w.state(), 'withdrawn')
                    self.assertFalse(dl.cancel.is_set())
                    dl.abort()
                    self.assertTrue(dl.cancel.is_set())
                    w.destroy()
        finally:
            root.destroy()
