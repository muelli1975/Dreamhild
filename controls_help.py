"""RestoRenate's responsive F1 guide with Dreamhild's actions."""
import ui_standard as ui
from dialog_buttons import DialogButton
from titlebar import bind_dialog_caption
from language import tr
from pathlib import Path
from model_hints import pointer_work_area
import tkinter as tk
from tkinter import font, ttk
from theme import BORDER, GOLD_LIGHT, PANEL_BG, SECONDARY_BG, TEXT

# Keep F1 for shortcuts and choices whose consequences are easy to miss.
# Model descriptions belong in the selection tooltips.
GUIDE_COLUMNS = (
    (
        ('Ansicht und Ergebnisse', (
            ('Klick ins Vorschaubild', 'Trennlinie an die angeklickte Stelle versetzen'),
            ('Trennlinie mit der linken Maustaste ziehen', 'Vorher und Nachher vergleichen'),
            ('Doppelklick auf den Griff', 'Trennlinie zentrieren'),
            ('← / →', 'Nach einem Klick ins Vorschaubild die Trennlinie verschieben'),
            ('Mausrad', 'Ansichtszoom'),
            ('Mitteltaste + Ziehen', 'Vergrößerte Ansicht verschieben'),
            ('Strg + 1', '100-%-Ansicht'),
            ('Z halten', 'Temporäre 100-%-Ansicht'),
            ('Strg + 0 / Esc / Doppelklick ins Bild', 'Ansicht einpassen'),
            ('Linkes Vergleichsbild', 'Ab zwei Varianten im Menü oben links auswählen'),
            ('Bild auf / Bild ab', 'Vorheriges / nächstes Ergebnis'),
            ('Entf in der Warteschlange', 'Ausgewählte wartende oder fehlgeschlagene Aufträge entfernen'),
            ('F1', 'Bedienhilfe öffnen oder schließen'),
        )),
    ),
    (
        ('LUT', (
            ('C', 'LUT ein-/ausschalten'),
            ('Mauszeiger über einem LUT-Eintrag', 'Farblook vorübergehend anzeigen'),
            ('Beibehalten', 'LUT und Stärke für weitere Bilder übernehmen'),
            ('C halten + ← / →', 'Durch Looks blättern'),
            ('C halten + ↑ / ↓', 'LUT-Stärke um 5 Prozentpunkte ändern'),
            ('Umschalt + Mausrad über dem Regler', 'LUT-Stärke um 5 Prozentpunkte ändern'),
            ('Doppelklick auf den Regler', 'Stärke auf 100 % zurücksetzen'),
        )),
        ('Prompt-Assistenz', (
            ('Enter im Chat', 'Nachricht senden'),
            ('Umschalt + Enter im Chat', 'Zeilenumbruch einfügen'),
            ('Strg + Enter beim Bearbeiten eines Entwurfs', 'Bearbeitung abschließen'),
        )),
    ),
)


