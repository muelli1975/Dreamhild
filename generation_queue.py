"""A queued series owns its render parameters and progress until completion."""
import ui_standard as ui
from dataclasses import dataclass, field
from typing import Callable
import tkinter as tk
from tkinter import font, ttk

from dialog_buttons import DialogButton
from language import tr
from windows_dpi import pixels
from model_hints import pointer_work_area
from titlebar import bind_dialog_caption, restyle_tk_titlebar, set_program_icon
from theme import APP_BG, BORDER, DIALOG_PADDING, HOVER_BG, SECONDARY_BG, TEXT, fit_result_name


def style_table_headings(tree):
    """Keep Tk's native headings and hit areas, drawing each shared edge once."""
    from tkinter import PhotoImage

    style = ttk.Style(tree)
    element = 'Column.rules'
    if element not in style.element_names():
        # The transparent centre keeps the theme's normal and active cell colours.
        def rules(divider):
            image = PhotoImage(master=tree, width=132, height=36)
            image.put(BORDER, to=(0, 34, 132, 36))
            if divider:
                image.put(BORDER, to=(130, 0, 132, 36))
            return image

        normal, last = rules(True), rules(False)
        tree._root()._heading_rules = normal, last
        style.element_create(element, 'image', normal, ('user1', last), border=2, padding=2, width=5, height=5, sticky='nsew')
        layout = style.layout('Treeview.Heading')
        style.layout('Queue.Treeview.Heading', [(element if name == 'Treeheading.border' else name, options)
                                                for name, options in layout])
    # Mark the final column without taking over Tk's pointer handling.
    tree.tk.call(tree, 'heading', tree['columns'][-1], 'state', 'user1')


@dataclass(eq=False)
class Series:
    model: str
    prompt: str
    total: int
    keys: tuple
    source: tuple
    render: Callable
    completed: int = 0
    failed: bool = False
    approved: dict = field(default_factory=dict)
    native_runtime_approved: bool = False


