"""Network boundary for source tests. Never imported by the application."""
from contextlib import contextmanager
import unittest
from unittest.mock import patch


@contextmanager
def offline():
    # A worker may keep its exception in an unread Future. Check again on exit.
    attempts = []

    def deny(*args, **kwargs):
        attempts.append(True)
        raise AssertionError('Network or external process attempted during offline test')

    with (patch('urllib.request.OpenerDirector.open', deny),
          patch('socket.getaddrinfo', deny),
          patch('socket.socket.connect', deny),
          patch('socket.socket.connect_ex', deny),
          patch('subprocess.Popen', deny)):
        yield
    if attempts:
        raise AssertionError(f'{len(attempts)} blocked network or process attempts in offline test')


class OfflineTestCase(unittest.TestCase):
    """Keep the same protection when a transfer test is run on its own."""
    def setUp(self):
        super().setUp()
        self.enterContext(offline())
