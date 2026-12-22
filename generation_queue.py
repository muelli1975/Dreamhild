"""A queued series owns its render parameters and progress until completion."""
from dataclasses import dataclass
from typing import Callable
import tkinter as tk
from tkinter import ttk

from language import tr
from titlebar import set_program_icon
from theme import BORDER, GOLD_LIGHT, PANEL_BG


@dataclass(eq=False)
class Series:
    model: str
    prompt: str
    total: int
    keys: tuple
    source: tuple
    render: Callable
    completed: int = 0


class QueueWindow:
    def __init__(self, app):
        self.app = app
        self.window = tk.Toplevel(app.win)
        self.window.withdraw()
        self.window.configure(background=PANEL_BG)
        self.window.title(tr('Warteschlange'))
        self.window.transient(app.win)
        set_program_icon(self.window)
        frame = ttk.Frame(self.window, padding=12)
        frame.pack(fill='both', expand=True)
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        edge = tk.Frame(frame, background=BORDER, borderwidth=0, highlightthickness=0)
        edge.grid(row=0, column=0, sticky='nsew')
        self.list = ttk.Treeview(edge, style='Queue.Treeview', show='headings', selectmode='browse',
                                 columns=('state', 'count', 'model', 'prompt'), height=8)
        for key, label, width in [('state', 'Status', 100), ('count', 'Bilder', 80),
                                  ('model', 'Modell', 170), ('prompt', 'Prompt', 280)]:
            self.list.heading(key, text=tr(label))
            self.list.column(key, width=width, stretch=key == 'prompt', minwidth=60)
        self.list.pack(fill='both', expand=True, padx=1, pady=1)
        self.list.bind('<FocusIn>', lambda _: edge.configure(background=GOLD_LIGHT))
        self.list.bind('<FocusOut>', lambda _: edge.configure(background=BORDER))
        bar = ttk.Scrollbar(frame, command=self.list.yview)
        bar.grid(row=0, column=1, sticky='ns')
        self.list.configure(yscrollcommand=bar.set)
        self.remove = ttk.Button(frame, text=tr('Auftrag entfernen'), command=self.remove_selected,
                                 style='Input.TButton')
        self.remove.grid(row=1, column=0, sticky='w', pady=(8,0))
        ttk.Button(frame, text=tr('Schließen'), command=self.window.destroy,
                   style='Input.TButton').grid(row=1, column=0, sticky='e', pady=(8,0))
        self.list.bind('<<TreeviewSelect>>', lambda _: self.update_remove())
        self.window.bind('<Escape>', lambda _: self.window.destroy())
        self.refresh()
        self.window.deiconify()

    def update_remove(self):
        chosen = self.list.selection()
        waiting = any(str(id(job)) in chosen for job in self.app.waiting)
        self.remove.configure(state='normal' if waiting else 'disabled')

    def remove_selected(self):
        chosen = self.list.selection()
        for job in self.app.waiting:
            if str(id(job)) in chosen:
                self.app.waiting.remove(job)
                self.app.update_queue()
                break

    def refresh(self):
        app = self.app
        jobs = ([app.series] if app.series else []) + list(app.waiting)
        obsolete = set(self.list.get_children())
        for job in jobs:
            key = str(id(job))
            state = ('Pausiert' if app.queue_paused else 'Läuft') if job is app.series else 'Wartet'
            values = (tr(state), f'{job.completed}/{job.total}', job.model, ' '.join(job.prompt.split())[:100])
            if key in obsolete:
                obsolete.remove(key)
                self.list.item(key, values=values)
            else:
                self.list.insert('', 'end', iid=key, values=values)
        for key in obsolete:
            self.list.delete(key)
        self.update_remove()
