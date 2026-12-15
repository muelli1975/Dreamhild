import unittest

from language import ENGLISH
from preload_models import IMAGE_GROUPS
from prompt_snippets import CATALOG, SOURCES, insertion, SHORT


class Snippets(unittest.TestCase):
    def test_family_catalog_and_provenance(self):
        self.assertEqual(set(CATALOG), {name for name, _ in IMAGE_GROUPS})
        for family, fields in CATALOG.items():
            self.assertEqual(set(fields), {'Positiv'} if family in ('FLUX', 'Z-Image') else {'Positiv', 'Negativ'})
            for items in fields.values():
                for item in items:
                    self.assertTrue(item.text)
                    self.assertTrue(item.source in SOURCES or item.source == 'Dreamhild · Projektbeispiel')
                    self.assertIn(item.source, ENGLISH)
                    self.assertIn(item.note, ENGLISH)
                    self.assertTrue(item.title in ENGLISH or item.title == item.text)

    def test_position_and_separators(self):
        item = CATALOG['SD 1.5']['Positiv'][0]
        for text, pos, expected in (
                ('', 0, 'sharp focus'), ('portrait', 8, 'portrait, sharp focus'),
                ('portrait, side light', 10, 'portrait, sharp focus, side light'),
                ('portrait, side light', 3, 'portrait, sharp focus, side light'),
                ('portrait\n', 9, 'portrait\nsharp focus'), ('portrait ', 9, 'portrait, sharp focus ')):
            start, addition = insertion(text, pos, item)
            self.assertEqual(text[:start] + addition + text[start:], expected)
        self.assertEqual(insertion('a lake', 6, CATALOG['FLUX']['Positiv'][0]), (6, ' at golden hour'))

    def test_prefix_reuses_existing_scores(self):
        item = CATALOG['Pony']['Positiv'][0]
        for old in ('portrait', SHORT + ', portrait', item.text + ', portrait'):
            start, addition = insertion(old, len(old), item)
            self.assertEqual(old[:start] + addition + old[start:], item.text + ', portrait')
        self.assertFalse(insertion(item.text + ', portrait', 0, CATALOG['Pony']['Positiv'][1])[1])
