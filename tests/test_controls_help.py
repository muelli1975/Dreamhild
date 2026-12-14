"""Keep the F1 guide focused on controls in both interface languages."""
import unittest

from controls_help import GUIDE_COLUMNS
from language import ENGLISH


class ControlsHelp(unittest.TestCase):
    def test_controls_stay_with_their_topics(self):
        sections = {heading: [key for key, _ in rows]
                    for column in GUIDE_COLUMNS for heading, rows in column}
        shortcuts = {
            'Ansicht und Ergebnisse': {'Bildreihen', 'Trennlinie mit der linken Maustaste ziehen',
                                       'F1', 'Bild auf / Bild ab', '← / →', 'Mausrad', 'Mitteltaste + Ziehen',
                                        'Strg + 1', 'Strg + 0 / Doppelklick / Esc'},
            'LUT': {'C', 'C halten + ← / →', 'C halten + ↑ / ↓', 'Umschalt + Mausrad über dem Regler',
                    'Doppelklick auf den Regler'},
            'Modell und Prompts': {'Prompts / Presets'},
            'Prompt-Assistenz': {'Enter im Chat', 'Umschalt + Enter im Chat',
                                  'Strg + Enter beim Bearbeiten eines Entwurfs'},
        }
        self.assertEqual(list(sections), list(shortcuts))
        for heading, bindings in shortcuts.items():
            self.assertTrue(bindings.issubset(sections[heading]),heading)
        keys = [key for group in sections.values() for key in group]
        self.assertEqual(len(keys),len(set(keys)))
        # Guard against the previous button glossary and model catalogue creeping back in.
        removed = {'Im Chat scrollen', 'Prompt speichern …', 'Auswahl aufheben', 'Bearbeiten', 'Prompt übernehmen',
                   'Modelle vorab laden …', 'Berechnung', 'Hires-Upscaler', 'Ausgabe-Upscaler',
                   'Hires Fix · Latent 2-Pass', 'Upscale', 'Upscaler', 'Z-Image Turbo'}
        self.assertFalse(removed.intersection(keys))

    def test_help_uses_neutral_language(self):
        for column in GUIDE_COLUMNS:
            for _, rows in column:
                for key, action in rows:
                    with self.subTest(key=key):
                        self.assertNotRegex(action, r'(?i)\b(?:du|dir|dich|dein(?:e|en|em|er|es)?|öffne|markiere)\b')
                        self.assertNotRegex(ENGLISH[action], r'(?i)\b(?:you|your)\b')

    def test_every_help_label_has_an_english_version(self):
        for column in GUIDE_COLUMNS:
            for heading, rows in column:
                self.assertIn(heading, ENGLISH)
                for key, action in rows:
                    if key not in ('← / →', 'F1'):
                        self.assertIn(key, ENGLISH)
                    self.assertIn(action, ENGLISH)
