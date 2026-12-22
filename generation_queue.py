"""A queued series owns its render parameters and progress until completion."""
from dataclasses import dataclass
from typing import Callable
import tkinter as tk
from tkinter import font, ttk

from language import tr
from model_hints import pointer_work_area
from titlebar import bind_dialog_caption, restyle_tk_titlebar, set_program_icon
from theme import BORDER, DIALOG_PADDING, GOLD_LIGHT, PANEL_BG, TEXT, fit_result_name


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
        bind_dialog_caption(self.window)
        self.window.bind('<Map>', lambda e: restyle_tk_titlebar(self.window)
                         if e.widget is self.window else None, add='+')
        frame = ttk.Frame(self.window, padding=DIALOG_PADDING)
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
        self.cell_font = font.Font(root=self.list, font=ttk.Style(self.list).lookup('Queue.Treeview','font'))
        self.prompt_hint = QueuePromptHint(self.list)
        self.resize_pending = None
        for event in ('<Configure>', '<B1-Motion>', '<ButtonRelease-1>'):
            self.list.bind(event, self.schedule_refresh, add='+')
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

    def schedule_refresh(self, _event):
        if self.resize_pending is None:
            self.resize_pending = self.list.after_idle(self.refresh)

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
        if self.resize_pending is not None:
            self.list.after_cancel(self.resize_pending)
            self.resize_pending = None
        app = self.app
        widths = [self.list.column(c,'width') - 4 for c in self.list['columns']]
        clipped = {}
        jobs = ([app.series] if app.series else []) + list(app.waiting)
        obsolete = set(self.list.get_children())
        for job in jobs:
            key = str(id(job))
            state = ('Pausiert' if app.queue_paused else 'Läuft') if job is app.series else 'Wartet'
            prompt_line = ' '.join(job.prompt.split())
            full = (tr(state), f'{job.completed}/{job.total}', job.model, prompt_line)
            values = tuple(fit_result_name(text,self.cell_font.measure,width)
                           for text,width in zip(full,widths))
            if values[-1] != prompt_line:
                clipped[key] = job.prompt
            if key in obsolete:
                obsolete.remove(key)
                self.list.item(key, values=values)
            else:
                self.list.insert('', 'end', iid=key, values=values)
        for key in obsolete:
            self.list.delete(key)
        self.prompt_hint.update_rows(clipped)
        self.update_remove()


class QueuePromptHint:
    """Keep the original prompt available only over its elided table cell."""
    def __init__(self, tree):
        self.tree = tree
        self.prompts = {}
        self.row = self.timer = self.popup = self.viewport = None
        tree.bind('<Motion>', self.motion, add='+')
        for event in ('<Leave>', '<ButtonPress-1>', '<Unmap>', '<Destroy>', '<Escape>'):
            tree.bind(event, self.dismiss, add='+')
        for event in ('<MouseWheel>', '<Button-4>', '<Button-5>'):
            tree.bind(event, self.wheel, add='+')
        tree.bind('<KeyPress>', self.dismiss, add='+')

    def hit(self, x, y):
        if self.tree.identify_region(x,y) == 'cell' and self.tree.identify_column(x) == '#4':
            row = self.tree.identify_row(y)
            if row in self.prompts:
                return row
        return None

    def pointer_row(self):
        x,y = self.tree.winfo_pointerxy()
        return self.hit(x-self.tree.winfo_rootx(), y-self.tree.winfo_rooty())

    def update_rows(self, prompts):
        self.prompts = prompts
        if self.row and self.row != self.pointer_row():
            self.dismiss()

    def motion(self, event):
        row = self.hit(event.x,event.y)
        if row != self.row:
            self.dismiss()
            if row:
                self.row = row
                self.timer = self.tree.after(450,self.show)

    def dismiss(self, _event=None):
        self.row = None
        if self.timer is not None:
            self.tree.after_cancel(self.timer)
            self.timer = None
        if self.popup is not None:
            self.popup.destroy()
            self.popup = self.viewport = None

    def wheel(self, event):
        if self.viewport and self.viewport.yview() != (0.0,1.0):
            up = event.num == 4 or (event.num != 5 and event.delta > 0)
            self.viewport.yview_scroll(-3 if up else 3,'units')
            return 'break'
        self.dismiss()

    def show(self):
        self.timer = None
        if self.row != self.pointer_row() or self.row not in self.prompts:
            self.dismiss()
            return
        px, py = self.tree.winfo_pointerxy()
        left, top, right, bottom = pointer_work_area(self.tree,px,py)
        popup = self.popup = tk.Toplevel(self.tree)
        popup.withdraw()
        popup.overrideredirect(True)
        popup.attributes('-topmost',True)
        canvas = self.viewport = tk.Canvas(popup, bg=PANEL_BG, highlightthickness=1,
                                           highlightbackground=BORDER, borderwidth=0, yscrollincrement=16)
        canvas.pack(fill='both', expand=True)
        width = max(1,min(self.tree.winfo_pixels('300p'),right-left-24))
        label = tk.Label(canvas, text=self.prompts[self.row], wraplength=width, justify='left',
                         bg=PANEL_BG, fg=TEXT, padx=8, pady=5)
        canvas.create_window(0,0,window=label,anchor='nw')
        w,h = label.winfo_reqwidth(),label.winfo_reqheight()
        below,above = bottom-py-18,py-top-12
        use_below = h+2 <= below or below >= above
        visible = min(h,max(1,(below if use_below else above)-2))
        canvas.configure(width=w,height=visible,scrollregion=(0,0,w,h))
        x = max(left,min(px+14,right-w-2))
        y = py+18 if use_below else py-12-visible-2
        popup.geometry(f'+{x}+{y}')
        popup.deiconify()
