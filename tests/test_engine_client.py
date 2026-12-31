"""Opening the UI must not prepare an unused backend connection."""
from io import BytesIO
from unittest.mock import patch

from engine import Engine
from offline import OfflineTestCase


class EngineClient(OfflineTestCase):
    def test_prepare_once_when_the_backend_is_first_used(self):
        with patch('engine.request.build_opener') as build:
            engine = Engine()
            engine.stop()
            build.assert_not_called()
            engine.url = 'http://127.0.0.1:9000'
            client = build.return_value
            client.open.side_effect = [BytesIO(b'{"ready":true}'), BytesIO(b'{}')]
            self.assertEqual(engine.api('/system_stats'), {'ready': True})
            self.assertEqual(engine.api('/object_info', timeout=2), {})
            build.assert_called_once()
            self.assertEqual(build.call_args.args[0].proxies, {})
            self.assertEqual([item.args[0].full_url for item in client.open.call_args_list],
                             [engine.url+'/system_stats', engine.url+'/object_info'])
            self.assertEqual([item.kwargs['timeout'] for item in client.open.call_args_list], [12, 2])
