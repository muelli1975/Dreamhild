from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from offline import OfflineTestCase
from unittest.mock import Mock

from release_notices import collect_installed_notices, notice_file


class ReleaseNotices(OfflineTestCase):
    def test_notice_paths(self):
        for path in ('demo.dist-info/LICENSE', 'demo.dist-info/licenses/NOTICE',
                     'demo.dist-info/licenses/special.txt', 'demo/LICENSE.md',
                     'demo.dist-info/LICENSE.APACHE'):
            self.assertTrue(notice_file(PurePosixPath(path)), path)
        for path in ('../LICENSE', '/LICENSE', 'demo/licenses/__init__.py',
                     'demo/normal.py', 'demo/LICENSE.pyc'):
            self.assertFalse(notice_file(PurePosixPath(path)), path)

    def test_copies_exact_license_and_notice_and_records_version(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            prefix = root / 'python'
            prefix.mkdir()
            (prefix / 'LICENSE.txt').write_bytes(b'python license\r\n')
            tcl = prefix / 'tcl' / 'tcl8.6'
            tcl.mkdir(parents=True)
            (tcl / 'license.terms').write_bytes(b'tcl terms\n')
            files = [PurePosixPath('example.dist-info/licenses/LICENSE'),
                     PurePosixPath('example.dist-info/NOTICE')]
            for path, data in zip(files, (b'license\r\n', b'notice\n')):
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            dist = Mock(version='1.2.3', files=files)
            dist.locate_file.side_effect = lambda path: root / path
            dest = root / 'output'
            collect_installed_notices(dest, distributions=('example',),
                                      distribution=lambda _:dist, prefix=prefix,
                                      include_setuptools=False)
            self.assertEqual((dest/'example-1.2.3'/files[0]).read_bytes(), b'license\r\n')
            self.assertEqual((dest/'example-1.2.3'/files[1]).read_bytes(), b'notice\n')
            self.assertEqual((dest/'Python/LICENSE.txt').read_bytes(), b'python license\r\n')
            self.assertEqual((dest/'Python/tcl8.6/license.terms').read_bytes(), b'tcl terms\n')
            self.assertIn('example 1.2.3', (dest/'INDEX.md').read_text(encoding='utf-8'))

    def test_missing_license_fails_packaging(self):
        with TemporaryDirectory() as folder:
            dist = Mock(version='1.0', files=[])
            with self.assertRaisesRegex(RuntimeError, 'No upstream license'):
                collect_installed_notices(folder, distributions=('example',),
                                          distribution=lambda _:dist,
                                          include_setuptools=False)

    def test_assistant_runtime_preserves_upstream_notices(self):
        import zipfile
        from threading import Event
        from unittest.mock import patch
        import assistant_backend

        with TemporaryDirectory() as folder:
            root = Path(folder)
            archive = root / 'llama.zip'
            cuda = root / 'cuda.zip'
            with zipfile.ZipFile(archive, 'w') as package:
                package.writestr('bin/llama-server.exe', b'executable')
                package.writestr('LICENSE', b'upstream MIT')
                package.writestr('licenses/third-party.txt', b'other notices')
                package.writestr('../LICENSE', b'traversal')
                package.writestr('README.md', b'not extracted')
            with zipfile.ZipFile(cuda, 'w') as package:
                package.writestr('bin/cuda.dll', b'dll')
                package.writestr('NOTICE.txt', b'cuda notice')
            with patch.object(assistant_backend, 'ROOT', root):
                exe = assistant_backend.install_server(archive, Event(), cuda)
            self.assertEqual(exe.read_bytes(), b'executable')
            self.assertEqual((exe.parent/'cuda.dll').read_bytes(), b'dll')
            self.assertEqual((exe.parent/'notices/llama/LICENSE').read_bytes(), b'upstream MIT')
            self.assertEqual((exe.parent/'notices/llama/licenses/third-party.txt').read_bytes(), b'other notices')
            self.assertEqual((exe.parent/'notices/cuda/NOTICE.txt').read_bytes(), b'cuda notice')
            self.assertFalse((exe.parent/'notices/LICENSE').exists())
            self.assertFalse((exe.parent/'README.md').exists())
