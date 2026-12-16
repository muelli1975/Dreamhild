import unittest

from language import ENGLISH
from preload_models import IMAGE_GROUPS
from prompt_snippets import CATALOG, SOURCES, insertion


class Snippets(unittest.TestCase):
    def test_family_catalog_and_provenance(self):
        self.assertEqual(set(CATALOG), {name for name, _ in IMAGE_GROUPS} - {'Qwen-Image', 'FLUX', 'Z-Image', 'Chroma'} | {'Allgemein'})
        self.assertEqual(next(iter(CATALOG)), 'Allgemein')
        self.assertEqual(ENGLISH['Allgemein'], 'General')
        for family, fields in CATALOG.items():
            expected = {'Positiv'} if family == 'Anima' else {'Negativ'} if family == 'SD 1.5' else {'Positiv', 'Negativ'}
            self.assertEqual(set(fields), expected)
            self.assertTrue(all(fields.values()))
            for items in fields.values():
                for item in items:
                    self.assertTrue(item.text)
                    self.assertTrue(item.source in SOURCES or item.source == 'Dreamhild · Projektbeispiel')
                    if item.label:
                        self.assertIn(item.label, ENGLISH)

    def test_shared_fragments_and_pending_candidates(self):
        items = [item.text for groups in CATALOG.values() for entries in groups.values() for item in entries]
        self.assertEqual(len(items), len(set(items)))
        self.assertEqual(items.count('watermark, text, signature, logo'), 1)
        self.assertEqual(items.count('shallow depth of field'), 1)
        self.assertNotIn('during golden hour', items)
        self.assertEqual(tuple(item.text for item in CATALOG['Anima']['Positiv']), ('anime coloring', 'anime screenshot'))
        for candidate in ('source_anime', 'source_cartoon', 'rating_safe', '(chibi:2)'):
            self.assertNotIn(candidate, items)

    def test_position_and_separators(self):
        item = CATALOG['Allgemein']['Positiv'][0]
        for text, pos, expected in (
                ('', 0, 'sharp focus'), ('portrait', 8, 'portrait, sharp focus'),
                ('portrait, side light', 10, 'portrait, sharp focus, side light'),
                ('portrait, side light', 3, 'portrait, sharp focus, side light'),
                ('portrait\n', 9, 'portrait\nsharp focus'), ('portrait ', 9, 'portrait, sharp focus ')):
            start, addition = insertion(text, pos, item)
            self.assertEqual(text[:start] + addition + text[start:], expected)
        self.assertEqual(insertion('a lake', 6, next(item for item in CATALOG['Allgemein']['Positiv'] if item.text == 'at golden hour')), (6, ' at golden hour'))

    def test_prefix_reuses_existing_scores(self):
        item = CATALOG['Pony']['Positiv'][0]
        for old in ('portrait', 'score_9, portrait', item.text + ', portrait'):
            start, addition = insertion(old, len(old), item)
            self.assertEqual(old[:start] + addition + old[start:], item.text + ', portrait')
