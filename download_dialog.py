"""Shared download confirmation for Dreamhild and RestoRenate."""
from pathlib import Path
import tkinter as tk
from tkinter import font, ttk

from model_hints import pointer_work_area
from theme import APP_BG, GOLD_LIGHT, PANEL_BG, TEXT


def size_text(size, english):
    if size < 1000:
        return f'{size} bytes' if english else f'{size} Byte'
    for divisor, unit in ((10**9, 'GB'), (10**6, 'MB'), (1000, 'kB')):
        if size >= divisor:
            value = f'{size / divisor:.1f}'
            return (value if english else value.replace('.', ',')) + ' ' + unit


def download_text(groups, notes, english):
    """Charge each shared file to its first component, using remaining bytes only."""
    seen = set()
    rows, files = [], []
    total = 0
    for name, amounts in groups:
        pending = {p: n for p, n in amounts.items() if n > 0 and p not in seen}
        if not pending:
            continue
        seen.update(pending)
        subtotal = sum(pending.values())
        total += subtotal
        rows.append(f'{name}  ·  {size_text(subtotal, english)}')
        files.append(name)
        files.extend(f'  {Path(p).name}  ·  {size_text(n, english)}' for p, n in pending.items())
        files.append('')
    if total:
        title = ('Left to download' if english else 'Noch herunterzuladen') + '  ·  ' + size_text(total, english)
    else:
        title = 'Setup' if english else 'Einrichtung'
    summary = '\n\n'.join(part for part in ('\n'.join(rows), '\n'.join(notes)) if part)
    return title, summary, '\n'.join(files).rstrip()


class DownloadDialog(tk.Toplevel):
    def __init__(self, parent, groups, notes, language):
        super().__init__(parent, bg=APP_BG)
        self.withdraw()
        self.transient(parent.winfo_toplevel())
        self.accepted = False
        en = language == 'en'
        title, summary, details = download_text(groups, notes, en)
        self.title('Downloads and setup' if en else 'Downloads und Einrichtung')
        self.bind('<Escape>', lambda _: self.destroy())
        self.protocol('WM_DELETE_WINDOW', self.destroy)
        self.resizable(False, False)
        x = parent.winfo_rootx() + parent.winfo_width() // 2
        y = parent.winfo_rooty() + parent.winfo_height() // 2
        left, top, right, bottom = pointer_work_area(self, x, y)
        self.area = left, top, right, bottom, x, y
        self.width_px = min(right-left-36, font.nametofont('TkDefaultFont').measure('0')*74 + 40)
        tk.Label(self, text=title, bg=APP_BG, fg=GOLD_LIGHT, font='TkHeadingFont',
                 anchor='w', wraplength=self.width_px-36).pack(fill='x', padx=16, pady=(14, 8))
        actions = tk.Frame(self, bg=APP_BG)
        actions.pack(side='bottom', fill='x', padx=16, pady=12)
        self.accept = ttk.Button(actions, text=('Download' if en else 'Herunterladen') if details
                                 else ('Set up' if en else 'Einrichten'),
                                 style='Primary.TButton', command=self.approve)
        self.accept.pack(side='right')
        self.cancel = ttk.Button(actions, text='Cancel' if en else 'Abbrechen', command=self.destroy)
        self.cancel.pack(side='right', padx=8)
        self.body = tk.Frame(self, bg=APP_BG)
        self.body.pack(fill='both', expand=True, padx=16)
        self.body.columnconfigure(0, weight=1)
        self.summary = self.text_panel(summary, 0)
        self.details = None
        if details:
            self.details = self.text_panel(details, 1)
            self.details.master.grid_remove()
            self.toggle = ttk.Button(actions, text='▸ Details', command=self.toggle_details)
            self.toggle.pack(side='left')
        self.fit()

    def text_panel(self, value, row):
        frame = tk.Frame(self.body, bg=PANEL_BG)
        frame.grid(row=row, column=0, sticky='nsew', pady=(6 if row else 0, 0))
        self.body.rowconfigure(row, weight=1, minsize=0)
        box = tk.Text(frame, width=1, height=1, bg=PANEL_BG, fg=TEXT, wrap='word',
                      font='TkDefaultFont', padx=10, pady=8, borderwidth=0, highlightthickness=0)
        bar = ttk.Scrollbar(frame, command=box.yview)
        box.scrollbar = bar
        bar.pack(side='right', fill='y')
        box.pack(side='left', fill='both', expand=True)
        box.insert('1.0', value)
        box.configure(state='disabled', yscrollcommand=bar.set)
        return box

    def fit(self):
        left, top, right, bottom, x, y = self.area
        self.geometry(f'{self.width_px}x{min(300, bottom-top-80)}')
        self.update_idletasks()
        panels = [self.summary]
        if self.details and self.details.master.winfo_manager():
            panels.append(self.details)
        line_height = font.nametofont('TkDefaultFont').metrics('linespace')
        limit = (bottom-top-210)//line_height
        for index, panel in enumerate(panels):
            bar = panel.scrollbar
            if not bar.winfo_manager():
                bar.pack(side='right', fill='y', before=panel)
            self.update_idletasks()
            lines = (panel.count('1.0', 'end-1c', 'displaylines') or (0,))[0] + 1
            rows = min(max(2, lines), max(2, limit - (4 if len(panels)>1 and index==0 else 0)))
            panel.configure(height=rows)
            limit -= rows
            if rows >= lines:
                bar.pack_forget()
        self.update_idletasks()
        height = min(self.winfo_reqheight(), bottom-top-80)
        pos_x = max(left+8, min(x-self.width_px//2, right-self.width_px-8))
        pos_y = max(top+42, min(y-height//2, bottom-height-12))
        self.geometry(f'{self.width_px}x{height}+{pos_x}+{pos_y}')
        self.update_idletasks()

    def toggle_details(self):
        if self.details.master.winfo_manager():
            self.details.master.grid_remove()
            self.toggle.configure(text='▸ Details')
        else:
            self.details.master.grid()
            self.toggle.configure(text='▾ Details')
        self.fit()

    def approve(self):
        self.accepted = True
        self.destroy()

    def show(self):
        previous = self.grab_current()
        self.deiconify()
        self.wait_visibility()
        self.grab_set()
        self.cancel.focus_set()
        self.wait_window()
        if previous is not None and previous.winfo_exists():
            previous.grab_set()
        return self.accepted
