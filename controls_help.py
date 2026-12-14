"""RestoRenate's responsive F1 guide with Dreamhild's actions."""
from language import tr
import tkinter as tk
from tkinter import font, ttk
from theme import BORDER, GOLD_LIGHT, PANEL_BG, SECONDARY_BG, TEXT

GUIDE_COLUMNS = (
    (
        ('Ansicht und Ergebnisse', (
            ('Start', 'Eine neue Bildreihe beginnen, auch bei gleichem Seed'),
            ('Variante berechnen', 'Die aktuelle Bildreihe um eine Bearbeitung ergänzen'),
            ('Bild öffnen …', 'Bildreihe öffnen, auch ohne Grundbild ansehen'),
            ('Bild auf / Bild ab', 'Auch beim Generieren durch Ergebnisse blättern'),
            ('Linke Maustaste + Ziehen', 'Trennlinie im Vergleich verschieben'),
            ('← / →', 'Nach einem Klick ins Bild die Trennlinie fein verschieben'),
            ('Mausrad', 'Am Mauszeiger zoomen'),
            ('Mitteltaste + Ziehen', 'Vergrößerte Ansicht verschieben'),
            ('Strg + 1', '100-%-Ansicht'),
            ('Strg + 0 / Doppelklick / Esc', 'Bild einpassen, höchstens auf 100 %'),
            ('F1', 'Bedienhilfe öffnen oder schließen'),
        )),
        ('LUT', (
            ('C', 'LUT ein- oder ausschalten'),
            ('C halten + ← / →', 'Vorherige oder nächste LUT auswählen'),
            ('C halten + ↑ / ↓', 'Stärke um 5 Prozentpunkte ändern'),
            ('Umschalt + Mausrad', 'Über dem Regler die Stärke um 5 Prozentpunkte ändern'),
            ('Doppelklick auf den Regler', 'Stärke auf 100 % zurücksetzen'),
            ('Beibehalten', 'LUT und Stärke für weitere Bilder übernehmen'),
            ('LUT anwenden', 'Beim Generieren zusätzlich eine Variante mit LUT speichern'),
            ('Variante mit LUT erstellen', 'Angezeigtes Bild mit LUT als neue PNG-Datei speichern'),
        )),
    ),
    (
        ('Modell und Prompts', (
            ('Berechnung', 'Gerät für die Bildgenerierung wählen und Dreamhild neu starten'),
            ('Beim Generieren', 'Prompts, Seed, Variantenanzahl und 3D-Brille für den nächsten Start ändern'),
            ('Modell wechseln', 'Beide Promptfelder unverändert beibehalten'),
            ('Auf Modellvorgabe zurücksetzen', 'Prompts, Grundgröße, Variantenanzahl, Seed und Ausgabe zurücksetzen'),
            ('Beide Prompts zurücksetzen', 'Nur die Promptfelder zurücksetzen, auch bei leeren Vorgaben'),
            ('Prompts → Beispiele', 'Ein Motiv wählen und die verfügbaren Promptfelder ersetzen'),
            ('Prompt speichern …', 'Prompt und, falls vorhanden, Negativprompt speichern'),
            ('Prompt verbessern', 'Vorschlag in der Prompt-Assistenz prüfen und bei Bedarf übernehmen'),
            ('Upscale', '2×, 4×, Bildhöhe oder Seitenlänge wählen. Nur Hires- und Refine-Ergebnisse lassen sich auch verkleinern.'),
            ('Hires Fix · Latent 2-Pass', 'Zweimal verfeinern. Den Upscaler nur für größere Ausgaben wählen.'),
            ('Hires-Upscaler', 'Vor der Verfeinerung auf die doppelte Grundgröße skalieren'),
            ('Ausgabe-Upscaler', 'Nach der Verfeinerung weiter vergrößern. Maus über den Namen halten, um die Wirkung zu sehen.'),
            ('3D-Brille', 'LoRA für SDXL, Illustrious und Pony ein- oder ausschalten'),
            ('Negative Embeddings', 'Per Häkchen wählen. Maus über einen Eintrag halten, um die Wirkung zu sehen.'),
        )),
        ('Prompt-Assistenz', (
            ('Im Chat scrollen', 'Hochscrollen pausiert das Mitlaufen, am Ende geht es weiter'),
            ('Enter', 'Nachricht senden'),
            ('Umschalt + Enter', 'Neue Zeile beginnen'),
            ('Neue markieren', 'Nur die zuletzt vorgeschlagenen Entwürfe auswählen'),
            ('Auswahl aufheben', 'Alle Markierungen entfernen'),
            ('Bearbeiten', 'Entwurf direkt im Chat ändern'),
            ('Strg + Enter', 'Bearbeitung des Entwurfs abschließen'),
            ('Prompt übernehmen', 'Entwurf ins Promptfeld übertragen'),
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
        self.unit = self.bold.measure('0')
        self.panels = []
        self.labels = []
        self.rows = []
        self.columns = 0
        self.pending_scroll = None
        for sections in GUIDE_COLUMNS:
            panel = tk.Frame(self.body, bg=SECONDARY_BG, padx=10, pady=6)
            panel.columnconfigure(1, weight=1)
            self.panels.append(panel)
            row = 0
            for heading, entries in sections:
                if row:
                    tk.Frame(panel, bg=BORDER, height=1).grid(row=row, column=0, columnspan=2,
                                                               sticky='ew', pady=(7, 6))
                    row += 1
                title = tk.Label(panel, bg=SECONDARY_BG, fg=TEXT, font=self.bold)
                title.grid(row=row, column=0, columnspan=2, sticky='w', pady=(1, 4))
                self.labels.append((title, heading))
                row += 1
                for key, action in entries:
                    shortcut = tk.Label(panel, bg=SECONDARY_BG, fg=GOLD_LIGHT, font=self.bold, justify='right',
                                        padx=0, borderwidth=0, highlightthickness=0)
                    shortcut.grid(row=row, column=0, sticky='ne', padx=(0, 9))
                    description = tk.Label(panel, bg=SECONDARY_BG, fg=TEXT, justify='left',
                                           padx=0, borderwidth=0, highlightthickness=0)
                    description.grid(row=row, column=1, sticky='nw')
                    self.labels.extend(((shortcut, key), (description, action)))
                    self.rows.append((shortcut, description))
                    row += 1
        self.canvas.bind('<Configure>', lambda event: self.arrange(event.width, self.winfo_width()))
        self.body.bind('<Configure>', self.schedule_scroll)
        parent.bind('<MouseWheel>', self.scroll)
        parent.bind('<Button-4>', lambda event: self.scroll(event, -1))
        parent.bind('<Button-5>', lambda event: self.scroll(event, 1))

    def arrange(self, canvas_width, viewport_width):
        # Use the full viewport to keep the breakpoint stable when the scrollbar appears.
        columns = 2 if viewport_width >= max(760, 84 * self.unit) else 1
        if self.columns != columns:
            self.columns = columns
            for index, panel in enumerate(self.panels):
                panel.grid(row=index // columns, column=index % columns, sticky='nsew',
                           padx=((4, 0) if index else (0, 4)) if columns == 2 else 0,
                           pady=(8 if index and columns == 1 else 0, 0))
            for col in range(2):
                self.body.columnconfigure(col, weight=int(col < columns),
                                          uniform='guide' if col < columns else '')
        width = max(60, (canvas_width - 8 * (columns - 1)) // columns - 20)
        keys = min(19 * self.unit, int(width * .40))
        for key, action in self.rows:
            key.configure(wraplength=max(24, keys - 12))
            action.configure(wraplength=max(30, width - keys - 5))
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
    dialog.transient(parent)
    dialog.configure(bg=PANEL_BG)
    heading_font = font.nametofont('TkDefaultFont').copy()
    heading_font.configure(size=17, weight='bold')
    dialog.heading_font = heading_font
    heading = tk.Label(dialog, fg=GOLD_LIGHT, bg=PANEL_BG, font=heading_font)
    heading.pack(anchor='w', padx=16, pady=(10, 6))
    close_button = ttk.Button(dialog, command=dialog.destroy)
    close_button.pack(side='bottom', pady=(6, 10))
    panels = GuidePanels(dialog)
    panels.pack(fill='both', expand=True, padx=12)

    dialog.title(tr('Bedienhilfe'))
    heading.configure(text=tr('Bedienhilfe'))
    for label, text in panels.labels:
        label.configure(text=tr(text))
    close_button.configure(text=tr('Schließen'))
    dialog.bind('<Escape>', lambda _event: dialog.destroy())
    dialog.bind('<F1>', lambda _event: dialog.destroy())
    width = min(max(1080, 130 * panels.unit), dialog.winfo_screenwidth() - 48)
    height_limit = max(220, dialog.winfo_screenheight() - 88)
    dialog.minsize(min(400, width), min(250, height_limit))
    dialog.geometry(f'{width}x{height_limit}')
    dialog.update_idletasks()
    # A withdrawn toplevel may not have laid out its canvas yet.
    panels.arrange(width - 24, width - 24)
    dialog.update_idletasks()
    height = min(height_limit, panels.body.winfo_reqheight() + heading.winfo_reqheight()
                 + close_button.winfo_reqheight() + 56)
    x = max(0, min(dialog.winfo_screenwidth() - width, parent.winfo_rootx() + (parent.winfo_width() - width) // 2))
    y = max(0, min(dialog.winfo_screenheight() - height - 48, parent.winfo_rooty() + (parent.winfo_height() - height) // 2))
    dialog.geometry(f'{width}x{height}+{x}+{y}')
    dialog.deiconify()
    dialog.focus_set()
    return dialog
