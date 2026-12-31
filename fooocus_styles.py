"""Browse the bundled Fooocus templates and apply them to editable prompts."""
import ui_standard as ui
from dialog_buttons import DialogButton
from functools import lru_cache
import json
from pathlib import Path
import tkinter as tk
from titlebar import set_program_icon
from tkinter import ttk

from language import tr
from model_hints import pointer_work_area
from theme import BORDER, GOLD_LIGHT, HOVER_BG, PANEL_BG, SECONDARY_BG, TEXT, attach_text_menu


@lru_cache(maxsize=1)
def styles():
    directory = Path(__file__).parent / 'assets' / 'fooocus'
    entries = []
    for path in sorted(directory.glob('sdxl_styles_*.json')):
        for entry in json.loads(path.read_text(encoding='utf-8')):
            words = entry['name'].replace('-', ' ').split()
            name = ' '.join(word.upper() if word.casefold() in {'sai', 'mre', 'mk', '3d'}
                            else word[:1].upper() + word[1:] for word in words)
            entries.append((name, entry.get('prompt', ''), entry.get('negative_prompt', '')))
    return sorted(entries, key=lambda row: row[0].casefold())


class StyleDialog(tk.Toplevel):
    def __init__(self, parent, positive_field, negative_field, use_negative):
        super().__init__(parent)
        self.withdraw()
        set_program_icon(self)
        self.title(tr('Fooocus-Stile'))
        self.transient(parent)
        self.positive_field = positive_field
        self.negative_field = negative_field
        self.use_negative = use_negative
        panel = ttk.Frame(self, padding=ui.INSET)
        panel.pack(fill='both', expand=True)
        panel.columnconfigure(0, weight=1)
        panel.columnconfigure(2, weight=2)
        for row in (2, 4):
            panel.rowconfigure(row, weight=1)

        self.query = tk.StringVar(self)
        search = ttk.Entry(panel, textvariable=self.query)
        ttk.Label(panel, text=tr('Suche')).grid(row=0, column=0, sticky='w')
        search.grid(row=1, column=0, columnspan=2, sticky='ew', pady=(ui.GAP_LABEL, ui.GAP_LABEL))
        self.names = tk.Listbox(panel, width=0, height=8, exportselection=False, activestyle='dotbox',
                                bg=SECONDARY_BG, fg=TEXT, selectbackground=HOVER_BG,
                                selectforeground=GOLD_LIGHT, highlightcolor=GOLD_LIGHT,
                                highlightbackground=BORDER, relief='flat')
        self.names.grid(row=2, column=0, rowspan=3, sticky='nsew')
        bar = ttk.Scrollbar(panel, command=self.names.yview)
        bar.grid(row=2, column=1, rowspan=3, sticky='ns')
        self.names.configure(yscrollcommand=bar.set)
        self.previews = []
        for row, label in ((1, 'Positiv'), (3, 'Negativ')):
            tk.Label(panel, text=tr(label), font=('Segoe UI', 10, 'bold'), bg=PANEL_BG,
                     fg=GOLD_LIGHT).grid(row=row, column=2, sticky='w', padx=(ui.INSET, 0))
            preview = tk.Text(panel, width=24, height=4, wrap='word', bg=SECONDARY_BG,
                              fg=TEXT, relief='flat', padx=6, pady=4, font='TkDefaultFont',
                              selectbackground=HOVER_BG, selectforeground=TEXT, state='disabled')
            preview.grid(row=row+1, column=2, sticky='nsew', padx=(ui.INSET, 0))
            scroll = ttk.Scrollbar(panel, command=preview.yview)
            scroll.grid(row=row+1, column=3, sticky='ns')
            preview.configure(yscrollcommand=scroll.set)
            attach_text_menu(preview)
            self.previews.append(preview)

        if not use_negative:
            ttk.Label(panel, text=tr('Dieses Modell verwendet nur den positiven Prompt.'),
                      wraplength=310).grid(row=5, column=2, sticky='w', padx=(ui.INSET, 0), pady=(ui.GAP_LABEL, 0))
        buttons = ttk.Frame(panel)
        buttons.grid(row=6, column=0, columnspan=4, sticky='e', pady=(ui.GAP_CONTROL, 0))
        self.cancel_button = DialogButton(buttons, text=tr('Abbrechen'), command=self.destroy)
        self.cancel_button.pack(side='left', padx=(0, ui.GAP_CONTROL))
        self.apply_button = DialogButton(buttons, text=tr('Stil übernehmen'), command=self.apply)
        self.apply_button.pack(side='left')
        self.names.bind('<<ListboxSelect>>', self.show_selected)
        self.names.bind('<Return>', self.apply)
        self.bind('<Escape>', lambda _: self.destroy())
        self.query.trace_add('write', self.filter)
        self.filter()

        # Tk measures the complete list in its actual display font with width=0.
        # Keep that width when filtering or shrinking the window.
        self.update_idletasks()
        panel.columnconfigure(0, minsize=self.names.winfo_reqwidth() + self.winfo_pixels('8p'))
        self.update_idletasks()
        center_x = parent.winfo_rootx() + parent.winfo_width() // 2
        center_y = parent.winfo_rooty() + parent.winfo_height() // 2
        left, top, right, bottom = pointer_work_area(self, center_x, center_y)
        max_width, max_height = right - left - 32, bottom - top - 64
        self.minsize(min(self.winfo_reqwidth(), max_width), min(self.winfo_reqheight(), max_height))

        self.names.configure(height=18)
        for preview in self.previews:
            preview.configure(width=56, height=7)
        self.update_idletasks()
        width = min(self.winfo_reqwidth(), max_width)
        height = min(self.winfo_reqheight(), max_height)
        x = max(left + 8, min(center_x - width // 2, right - width - 8))
        y = max(top + 8, min(center_y - height // 2, bottom - height - 48))
        self.geometry(f'{width}x{height}+{x}+{y}')
        self.deiconify()
        self.grab_set()
        search.focus_set()

    def filter(self, *_):
        words = self.query.get().casefold().replace('-', ' ').split()
        self.matches = [entry for entry in styles() if all(word in entry[0].casefold() for word in words)]
        self.names.delete(0, 'end')
        if self.matches:
            self.names.insert('end', *(row[0] for row in self.matches))
            self.names.selection_set(0)
            self.names.activate(0)
        self.show_selected()

    def show_selected(self, _event=None):
        selection = self.names.curselection()
        positive, negative = self.matches[selection[0]][1:] if selection else ('', '')
        for field, value in zip(self.previews, (positive, negative)):
            field.configure(state='normal')
            field.delete('1.0', 'end')
            field.insert('1.0', value)
            field.configure(state='disabled')
        self.apply_button.configure(state='normal' if positive or (negative and self.use_negative) else 'disabled')

    def apply(self, _event=None):
        if self.apply_button.instate(['disabled']):
            return
        _, positive, negative = self.matches[self.names.curselection()[0]]
        if positive:
            field = self.positive_field
            current = field.get('1.0', 'end-1c')
            field.edit_separator()
            field.replace('1.0', 'end-1c', positive.replace('{prompt}', current))
            field.edit_separator()
        if self.use_negative and negative:
            field = self.negative_field
            current = field.get('1.0', 'end-1c')
            separator = ''
            if current.strip():
                separator = ' ' if current.rstrip().endswith(',') else ', '
            field.edit_separator()
            field.insert('end-1c', separator + negative)
            field.edit_separator()
        self.destroy()
