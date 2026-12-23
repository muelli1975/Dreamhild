"""Keep the F1 guide focused on controls in both interface languages."""
import unittest

from controls_help import GUIDE_COLUMNS
from language import ENGLISH


class ControlsHelp(unittest.TestCase):
    def test_shared_help_text_matches_resto_renate_17_verbatim(self):
        # RestoRenate v1.7: look_controls.GUIDE_COLUMNS and language.ENGLISH.
        # The two applications share these functions; wording is not independent.
        reference = (
            ('Trennlinie mit der linken Maustaste ziehen', 'Vorher und Nachher vergleichen',
             'Drag the divider with the left mouse button', 'Compare before and after'),
            ('← / →', 'Nach einem Klick ins Vorschaubild die Trennlinie verschieben',
             '← / →', 'Click in the preview, then use the arrow keys to move the divider'),
            ('Mausrad', 'Ansichtszoom', 'Mouse wheel', 'View zoom'),
            ('Mitteltaste + Ziehen', 'Vergrößerte Ansicht verschieben',
             'Middle-button drag', 'Pan magnified view'),
            ('Doppelklick auf den Griff', 'Trennlinie zentrieren', 'Double-click the handle', 'Center the divider'),
            ('Z halten', 'Temporäre 100-%-Ansicht', 'Hold Z', 'Momentary 100% inspection'),
            ('Strg + 1', '100-%-Ansicht', 'Ctrl + 1', '100% view'),
            ('Strg + 0 / Esc / Doppelklick ins Bild', 'Ansicht einpassen',
             'Ctrl + 0 / Esc / double-click the image', 'Fit view'),
            ('Bild auf / Bild ab', 'Vorheriges / nächstes Ergebnis',
             'Page Up / Page Down', 'Previous / next result'),
            ('F1', 'Bedienhilfe öffnen oder schließen', 'F1', 'Open or close controls'),
            ('C', 'LUT ein-/ausschalten', 'C', 'Toggle LUT'),
            ('C halten + ← / →', 'Durch Looks blättern', 'Hold C + ← / →', 'Browse looks'),
            ('C halten + ↑ / ↓', 'LUT-Stärke um 5 Prozentpunkte ändern',
             'Hold C + ↑ / ↓', 'Adjust LUT strength by 5 percentage points'),
        )
        entries = dict(pair for column in GUIDE_COLUMNS for _, rows in column for pair in rows)
        for key, action, english_key, english_action in reference:
            with self.subTest(key=key):
                self.assertEqual(entries[key], action)
                self.assertEqual(ENGLISH.get(key, key), english_key)
                self.assertEqual(ENGLISH[action], english_action)
        for heading, english in (('Ansicht und Ergebnisse', 'View and results'),
                                 ('LUT', 'LUT'), ('Bedienhilfe', 'Controls'), ('Schließen', 'Close')):
            self.assertEqual(ENGLISH[heading], english)

    def test_preset_explanation_describes_settings_without_model_specific_examples(self):
        entries = dict(pair for column in GUIDE_COLUMNS for _, rows in column for pair in rows)
        action = entries['Prompt / Presets']
        self.assertEqual(action, 'Prompt-Vorlagen speichern die Prompttexte. Presets speichern zusätzlich Modell, Generierungs- und Ausgabeeinstellungen.')
        self.assertEqual(ENGLISH[action], 'Prompt templates store the prompt texts. Presets also store the model, generation and output settings.')
        self.assertNotIn('3D-Brille', str(GUIDE_COLUMNS))

    def test_controls_stay_with_their_topics(self):
        sections = {heading: [key for key, _ in rows]
                    for column in GUIDE_COLUMNS for heading, rows in column}
        shortcuts = {
            'Ansicht und Ergebnisse': {'Klick ins Vorschaubild', 'Doppelklick auf den Griff', 'Z halten',
                                       'Bildreihen', 'Trennlinie mit der linken Maustaste ziehen',
                                       'F1', 'Bild auf / Bild ab', '← / →', 'Mausrad', 'Mitteltaste + Ziehen',
                                        'Strg + 1', 'Strg + 0 / Esc / Doppelklick ins Bild'},
            'LUT': {'Mauszeiger über einem LUT-Eintrag', 'Beibehalten', 'C', 'C halten + ← / →', 'C halten + ↑ / ↓', 'Umschalt + Mausrad über dem Regler',
                    'Doppelklick auf den Regler'},
            'Modell und Prompts': {'Prompt / Presets'},
            'Prompt-Assistenz': {'Enter im Chat', 'Umschalt + Enter im Chat',
                                  'Strg + Enter beim Bearbeiten eines Entwurfs'},
        }
        self.assertEqual(list(sections), list(shortcuts))
        for heading, bindings in shortcuts.items():
            self.assertEqual(bindings, set(sections[heading]), heading)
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