class GuidePanels(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=PANEL_BG)
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(self, bg=PANEL_BG, highlightthickness=0, width=1, height=1)
        self.canvas.grid(row=0, column=0, sticky='nsew')
        self.scrollbar = ttk.Scrollbar(self, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.body = tk.Frame(self.canvas, bg=PANEL_BG)
        self.window_item = self.canvas.create_window(0, 0, anchor='nw', window=self.body)
        self.bold = font.nametofont('TkDefaultFont').copy()
        self.bold.configure(weight='bold')
        self.scale = self.winfo_fpixels('1i') / 96
        self.panels = []
        self.labels = []
        self.rows = []
        self.columns = 0
        self.pending_scroll = None
        self.canvas.bind('<Configure>', lambda event: self.arrange(event.width, self.winfo_width()))
        self.body.bind('<Configure>', self.schedule_scroll)
        parent.bind('<MouseWheel>', self.scroll)
        parent.bind('<Button-4>', lambda event: self.scroll(event, -1))
        parent.bind('<Button-5>', lambda event: self.scroll(event, 1))

    def px(self, logical):
        return round(logical * self.scale)

    def build_columns(self, columns):
        for panel in self.panels:
            panel.destroy()
        self.panels.clear()
        self.labels.clear()
        self.rows.clear()
        self.columns = columns
        # The existing two-column order keeps related topics together. At other
        # widths, move complete topics and balance the number of shortcuts.
        if columns == 2:
            groups = GUIDE_COLUMNS
        else:
            groups = [[] for _ in range(columns)]
            heights = [0] * columns
            for block in GUIDE_COLUMNS:
                for heading, entries in block:
                    index = min(range(columns), key=heights.__getitem__)
                    groups[index].append((heading, entries))
                    heights[index] += len(entries) + 2
        self.row_height = self.px(30)
        self.text_font = font.nametofont('TkDefaultFont')
        ascent = max(f.metrics('ascent') for f in (self.bold, self.text_font))
        descent = max(f.metrics('descent') for f in (self.bold, self.text_font))
        base = max(self.px(ui.GAP_LABEL), (self.row_height - ascent - descent) // 2)

        def padding(face):
            return (base + ascent - face.metrics('ascent'), base + descent - face.metrics('descent'))

        for index, sections in enumerate(groups):
            panel = tk.Frame(self.body, bg=SECONDARY_BG, padx=self.px(ui.INSET), pady=self.px(ui.HALF_CONTROL))
            panel.columnconfigure(1, weight=1)
            panel.grid(row=0, column=index, sticky='nsew',
                       padx=(self.px(ui.HALF_CONTROL) if index else 0, self.px(ui.HALF_CONTROL) if index + 1 < columns else 0))
            self.panels.append(panel)
            row = 0
            for heading, entries in sections:
                if row:
                    tk.Frame(panel, bg=BORDER, height=1).grid(row=row, column=0, columnspan=2,
                                                               sticky='ew', pady=(self.px(ui.GAP_CONTROL), self.px(ui.GAP_CONTROL) - 1))
                    row += 1
                panel.rowconfigure(row, minsize=self.px(28) + self.px(ui.GAP_LABEL))
                title = tk.Label(panel, bg=SECONDARY_BG, fg=TEXT, font=self.bold, padx=0, pady=0, anchor='w', justify='left')
                title.grid(row=row, column=0, columnspan=2, sticky='w', pady=(0, self.px(ui.GAP_LABEL)))
                self.labels.append((title, heading))
                row += 1
                for key, action in entries:
                    panel.rowconfigure(row, minsize=self.row_height)
                    shortcut = tk.Label(panel, bg=SECONDARY_BG, fg=GOLD_LIGHT, font=self.bold, justify='right',
                                        padx=0, pady=0, borderwidth=0, highlightthickness=0)
                    shortcut.grid(row=row, column=0, sticky='ne', padx=(0, self.px(ui.GAP_CONTROL)), pady=padding(self.bold))
                    description = tk.Label(panel, bg=SECONDARY_BG, fg=TEXT, justify='left',
                                           padx=0, pady=0, borderwidth=0, highlightthickness=0)
                    description.grid(row=row, column=1, sticky='nw', padx=(self.px(ui.GAP_CONTROL), 0), pady=padding(self.text_font))
                    self.labels.extend(((shortcut, key), (description, action)))
                    self.rows.append((shortcut, description))
                    row += 1
        for label, source in self.labels:
            label.configure(text=tr(source))
        for index in range(3):
            self.body.columnconfigure(index, weight=int(index < columns),
                                      uniform='guide' if index < columns else '')

    def arrange(self, canvas_width, viewport_width):
        logical = (viewport_width + 2 * self.px(16)) / self.scale
        columns = 3 if logical >= 1250 else 2 if logical >= 820 else 1
        if columns != self.columns:
            self.build_columns(columns)
        width = max(60, (canvas_width - 2 * self.px(ui.HALF_CONTROL) * (columns - 1)) // columns
                    - 2 * self.px(ui.INSET))
        available = width - 2 * self.px(ui.GAP_CONTROL) - 2
        for panel in self.panels:
            rows = [(key, action) for key, action in self.rows if key.master is panel]
            natural = max((self.bold.measure(key.cget('text')) for key, _ in rows), default=0)
            keys = min(natural, int(available * .44))
            for key, action in rows:
                key.configure(wraplength=max(24, keys))
                action.configure(wraplength=max(30, available - keys))
        for label, _ in self.labels:
            if int(label.grid_info()['columnspan']) == 2:
                label.configure(wraplength=max(30, width - 4))
        self.canvas.itemconfigure(self.window_item, width=canvas_width)
        self.schedule_scroll()

    def schedule_scroll(self, _event=None):
        if self.pending_scroll is None:
            self.pending_scroll = self.after_idle(self.update_scroll)

    def update_scroll(self):
        self.pending_scroll = None
        self.canvas.configure(scrollregion=self.canvas.bbox(self.window_item))
        needed = self.body.winfo_reqheight() > self.canvas.winfo_height()
        if needed and not self.scrollbar.winfo_manager():
            self.scrollbar.grid(row=0, column=1, sticky='ns')
        elif not needed and self.scrollbar.winfo_manager():
            self.scrollbar.grid_remove()
            self.canvas.yview_moveto(0)

    def scroll(self, event, steps=None):
        if not self.scrollbar.winfo_ismapped():
            return
        if steps is None:
            steps = (event.delta < 0) - (event.delta > 0)
        self.canvas.yview_scroll(steps, 'units')
        return 'break'


def controls_dialog(parent):
    dialog = tk.Toplevel(parent)
    dialog.withdraw()
    bind_dialog_caption(dialog)
    dialog.attributes('-alpha', 0)
    dialog.transient(parent)
    if dialog.tk.call('tk', 'windowingsystem') == 'win32':
        dialog.iconbitmap(str(Path(__file__).resolve().parent / 'assets/dreamhild.ico'))
    dialog.configure(bg=PANEL_BG)
    heading_font = font.nametofont('TkDefaultFont').copy()
    heading_font.configure(size=17, weight='bold')
    dialog.heading_font = heading_font
    heading = tk.Label(dialog, fg=GOLD_LIGHT, bg=PANEL_BG, font=heading_font)
    panels = GuidePanels(dialog)
    px = panels.px
    heading.pack(anchor='w', padx=px(ui.INSET), pady=(px(ui.INSET), px(ui.GAP_CONTROL)))
    close_button = DialogButton(dialog, command=dialog.destroy)
    close_button.pack(side='bottom', pady=(px(ui.GAP_LABEL), px(ui.GAP_CONTROL)))
    panels.pack(fill='both', expand=True, padx=panels.px(ui.INSET))

    dialog.title(tr('Bedienhilfe'))
    heading.configure(text=tr('Bedienhilfe'))
    for label, text in panels.labels:
        label.configure(text=tr(text))
    close_button.configure(text=tr('Schließen'))
    dialog.bind('<Escape>', lambda _event: dialog.destroy())
    dialog.bind('<F1>', lambda _event: dialog.destroy())
    cx = parent.winfo_rootx() + parent.winfo_width() // 2
    cy = parent.winfo_rooty() + parent.winfo_height() // 2
    left, top, right, bottom = pointer_work_area(parent, cx, cy)
    available = right - left - panels.px(48)
    width = min(available, panels.px(1040 if available >= panels.px(820) else 620))
    height_limit = max(220, bottom - top - panels.px(52))
    dialog.minsize(min(400, width), min(220, height_limit))

    # Measure after mapping: native fonts, wrapping and the actual button bar
    # are now laid out. The transparent window stays invisible until it fits.
    dialog.geometry(f'{width}x{height_limit}')
    dialog.deiconify()
    dialog.update_idletasks()
    chrome = dialog.winfo_height() - panels.canvas.winfo_height()
    height = panels.body.winfo_reqheight() + chrome
    if height > height_limit and available >= panels.px(1250):
        # Use the third column on opening only when it reduces vertical overflow.
        wider = min(available, panels.px(1360))
        dialog.geometry(f'{wider}x{height_limit}')
        dialog.update_idletasks()
        wide_height = panels.body.winfo_reqheight() + chrome
        if wide_height < height:
            width, height = wider, wide_height
    height = min(height, height_limit)
    # Tk places the outer frame but measures the client area. Reserve room
    # for the native window frame as well as respecting the monitor work area.
    x = max(left, min(right - width - panels.px(16), cx - width // 2))
    y = max(top, min(bottom - height - panels.px(48), cy - height // 2))
    dialog.geometry(f'{width}x{height}+{x}+{y}')
    dialog.update_idletasks()
    dialog.attributes('-alpha', 1)
    dialog.focus_set()
    return dialog
