"""Desktop language selection and localized display values for canonical choices."""
import ctypes
import json
import locale
from pathlib import Path
from portable_paths import RES
import sys
import tkinter as tk
from tkinter import ttk

LANGUAGES = {'de': 'Deutsch', 'en': 'English'}
ENGLISH = json.loads((RES / 'assets/english.json').read_text(encoding='utf-8'))
GERMAN = {value: key for key, value in ENGLISH.items()}
_current = 'de'


def configure_language(code=None):
    global _current
    if code not in LANGUAGES:
        if sys.platform == 'win32':
            code = 'de' if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3ff == 7 else 'en'
        else:
            code = 'de' if (locale.getlocale()[0] or '').lower().startswith('de') else 'en'
    _current = code
    return code


def tr(text, *values):
    message = ENGLISH.get(text, text) if _current == 'en' else text
    return message.format(*values) if values else message


def lut_label(entry):
    return entry['name_en'] if _current == 'en' else entry['name']


def relabel_controls(container):
    """Update built-in labels only. Editable text and variables have their own owners."""
    for widget in container.winfo_children():
        if isinstance(widget, tk.Menu):
            if widget.winfo_name() == 'textmenu':
                for index, key in enumerate(('Ausschneiden', 'Kopieren', 'Einfügen', 'Alles auswählen')):
                    widget.entryconfigure(index, label=tr(key))
            continue
        if isinstance(widget, (tk.Label, ttk.Label, ttk.Button, ttk.Radiobutton, ttk.Menubutton)):
            if not widget.cget('textvariable'):
                text = str(widget.cget('text'))
                key = text if text in ENGLISH else GERMAN.get(text)
                if key:
                    widget.configure(text=tr(key))
        relabel_controls(widget)


class ChoiceLabels:
    """Map combobox indices to saved values independently of the visible language."""
    def __init__(self, combo, variable, values, label=tr):
        self.combo, self.variable, self.label = combo, variable, label
        self.display = tk.StringVar(combo)
        combo.configure(textvariable=self.display)
        combo.bind('<<ComboboxSelected>>', self.select, add='+')
        variable.trace_add('write', self.show)
        self.set_values(values)

    def set_values(self, values):
        self.values = tuple(values)
        self.combo.configure(values=tuple(self.label(value) for value in self.values))
        self.show()

    def show(self, *_):
        self.display.set(self.label(self.variable.get()))

    def select(self, _):
        index = self.combo.current()
        if index >= 0:
            self.variable.set(self.values[index])
