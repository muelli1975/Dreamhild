from contextlib import nullcontext
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from offline import OfflineTestCase
from unittest.mock import Mock, patch

import storage
from app import App, processing_settings
from engine import Engine
from preload_models import inspect_files
from storage import AMD, CPU, NVIDIA, RUNTIMES, Store, runtime_root


class ComputeTests(OfflineTestCase):
    def test_processing_keys_never_override_shared_editors(self):
        for saved in (None, 'bad', {'gpu':1}, {'other':{}}):
            self.assertEqual(processing_settings({'processing_by_compute':saved}), {})
        values = {'cpu':{'method':'Base', 'height':[], 'prompt':'old', 'negative':'old', 'model':'old'}}
        self.assertEqual(processing_settings({'processing_by_compute':values}), {'cpu':{'method':'Base'}})

    def test_only_amd_needs_another_archive(self):
        with TemporaryDirectory() as d, patch('storage.ROOT',Path(d)):
            self.assertEqual(RUNTIMES[CPU],RUNTIMES[NVIDIA])
            self.assertNotEqual(RUNTIMES[AMD],RUNTIMES[NVIDIA])
            root = runtime_root(RUNTIMES[CPU])
            for name in ('python_embeded/python.exe','ComfyUI/main.py','.dreamhild-v1'):
                f=root/name
                f.parent.mkdir(parents=True,exist_ok=True)
                f.touch()
            self.assertEqual(inspect_files(RUNTIMES[NVIDIA],Event()),{})
            self.assertEqual(inspect_files(RUNTIMES[CPU],Event()),{})
            self.assertEqual(inspect_files(RUNTIMES[AMD],Event()),
                             {s['path']:s['size'] for s in storage.CAT[RUNTIMES[AMD]]})

    def test_amd_probe_precedes_checkpoint_and_cannot_silently_run_on_cpu(self):
        app=Mock(amd_verified=False)
        store=Store(Mock(),Event())
        # prepare() starts the transfer queue before probing the actual device.
        store.queue_missing=Mock(side_effect=lambda keys, approved: nullcontext())
        store.runtime=Mock()
        store.ensure=Mock(return_value=[Path('checkpoint')])
        store.command=Mock(side_effect=RuntimeError('No AMD device'))
        keys=[RUNTIMES[AMD],'illsemi']
        with self.assertRaisesRegex(RuntimeError,'ROCm'):
            App.prepare(app,store,keys)
        store.ensure.assert_not_called()
        self.assertFalse(app.amd_verified)
        store.command.side_effect=None
        for _ in range(2):
            App.prepare(app,store,keys)
        self.assertEqual(store.queue_missing.call_count,3)
        self.assertEqual(store.ensure.call_count,2)
        self.assertEqual(store.command.call_count,2)
        self.assertTrue(app.amd_verified)
        self.assertIn('torch.version.hip',store.command.call_args.args[0][-1])

    def test_launch_command_and_device_validation(self):
        for device in (CPU, NVIDIA, AMD):
            with self.subTest(device=device), TemporaryDirectory() as d, patch('storage.ROOT',Path(d)), \
                 patch.dict(os.environ, {'DREAMHILD_CPU_THREADS':'', 'OMP_NUM_THREADS':'1', 'MKL_NUM_THREADS':'1'}), \
                 patch('engine.choose_cpu_threads', return_value=3) as probe, \
                 patch('engine.ROOT',Path(d)), patch('engine.start_logged') as launch:
                launch.return_value.poll.return_value=None
                engine=Engine(device)
                engine.api=Mock(return_value={'devices':[{'type':'cpu' if device==CPU else 'cuda'}]})
                reply=Mock()
                reply.read.side_effect=lambda n:(Path(d)/'work/frontend/index.html').read_bytes()
                engine.http=Mock()
                engine.http.open.return_value.__enter__=Mock(return_value=reply)
                engine.http.open.return_value.__exit__=Mock(return_value=False)
                engine.start({},Mock(),Event())
                args=launch.call_args.args[1]
                self.assertEqual('--cpu' in args,device==CPU)
                env=launch.call_args.kwargs['env']
                self.assertEqual((env['OMP_NUM_THREADS'],env['MKL_NUM_THREADS']),
                                 ('3','3') if device==CPU else ('1','1'))
                self.assertEqual(Path(args[0]),runtime_root(RUNTIMES[device])/'python_embeded/python.exe')
                self.assertEqual(Path(args[args.index('--models-directory')+1]),Path(d)/'models')
                engine.stop()
                engine.api.return_value={'devices':[{'type':'cuda' if device==CPU else 'cpu'}]}
                with self.assertRaisesRegex(RuntimeError,'ComfyUI'):
                    engine.start({},Mock(),Event())
                self.assertIsNone(engine.process)
                self.assertEqual(probe.call_count, int(device==CPU))