class QueueWindow:
    def __init__(self, app):
        self.app = app
        self.window = tk.Toplevel(app.win)
        self.window.withdraw()
        self.window.configure(background=APP_BG)
        self.window.title(tr('Warteschlange'))
        self.window.transient(app.win)
        set_program_icon(self.window)
        bind_dialog_caption(self.window)
        self.window.bind('<Map>', lambda e: restyle_tk_titlebar(self.window)
                         if e.widget is self.window else None, add='+')
        frame = ttk.Frame(self.window, style='Queue.TFrame', padding=DIALOG_PADDING)
        frame.pack(fill='both', expand=True)
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        holder = ttk.Frame(frame, style='Queue.TFrame')
        holder.grid(row=0, column=0, columnspan=2, sticky='nsew')
        holder.columnconfigure(0, weight=1)
        holder.rowconfigure(0, weight=1)
        self.list = ttk.Treeview(holder, style='Queue.Treeview', show='headings', selectmode='extended',
                                 columns=('state', 'count', 'model', 'prompt'), height=8)
        style_table_headings(self.list)
        self.list.tag_configure('odd', background=SECONDARY_BG)
        self.list.tag_configure('even', background=HOVER_BG)
        self.cell_font = font.Font(root=self.list, font=ttk.Style(self.list).lookup('Queue.Treeview','font'))
        px = pixels(self.window)
        status_width = max(px(100), self.cell_font.measure(tr('Abbruch läuft …')) + px(12))
        for key, label, width in [('state', 'Status', status_width), ('count', 'Bilder', px(80)),
                                  ('model', 'Modell', px(170)), ('prompt', 'Prompt', px(280))]:
            self.list.heading(key, text=tr(label))
            self.list.column(key, width=width, stretch=key == 'prompt', minwidth=px(60))
        self.list.grid(row=0, column=0, sticky='nsew')
        self.list.bind('<Delete>', self.remove_selected)
        modifier = 'Command' if self.window.tk.call('tk', 'windowingsystem') == 'aqua' else 'Control'
        for key in ('a', 'A'):
            self.list.bind(f'<{modifier}-{key}>', self.select_all)
        self.list.bind('<ButtonPress-1>', self.click_table, add='+')
        for area in (self.window, frame, holder):
            area.bind('<ButtonPress-1>', self.click_background, add='+')
        self.owner_click = app.win.bind('<ButtonPress-1>', self.clear_selection, add='+')
        self.window.bind('<Destroy>', self.detach_owner, add='+')
        self.window.bind('<Unmap>', self.on_hide, add='+')
        self.prompt_hint = QueuePromptHint(self.list)
        self.resize_pending = None
        for event in ('<Configure>', '<B1-Motion>', '<ButtonRelease-1>'):
            self.list.bind(event, self.schedule_refresh, add='+')
        bar = ttk.Scrollbar(holder, command=self.list.yview)
        bar.grid(row=0, column=1, sticky='ns')
        self.list.configure(yscrollcommand=bar.set)
        self.remove = DialogButton(frame, text=tr('Auftrag entfernen'), command=self.remove_selected)
        self.remove.grid(row=1, column=0, sticky='w', pady=(ui.GAP_CONTROL, 0))
        self.close = DialogButton(frame, text=tr('Schließen'), command=self.window.withdraw)
        self.close.grid(row=1, column=1, sticky='e', pady=(ui.GAP_CONTROL, 0))
        self.list.bind('<<TreeviewSelect>>', lambda _: self.update_remove())
        self.window.bind('<Escape>', lambda _: self.window.withdraw())
        self.window.protocol('WM_DELETE_WINDOW', self.window.withdraw)
        self.refresh()
        self.window.update_idletasks()
        parent = app.win
        cx = parent.winfo_rootx() + parent.winfo_width() // 2
        cy = parent.winfo_rooty() + parent.winfo_height() // 2
        left, top, right, bottom = pointer_work_area(parent, cx, cy)
        width = min(self.window.winfo_reqwidth(), max(1, right-left-16))
        height = min(self.window.winfo_reqheight(), max(1, bottom-top-56))
        self.window.geometry(f'{width}x{height}')
        self.initial_size = (width, height)

    def show(self):
        window = self.window
        if window.winfo_viewable():
            window.lift()
            return
        # The native Treeview gets its first paint only after the client is mapped.
        # Finish that paint while transparent, including after a previous withdraw.
        window.attributes('-alpha', 0.0)
        window.update_idletasks()
        # A withdrawn Tk window can still report its provisional Windows size.
        ui.place_dialog(window, 'queue', self.initial_size)
        self.initial_size = None
        window.deiconify()
        window.update()
        if window.winfo_exists() and window.winfo_viewable():
            window.update_idletasks()
            window.attributes('-alpha', 1.0)
            window.lift()

    def click_table(self, event):
        if (not self.list.identify_row(event.y)
                and self.list.identify_region(event.x, event.y) not in ('heading', 'separator')):
            self.clear_selection()
            return 'break'

    def click_background(self, event):
        if isinstance(event.widget, (tk.Toplevel, ttk.Frame)):
            self.clear_selection()

    def clear_selection(self, _event=None):
        if self.list.selection():
            self.list.selection_remove(self.list.selection())
            self.list.focus('')
            self.update_remove()

    def on_hide(self, event):
        if event.widget is self.window:
            self.clear_selection()

    def detach_owner(self, event):
        if event.widget is self.window:
            self.app.win.unbind('<ButtonPress-1>', self.owner_click)

    def update_language(self):
        self.window.title(tr('Warteschlange'))
        self.remove.configure(text=tr('Auftrag entfernen'))
        self.close.configure(text=tr('Schließen'))
        for key, label in zip(self.list['columns'], ('Status', 'Bilder', 'Modell', 'Prompt')):
            self.list.heading(key, text=tr(label))
        self.refresh()

    def schedule_refresh(self, _event):
        if self.resize_pending is None:
            self.resize_pending = self.list.after_idle(self.refresh)

    def select_all(self, _event):
        self.list.selection_set(self.list.get_children())
        return 'break'

    def removable(self):
        jobs = list(self.app.waiting)
        if self.app.series and self.app.series.failed:
            jobs.append(self.app.series)
        chosen = set(self.list.selection())
        return [job for job in jobs if str(id(job)) in chosen]

    def update_remove(self):
        self.remove.configure(state='normal' if self.removable() else 'disabled')

    def remove_selected(self, _event=None):
        removed = self.removable()
        if removed:
            before = list(self.list.get_children())
            cursor = self.list.focus() or self.list.selection()[0]
            index = before.index(cursor) if cursor in before else 0
            self.app.remove_jobs(removed)
            after = self.list.get_children()
            if after:
                selected = self.list.selection() or (after[min(index, len(after)-1)],)
                self.list.selection_set(selected)
                self.list.focus(selected[0])
                self.list.see(selected[0])
            self.list.focus_set()
        return 'break'

    def refresh(self):
        if self.resize_pending is not None:
            self.list.after_cancel(self.resize_pending)
            self.resize_pending = None
        app = self.app
        widths = [self.list.column(c,'width') - 4 for c in self.list['columns']]
        clipped = {}
        jobs = ([app.series] if app.series else []) + list(app.waiting)
        obsolete = set(self.list.get_children())
        for index, job in enumerate(jobs):
            tags = ('even' if index % 2 else 'odd',)
            key = str(id(job))
            state = ('Pausiert' if app.queue_paused else 'Läuft') if job is app.series else 'Wartet'
            if job is app.series and app.cancel.is_set():
                state = 'Abbruch läuft …'
            elif job.failed:
                state = 'Fehler'
            prompt_line = ' '.join(job.prompt.split())
            full = (tr(state), f'{job.completed}/{job.total}', job.model, prompt_line)
            values = tuple(fit_result_name(text,self.cell_font.measure,width)
                           for text,width in zip(full,widths))
            if values[-1] != prompt_line:
                clipped[key] = job.prompt
            if key in obsolete:
                obsolete.remove(key)
                self.list.item(key, values=values, tags=tags)
            else:
                self.list.insert('', 'end', iid=key, values=values, tags=tags)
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
                self.timer = self.tree.after(500,self.show)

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
        canvas = self.viewport = tk.Canvas(popup, bg="#303030", highlightthickness=1,
                                           highlightbackground="#858585", borderwidth=0, yscrollincrement=16)
        canvas.pack(fill='both', expand=True)
        width = max(1,min(self.tree.winfo_pixels('300p'),right-left-24))
        label = tk.Label(canvas, text=self.prompts[self.row], wraplength=width, justify='left',
                         bg="#303030", fg=TEXT, padx=10, pady=7, font=("Segoe UI", -self.tree.winfo_pixels("9p")))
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
