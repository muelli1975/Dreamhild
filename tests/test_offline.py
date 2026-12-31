"""Prove the test guard catches a transfer even if nobody reads the Future."""
from concurrent.futures import ThreadPoolExecutor
from unittest import TestCase
from unittest.mock import patch
from urllib.request import urlopen

from offline import offline


class OfflineGuardTests(TestCase):
    def test_worker_cannot_silently_download(self):
        # The outer mock keeps this regression test offline even if the guard breaks.
        with patch('urllib.request.OpenerDirector.open') as transport:
            with self.assertRaisesRegex(AssertionError, '1 blocked'):
                with offline(), ThreadPoolExecutor(max_workers=1) as pool:
                    pool.submit(urlopen, 'https://fixture.invalid/model')
            transport.assert_not_called()

    def test_worker_cannot_silently_launch_subprocess(self):
        import subprocess
        with patch('subprocess.Popen') as launch:
            with self.assertRaisesRegex(AssertionError, '1 blocked'):
                with offline(), ThreadPoolExecutor(max_workers=1) as pool:
                    pool.submit(subprocess.Popen, ['offline-fixture'])
            launch.assert_not_called()
