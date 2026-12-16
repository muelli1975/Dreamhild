"""Regression for a busy history endpoint delaying live progress."""
import io
import json
import struct
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import Mock, patch
from urllib.error import URLError

from PIL import Image
import websocket

from engine import Engine


class RenderProgress(TestCase):
    def test_slow_history_does_not_stop_sampler_events_or_preview(self):
        task = 'render-task'
        def notice(kind, **data):
            return json.dumps({'type': kind, 'data': dict(prompt_id=task, **data)})
        graph = {
            '1': {'class_type': 'CheckpointLoaderSimple', 'inputs': {}},
            '6': {'class_type': 'KSampler', 'inputs': {}},
            '99': {'class_type': 'SaveImage', 'inputs': {}},
        }
        frame = io.BytesIO()
        Image.new('RGB', (16, 8)).save(frame, format='PNG')
        preview_frame = struct.pack('>II', 1, 2) + frame.getvalue()

        for timeout in (TimeoutError(), URLError(TimeoutError())):
            with self.subTest(timeout=type(timeout).__name__), TemporaryDirectory() as folder:
                engine = Engine()
                engine.tempout = Path(folder)
                source = engine.tempout / 'result.png'
                Image.new('RGB', (16, 8)).save(source)
                engine.wsurl = 'ws://localhost/ws'
                engine.process = Mock()
                engine.process.poll.return_value = None
                engine.definitions = {n['class_type']: {} for n in graph.values()}
                socket = Mock()
                socket.recv.side_effect = [
                    notice('executing', node='1'),
                    websocket.WebSocketTimeoutException(),
                    notice('progress', node=6, value=10, max=30),
                    preview_frame,
                    notice('progress', node=6, value=30, max=30),
                    notice('execution_success'),
                ]
                status, preview = Mock(), Mock()
                history = {task: {'status': {'status_str': 'success'},
                           'outputs': {'99': {'images': [{'filename': source.name}]}}}}
                def api(path, body=None, timeout=12):
                    if path == '/prompt':
                        return {'prompt_id': task}
                    self.assertEqual(path, '/history/' + task)
                    if timeout == 0.4:
                        self.assertEqual(socket.recv.call_count, 2)
                        raise timeout_error
                    self.assertEqual(timeout, 12)
                    self.assertEqual(socket.recv.call_count, 6)
                    return history
                timeout_error = timeout
                with patch('engine.websocket.create_connection', return_value=socket), \
                     patch('engine.editable_workflow', return_value={}), \
                     patch('engine.save_png', return_value='result.png'), \
                     patch.object(engine, 'api', side_effect=api):
                    out, _ = engine.render(graph, {'checkpoint': 'Pony Realism'}, folder,
                                           status, preview, Event())
                self.assertEqual(out, 'result.png')
                self.assertTrue(any('Schritt 10 von 30' in c.args[0]
                                    for c in status.call_args_list))
                self.assertTrue(any('Schritt 30 von 30' in c.args[0]
                                    for c in status.call_args_list))
                preview.assert_called_once()
                self.assertEqual(preview.call_args.args[0].size, (16, 8))
                socket.close.assert_called_once()
