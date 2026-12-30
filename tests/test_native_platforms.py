"""Platform contracts independent of an installed GPU or ComfyUI runtime."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from offline import OfflineTestCase
from unittest.mock import Mock, patch
from platform_runtime import (NVIDIA, AMD, CPU, MPS, device_config, device_type,
                              compute_probe, python_path, supported_models, supported_upscalers)
from dreamhild_workflows import DISTILLED, MODELS, UPSCALERS
import storage

class NativePlatforms(OfflineTestCase):
    def test_device_contracts(self):
        for platform, expected, default in [('windows', {NVIDIA, AMD, CPU}, NVIDIA),
                                             ('linux', {CPU}, CPU),
                                             ('macos', {MPS, CPU}, MPS)]:
            devices, active, runtimes = device_config(platform)
            self.assertEqual(set(devices), expected)
            self.assertEqual(active, default)
            self.assertEqual(set(runtimes), expected)
            if platform != 'windows':
                self.assertEqual(len(set(runtimes.values())), len(runtimes))
                self.assertEqual(python_path(Path('/runtime'), platform), Path('/runtime/venv/bin/python'))
        self.assertEqual(device_type(AMD), 'cuda')
        self.assertEqual(device_type(MPS), 'mps')
        self.assertEqual(device_type(CPU), 'cpu')

    def test_compute_probe_fails_closed(self):
        self.assertIn('torch.version.hip', compute_probe(AMD))
        self.assertIn('torch.version.cuda', compute_probe(NVIDIA))
        self.assertIn('torch.backends.mps.is_available()', compute_probe(MPS))
        for compute in (AMD,NVIDIA,MPS):
            self.assertIn('torch.ones', compute_probe(compute))
            _, _, runtimes = device_config('macos' if compute == MPS else 'windows')
            with patch.object(storage, 'RUNTIMES', runtimes), \
                 patch.object(storage,'runtime_python',return_value=Path('python')):
                store = storage.Store(Mock(), Event())
                store.command = Mock(side_effect=RuntimeError('GPU missing'))
                with self.assertRaises(RuntimeError):
                    store.verify_compute(runtimes[compute])
                self.assertIn(compute_probe(compute), store.command.call_args.args[0])

    def test_native_model_menu_and_upsamplers_are_conservative(self):
        self.assertEqual(supported_models(MODELS, 'windows'), MODELS)
        for platform in ('linux','macos'):
            self.assertEqual(set(supported_models(MODELS,platform)),set(MODELS)-set(DISTILLED)-{'realanima'})
            for compute in device_config(platform)[0]:
                allowed = supported_upscalers(UPSCALERS,platform,compute)
                self.assertTrue({'ultra','lanczos','esrplus'} <= allowed.keys())
                self.assertFalse({'vosr','seedvr','seedvr7','kandinsky'} & allowed.keys())

    def test_native_runtime_marker_and_python_are_required(self):
        with TemporaryDirectory() as d, patch.object(storage,'ROOT',Path(d)), \
             patch.object(storage,'UNIX_RUNTIME',True), patch.object(storage,'PLATFORM','linux'), \
             patch.object(storage,'RUNTIMES',device_config('linux')[2]):
            key=storage.RUNTIMES[CPU]
            root=storage.runtime_root(key)
            self.assertFalse(storage.runtime_ready(key))
            for file in ('venv/bin/python','ComfyUI/main.py'):
                p=root/file;p.parent.mkdir(parents=True,exist_ok=True);p.touch()
            self.assertFalse(storage.runtime_ready(key))
            storage.write_json(root/'.dreamhild-native.json', storage.unix_runtime_signature(key))
            self.assertTrue(storage.runtime_ready(key))
            (root/'venv/bin/python').unlink()
            self.assertFalse(storage.runtime_ready(key))
