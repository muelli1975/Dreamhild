"""Run threaded transfer checks in a fresh interpreter, independent of Tk displays."""
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import tempfile
from threading import Event, Thread
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import storage


class TransferOrderTests(unittest.TestCase):
    def test_request_overlaps_local_verification(self):
        received = Event()
        checking = Event()
        payload = b'transfer payload'
        class Server(BaseHTTPRequestHandler):
            def do_GET(self):
                received.set()
                if not checking.wait(10):
                    self.send_error(500)
                    return
                self.send_response(200)
                self.send_header('Content-Length', str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *_):
                pass

        with tempfile.TemporaryDirectory() as temp, ThreadingHTTPServer(('127.0.0.1', 0), Server) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.shutdown)
            root = Path(temp)
            existing = root/'existing.bin'
            existing.write_bytes(b'local file')
            digest = lambda data: hashlib.sha256(data).hexdigest()
            specs = [dict(path=existing.name, size=10, sha256=digest(existing.read_bytes())),
                     dict(path='missing.bin', size=len(payload), sha256=digest(payload),
                          url=f'http://127.0.0.1:{server.server_port}/model')]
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
            server.shutdown()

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


if __name__ == '__main__':
    unittest.main()
