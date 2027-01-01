"""German and English prompts, chat labels and translated formatting."""
import ast
from pathlib import Path
from string import Formatter
from offline import OfflineTestCase
from unittest.mock import patch

from language import ENGLISH
from prompt_assistant import ASSISTANT_ROLE, USER_ROLE, draft_count, speaker_label


class Translations(OfflineTestCase):
    def test_chat_labels_and_counts(self):
        for code, user, one, several in [('de','Anfrage','1 Entwurf','2 Entwürfe'),
                                          ('en','Request','1 draft','2 drafts')]:
            with self.subTest(code=code), patch('language._current',code):
                self.assertEqual(speaker_label(USER_ROLE), user)
                self.assertEqual(speaker_label(ASSISTANT_ROLE), 'Dreamhild')
                self.assertEqual([draft_count(n) for n in range(3)], ['',one,several])

    def test_translation_fields(self):
        def fields(text):
            return [(name,spec,conversion) for _,name,spec,conversion in Formatter().parse(text)
                    if name is not None]
        for key, value in ENGLISH.items():
            self.assertEqual(fields(key),fields(value),key)
            self.assertTrue(value.strip(),key)

    def test_literal_labels(self):
        for path in (Path(__file__).resolve().parents[1] / 'src/dreamhild').glob('*.py'):
            for node in ast.walk(ast.parse(path.read_bytes())):
                if (isinstance(node,ast.Call) and isinstance(node.func,ast.Name)
                        and node.func.id == 'tr' and isinstance(node.args[0],ast.Constant)):
                    self.assertIn(node.args[0].value,ENGLISH,f'{path.name}:{node.lineno}')
