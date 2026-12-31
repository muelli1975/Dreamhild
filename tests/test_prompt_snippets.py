from offline import OfflineTestCase
from unittest.mock import Mock, patch

from app import App

from language import ENGLISH
from preload_models import IMAGE_GROUPS
from prompt_snippets import CATALOG, SOURCES, insertion


class Snippets(OfflineTestCase):
    def test_prompt_uses_side_only_when_needed_and_keeps_native_grab(self):
        app = Mock()
        app.px = lambda n: round(1.5 * n)
        button = app.prompts_button
        button.instate.return_value = False
        button.winfo_rootx.return_value = 66
        button.winfo_rooty.return_value = 264
        button.winfo_height.return_value = 38
        button.winfo_width.return_value = 93
        app.prompts_menu.winfo_reqwidth.return_value = 304
        group = Mock()
        app.snippet_groups = {'Allgemein': group}
        group.index.return_value = 23
        group.tk.getboolean.return_value = False
        with patch("app.ui.hint_area", return_value=(0, 0, 1920, 1020)):
            self.assertEqual(App._fit_prompt_menu(app, None), 'break')
            app.prompts_menu.tk_popup.assert_called_once_with(159, 231)
            group.entryconfigure.assert_not_called()
            self.assertEqual(button.state.call_args.args, (['!pressed'],))
            button.winfo_rooty.return_value = 190
            self.assertIsNone(App._fit_prompt_menu(app, None))
            button.winfo_rooty.return_value = 500
            self.assertIsNone(App._fit_prompt_menu(app, None))
            self.assertEqual(group.entryconfigure.call_args.kwargs, {'columnbreak': True})
            button.instate.return_value = True
            button.winfo_rooty.return_value = 264
            self.assertIsNone(App._fit_prompt_menu(app, None))
            app.prompts_menu.tk_popup.assert_called_once()

    def test_prompt_at_right_edge_keeps_general_group_in_one_column(self):
        app = Mock()
        app.px = lambda n: round(1.5 * n)
        button = app.prompts_button
        button.instate.return_value = False
        button.winfo_rooty.return_value = 264
        button.winfo_height.return_value = 38
        button.winfo_width.return_value = 108
        group = Mock()
        app.snippet_groups = {'Allgemein': group}
        group.index.return_value = 23
        for left, width in ((0, 304), (-1920, 298)):
            with self.subTest(left=left), patch("app.ui.hint_area", return_value=(left, 0, left+1920, 1020)):
                x = left + 1680
                button.winfo_rootx.return_value = x
                app.prompts_menu.winfo_reqwidth.return_value = width
                app.prompts_menu.tk_popup.reset_mock()
                group.tk.getboolean.return_value = True
                group.entryconfigure.reset_mock()
                self.assertEqual(App._fit_prompt_menu(app, None), 'break')
                app.prompts_menu.tk_popup.assert_called_once_with(x-width, 231)
                self.assertEqual(group.entryconfigure.call_args.kwargs, {'columnbreak': False})
                self.assertEqual(button.state.call_args.args, (['!pressed'],))

    def test_family_catalog_and_provenance(self):
        self.assertEqual(set(CATALOG), {name for name, _ in IMAGE_GROUPS} - {'Qwen-Image', 'FLUX', 'Z-Image'} | {'Allgemein'})
        self.assertEqual(next(iter(CATALOG)), 'Allgemein')
        self.assertEqual(ENGLISH['Allgemein'], 'General')
        for family, fields in CATALOG.items():
            expected = {'Positiv'} if family == 'Anima' else {'Negativ'} if family == 'SD 1.5' else {'Positiv', 'Negativ'}
            if family == 'Allgemein':
                expected.add('Bildmedium')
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

    def test_exact_shared_image_media(self):
        items = CATALOG['Allgemein']['Bildmedium']
        self.assertEqual(ENGLISH['Bildmedium'], 'Image medium')
        self.assertEqual(tuple(item.text for item in items), (
            'A photograph of', 'A 35mm film photograph of',
            'A cinematic film still showing', 'A black and white photograph of',
            'An oil painting depicting', 'A watercolor painting of',
            'A gouache illustration of', 'A digital illustration of',
            'Concept art depicting', 'A comic book illustration of',
            'An anime illustration of', 'A 3D render of'))
        for item in items:
            self.assertEqual(item.kind, 'medium')
            for original in ('', 'a woman in a café', '  a woman', 'rain\nforest', '🌲 a forest'):
                for cursor in range(len(original) + 1):
                    offset, addition = insertion(original, cursor, item)
                    self.assertEqual(offset, 0)
                    self.assertEqual(addition + original, item.text + (' ' if not original or not original[0].isspace() else '') + original)
            existing = item.text + ' a woman'
            self.assertEqual(insertion(existing, len(existing), item)[1], '')
        # A different previously typed prefix is user text, not something to
        # delete or reinterpret; selecting a new one remains an insertion.
        self.assertEqual(insertion('A photograph of a lake', 15, items[4]),
                         (0, 'An oil painting depicting '))

    def test_media_always_target_positive_editor(self):
        app = Mock()
        item = CATALOG['Allgemein']['Bildmedium'][0]
        for tab in ('Positiv', 'Negativ'):
            app.reset_mock()
            app.prompt_tab.get.return_value = tab
            app.prompt_tab.set.side_effect = lambda value: setattr(app.prompt_tab.get, 'return_value', value)
            with patch('app.insert_snippet') as insert:
                App.add_prompt_snippet(app, item)
                app.prompt_tab.set.assert_called_once_with('Positiv')
                app.switch_prompt.assert_called_once()
                insert.assert_called_once_with(app.prompt, item)
