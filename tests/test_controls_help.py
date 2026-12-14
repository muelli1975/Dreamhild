"""Keep the F1 guide focused on controls in both interface languages."""
import unittest

from controls_help import GUIDE_COLUMNS
from language import ENGLISH


class ControlsHelp(unittest.TestCase):
    def test_controls_stay_with_their_topics(self):
        sections = {heading: [key for key, _ in rows]
                    for column in GUIDE_COLUMNS for heading, rows in column}
        required = {
            'Ansicht und Ergebnisse': {'Start', 'Variante berechnen', 'Bild auf / Bild ab', 'Mausrad', 'Strg + 1', 'F1'},
            'LUT': {'C', 'C halten + ← / →', 'C halten + ↑ / ↓', 'Umschalt + Mausrad',
                    'Doppelklick auf den Regler', 'Beibehalten', 'Variante mit LUT erstellen'},
            'Modell und Prompts': {'Prompts → Beispiele', 'Auf Modellvorgabe zurücksetzen', 'Prompt speichern …',
                                   'Beide Prompts zurücksetzen', 'Prompt verbessern'},
            'Prompt-Assistenz': {'Enter', 'Umschalt + Enter', 'Strg + Enter', 'Neue markieren',
                                 'Prompt übernehmen'},
        }
        self.assertEqual(sections.keys(), required.keys())
        for heading, controls in required.items():
            self.assertTrue(controls.issubset(sections[heading]), heading)
        keys = [key for group in sections.values() for key in group]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertFalse({'Modelle vorab laden …', 'Z-Image Turbo', 'Upscaler'} & set(keys))

    def test_every_help_label_has_an_english_version(self):
        for column in GUIDE_COLUMNS:
            for heading, rows in column:
                self.assertIn(heading, ENGLISH)
                for key, action in rows:
                    if key not in ('← / →', 'F1'):
                        self.assertIn(key, ENGLISH)
                    self.assertIn(action, ENGLISH)
