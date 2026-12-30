import os
from pathlib import Path
import tempfile
import time
from offline import OfflineTestCase
from unittest.mock import patch

import technical_logs as logs


class TechnicalLogs(OfflineTestCase):
    def test_rotation_and_retention_only_apply_to_named_logs(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(logs, 'MAX_LOG_BYTES', 12):
            root = Path(folder)
            name = root / 'prompt-assistant.log'
            writer = logs.TechnicalLog(name)
            for _ in range(5):
                writer.write('Zehn äöü!\n')
            self.assertEqual(len(list(root.iterdir())), 3)
            for part in root.iterdir():
                self.assertLessEqual(part.stat().st_size, 12)
                part.read_text(encoding='utf-8')
            chat = root / 'pony.json'
            chat.write_text('[]')
            old = time.time() - logs.MAX_LOG_AGE - 1
            for part in (chat, name):
                os.utime(part,(old,old))
            logs.prepare_technical_logs(root)
            self.assertFalse(name.exists())
            self.assertTrue(chat.exists())
