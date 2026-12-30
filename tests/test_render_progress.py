"""Regression for a busy history endpoint delaying live progress."""
import io
import json
import struct
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from offline import OfflineTestCase
from unittest.mock import Mock, patch
from urllib.error import URLError

from PIL import Image
import websocket

from engine import Engine, stage_label


class RenderProgress(OfflineTestCase):
    def test_upscale_phase_names_follow_the_executing_model(self):
        from storage import CAT
        from upscalers import UPSCALERS
        for key, label in UPSCALERS.items():
            for spec in CAT.get(key, ()):
                path = Path(spec['path'])
                if path.parent != Path('models/upscale_models'):
                    continue
                graph = {'20': {'class_type': 'UpscaleModelLoader', 'inputs': {'model_name': path.name}},
                         '21': {'class_type': 'ImageUpscaleWithModel', 'inputs': {'upscale_model': ['20', 0]}}}
                for lang, expected in [('de', f'Bild wird mit {label} hochskaliert'), ('en', f'Upscaling with {label}')]:
                    with self.subTest(key=key, lang=lang), patch('language._current', lang):
                        self.assertEqual(stage_label('21', graph['21'], {}, graph), expected)

    def test_tile_progress_uses_backend_grid_and_resets_between_nodes(self):
        def event(kind, node, **fields):
            return json.dumps(dict(type=kind, data=dict(prompt_id='task', node=node, **fields)))

        graph = {key: {'class_type': kind, 'inputs': {}} for key, kind in
                 [('47', 'UltimateSDUpscale'), ('52', 'KSampler'), ('64', 'VAEEncodeTiled'), ('99', 'SaveImage')]}
        graph['52']['inputs']['steps'] = 4
        engine = Engine()
        engine.process = Mock()
        engine.process.poll.return_value = None
        engine.wsurl = 'ws://localhost/ws'
        engine.definitions = {n['class_type']: {} for n in graph.values()}
        socket = Mock()
        socket.recv.side_effect = [
            event('executing', '47'), event('progress', '47', value=1, max=3),
            event('dreamhild_redraw_tile', '47', tile=1, tiles=2),
            event('progress', '47', value=2, max=2),
            event('dreamhild_redraw_tile', '47', tile=2, tiles=2),
            event('progress', '47', value=1, max=2), event('progress', '47', value=1, max=2),
            event('executing', '64'), event('progress', '64', value=2, max=8),
            event('execution_success', '99'),
        ]
        history = {'task': {'status': {'status_str': 'success'},
                            'outputs': {'99': {'images': [{'filename': 'sample.png'}]}}}}
        with TemporaryDirectory() as folder, patch('engine.websocket.create_connection', return_value=socket), \
                patch('engine.editable_workflow', return_value={}), patch('engine.save_png'), \
                patch.object(engine, 'api', side_effect=[{'prompt_id': 'task'}, history]), patch('language._current', 'de'):
            engine.tempout = Path(folder)
            Image.new('RGB', (8, 8)).save(engine.tempout/'sample.png')
            status = Mock()
            engine.render(graph, {}, folder, status, Mock(), Event())
            status.assert_any_call('Bild wird hochskaliert · Kachel 1 von 3', 100 / 3)
            status.assert_any_call('Kachel 2 von 2 wird verfeinert', 50)
            status.assert_any_call('Kachel 2 von 2 · Schritt 1 von 2', 75)
            status.assert_any_call('Bild wird kachelweise kodiert · Kachel 2 von 8', 25)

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

        from itertools import product
        for lang, timeout in product(('de', 'en'), (TimeoutError(), URLError(TimeoutError()))):
            with (self.subTest(language=lang, timeout=type(timeout).__name__),
                  patch('language._current', lang), TemporaryDirectory() as folder):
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
                for value in (10, 30):
                    text = f'Schritt {value} von 30' if lang == 'de' else f'step {value} of 30'
                    self.assertTrue(any(text in c.args[0] for c in status.call_args_list), text)
                preview.assert_called_once()
                self.assertEqual(preview.call_args.args[0].size, (16, 8))
                socket.close.assert_called_once()
