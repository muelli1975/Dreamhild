"""Keep the F1 guide focused on controls in both interface languages."""
from pathlib import Path
import unittest

from controls_help import GUIDE_COLUMNS
from language import ENGLISH



def check_opening(window, icon_path):
    """Check the opening frame and repeat after CTk's delayed icon timer."""
    import sys
    if sys.platform != 'win32':
        return
    import ctypes
    from ctypes import wintypes
    import tkinter as tk

    user = ctypes.windll.user32
    gdi = ctypes.windll.gdi32
    class IconInfo(ctypes.Structure):
        _fields_ = [('icon', wintypes.BOOL), ('x', wintypes.DWORD), ('y', wintypes.DWORD),
                    ('mask', wintypes.HBITMAP), ('color', wintypes.HBITMAP)]
    user.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user.SendMessageW.restype = ctypes.c_ssize_t
    user.GetIconInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(IconInfo)]
    gdi.GetBitmapBits.argtypes = [wintypes.HBITMAP, wintypes.LONG, ctypes.c_void_p]
    gdi.DeleteObject.argtypes = [wintypes.HANDLE]

    def pixels(widget, size):
        frame = int(str(widget.tk.call('wm', 'frame', widget)), 0)
        handle = user.SendMessageW(frame, 0x7f, size, 0)  # WM_GETICON
        info = IconInfo()
        assert handle and user.GetIconInfo(handle, ctypes.byref(info)), 'Missing window icon'
        try:
            count = gdi.GetBitmapBits(info.color, 0, None)
            assert count > 0
            bits = ctypes.create_string_buffer(count)
            assert gdi.GetBitmapBits(info.color, count, bits) == count
            return bits.raw
        finally:
            gdi.DeleteObject(info.color)
            gdi.DeleteObject(info.mask)

    window.update_idletasks()
    first_geometry = window.geometry()
    first_icons = [pixels(window, i) for i in (0, 1)]
    reference = tk.Toplevel(window.master)
    reference.withdraw()
    try:
        reference.attributes('-alpha', 0)
        reference.iconbitmap(str(icon_path))
        reference.deiconify()
        reference.update_idletasks()
        assert first_icons == [pixels(reference, i) for i in (0, 1)], 'Wrong opening icon'
    finally:
        reference.destroy()
    elapsed = tk.BooleanVar(window, False)
    window.after(350, lambda: elapsed.set(True))
    window.wait_variable(elapsed)
    assert window.geometry() == first_geometry, (window.geometry(), first_geometry)
    assert [pixels(window, i) for i in (0, 1)] == first_icons, 'Icon changed after opening'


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
            'Ansicht und Ergebnisse': {'Klick ins Vorschaubild', 'Doppelklick auf den Griff', 'Z halten', 'Linkes Vergleichsbild',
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

    def test_guide_rows_fit_after_resizing(self):
        import tkinter as tk
        from controls_help import controls_dialog, GuidePanels
        from language import configure_language

        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        for language in ('de', 'en'):
            configure_language(language)
            dialog = controls_dialog(root)
            check_opening(dialog, Path(__file__).resolve().parents[1] / "assets/dreamhild.ico")
            panels = next(w for w in dialog.winfo_children() if isinstance(w, GuidePanels))
            # Check natural opening geometry before the resize tests change it.
            view = panels.canvas
            lowest = max(label.winfo_rooty() + label.winfo_height() for label, _ in panels.labels)
            assert view.winfo_rooty() + view.winfo_height() - lowest <= panels.px(18)
            assert all(int(key.grid_info()['pady']) >= 2 for key, _ in panels.rows)
            if view.winfo_height() >= panels.body.winfo_reqheight() and panels.columns == 2:
                assert dialog.winfo_width() <= panels.px(1040) + 1

            # Exercise the wide layout even on a small virtual Windows desktop.
            dialog.maxsize(max(dialog.maxsize()[0], panels.px(1400)), dialog.maxsize()[1])
            for width, columns in ((460, 1), (1000, 2), (1340, 3), (460, 1)):
                width = panels.px(width)
                dialog.geometry(f'{width}x400+0+0')
                root.update()
                self.assertEqual(panels.columns, columns, (dialog.geometry(), panels.scale))
                self.assertEqual(len(panels.panels), columns)
                for key, action in panels.rows:
                    self.assertGreaterEqual(action.winfo_rootx() - key.winfo_rootx() - key.winfo_width(), panels.px(9))
                    self.assertGreaterEqual(int(key.grid_info()['pady']), 1)
                    self.assertLessEqual(key.winfo_rootx() + key.winfo_width(), action.winfo_rootx())
                    self.assertLessEqual(action.winfo_rootx() + action.winfo_width(),
                                         panels.canvas.winfo_rootx() + panels.canvas.winfo_width())
                    self.assertGreaterEqual(action.winfo_height(), action.winfo_reqheight())
                panels.canvas.yview_moveto(1)
                root.update_idletasks()
                self.assertGreaterEqual(panels.canvas.yview()[1], .99)
            dialog.destroy()
        configure_language('de')
