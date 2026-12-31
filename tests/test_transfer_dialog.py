import hashlib
from io import BytesIO
from pathlib import Path
import tempfile
from threading import Event
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
from offline import OfflineTestCase
from unittest.mock import patch
from tk_helpers import check_disposal, destroy_root

import language
from preload_models import ModelDownloads
import storage


class TransferTests(OfflineTestCase):
    def test_request_overlaps_local_verification(self):
        received, checking = Event(), Event()
        payload = b'transfer payload'

        def respond(request, **kwargs):
            self.assertEqual(request.full_url, 'https://fixture.invalid/model')
            received.set()
            self.assertTrue(checking.wait(10))
            response = BytesIO(payload)
            response.status = 200
            return response

        with tempfile.TemporaryDirectory() as temp, patch.object(storage, 'urlopen', side_effect=respond) as get:
            root = Path(temp)
            existing = root/'existing.bin'
            existing.write_bytes(b'local file')
            digest = lambda data: hashlib.sha256(data).hexdigest()
            specs = [dict(path=existing.name, size=10, sha256=digest(existing.read_bytes())),
                     dict(path='missing.bin', size=len(payload), sha256=digest(payload),
                          url='https://fixture.invalid/model')]
            with patch.object(storage, 'ROOT', root), patch.dict(storage.CAT, test=specs):
                store = storage.Store(lambda _: None, Event())
                verify = store.verify
                def check(path, spec):
                    if path == existing:
                        checking.set()
                        self.assertTrue(received.wait(10))
                    return verify(path, spec)
                with patch.object(store, 'verify', check):
                    with store.queue_missing(['test'], {'missing.bin': len(payload)}):
                        self.assertEqual(store.ensure('test'), [existing, root/'missing.bin'])
                self.assertEqual((root/'missing.bin').read_bytes(), payload)
            get.assert_called_once()

    def test_consent_survives_queue_shutdown(self):
        from concurrent.futures import ThreadPoolExecutor
        entered, exiting = Event(), Event()
        budgets = []
        class Pool(ThreadPoolExecutor):
            def shutdown(self, *args, **kwargs):
                exiting.set()
                super().shutdown(*args, **kwargs)
        with tempfile.TemporaryDirectory() as temp, patch.object(storage, 'ROOT', Path(temp)):
            store = storage.Store(lambda _: None, Event())
            def wait_on_owner(*args, **kwargs):
                entered.set()
                if exiting.wait(5):
                    budgets.append(store.budget)
            specs = [dict(path='missing.bin', size=10)]
            with (patch.dict(storage.CAT, test=specs), patch.object(storage, 'ThreadPoolExecutor', Pool),
                  patch.object(store, '_ensure_file', wait_on_owner)):
                with self.assertRaisesRegex(ValueError, 'local read failed'):
                    with store.queue_missing(['test'], {}):
                        self.assertTrue(entered.wait(5))
                        raise ValueError('local read failed')
            self.assertEqual(budgets, [{}])
            self.assertIsNone(store.budget)

    @patch('language._current', 'de')
    def test_progress_geometry(self):
        root = tk.Tk()
        check_disposal(self, root)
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
            destroy_root(root)
