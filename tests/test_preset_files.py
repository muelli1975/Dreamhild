import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from preset_files import change_file, load_files


class PresetFilesTest(unittest.TestCase):
    def test_share_replace_and_delete(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for ext, value, updated in [('.json', {'prompt': 'Nächtlicher Wald', 'negative': 'fog'}, {}),
                                        ('.txt', 'Erste Zeile\nZweite Zeile', 'Grün')]:
                source, recipient = root / 'first', root / 'other'
                change_file(source, ext, 'Porträt', value, existing=False)
                with self.assertRaises(FileExistsError):
                    change_file(source, ext, 'Porträt', updated, existing=False)
                recipient.mkdir(exist_ok=True)
                shutil.copyfile(source / ('Porträt' + ext), recipient / ('Kopie' + ext))
                self.assertEqual(load_files(recipient, ext), {'Kopie': value})
                change_file(source, ext, 'Porträt', updated, existing=True)
                self.assertEqual(load_files(source, ext)['Porträt'], updated)
                change_file(source, ext, 'Porträt', None, existing=True)
                self.assertEqual(load_files(source, ext), {})

    def test_invalid_files_and_names(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'broken.json').write_text('{')
            (folder / 'valid.json').write_text(json.dumps({'method': 'm'}))
            self.assertEqual(list(load_files(folder, '.json')), ['valid'])
            for name in ('../../x', 'CON', 'NUL.txt', 'x:y', 'VALID'):
                with self.assertRaises(OSError):
                    change_file(folder, '.json', name, {}, existing=False)
