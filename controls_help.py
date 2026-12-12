"""RestoRenate's responsive F1 guide with Dreamhild's actions."""
from language import tr
import tkinter as tk
from tkinter import font, ttk
from theme import BORDER, GOLD_LIGHT, PANEL_BG, SECONDARY_BG, TEXT

GUIDE_COLUMNS = (
    (('Bild und Varianten', (
        ('Grundbild', 'Ohne HiRes generieren. Ein leeres Seed-Feld wählt einen Zufallsseed.'),
        ('Prompt-Assistent', 'Enter sendet, Umschalt+Enter beginnt eine neue Zeile. „Prompt übernehmen“ verwendet nur diesen Entwurf. Für eine Serie mehrere Entwürfe anhaken und „Auswahl generieren“ wählen. Text speichern exportiert den Verlauf, eine Antwort oder die aktuellen Entwürfe.'),
        ('Chatverlauf', 'Mit dem Mausrad auch über den Entwürfen blättern. Am unteren Rand folgt der Verlauf der Antwort. Beim Zurückscrollen bleibt die Leseposition erhalten.'),
        ('Sprachmodell', 'Unter Sprachmodell kannst du eine lokale GGUF-Datei öffnen. Dreamhild merkt sich diese Datei. Über dasselbe Menü wechselst du zurück zu Qwen3.5-4B.'),
        ('Zielgröße', '2160 px kurze Seite ergibt bei 9:16 eine Ausgabe von 2160 × 3840 px. Die Original-HiRes-Workflows enden bei 2160 px Höhe.'),
        ('Modellvorgabe', 'Unter „Preset“ erneut auswählen. Setzt beide Prompts, Grundgröße, Verfahren, Zielgröße, Upscaler, Seed und Varianten auf die Modellvorgabe.'),
        ('Rechtsklick im Text', 'Textmenü mit Ausschneiden, Kopieren, Einfügen und Alles auswählen. Umschalt + F10 öffnet es an der Einfügemarke.'),
        ('Generieren', 'Übernimmt den aktuellen Text. Während der Berechnung kannst du den nächsten Prompt schreiben.'),
        ('Statuszeile', 'Zeigt den aktuellen Arbeitsschritt und seinen Fortschritt. Bei der Kachelverfeinerung bleibt das ganze Bild in der Vorschau.'),
        ('Variante berechnen', 'Verwendet das angezeigte Grundbild und dessen gespeicherte Prompts und Seed.'),
        ('Varianten pro Bild', '1 bis 100 Bilder. Ein fester Seed zählt weiter, ein leeres Feld ergibt verschiedene Zufalls-Seeds.'),
        ('Nach Variante stoppen', 'Die laufende Variante einschließlich HiRes beenden und die übrigen auslassen.'),
        ('Aus PNG übernehmen …', 'Einen eindeutigen Seed aus der PNG lesen.'),
        ('Strg + O', 'Gespeichertes Dreamhild-Grundbild öffnen.'),
    )), ('Modelldownloads', (
        ('Vorab laden', 'Die ausgewählten Modelle im Unterordner models des Programmordners vorbereiten.'),
        ('Ausblenden', 'Der Download läuft weiter. Mit einem vorhandenen Modell kannst du generieren.'),
        ('Abbrechen', 'Teil-Downloads werden beim nächsten Laden fortgesetzt.'),
    ))),
    (('Vorschau', (
        ('Linke Maustaste', 'Trennlinie ziehen.'),
        ('← / →', 'Nach einem Klick in die Vorschau die Trennlinie versetzen.'),
        ('Mausrad', 'Am Mauszeiger zoomen.'),
        ('Mitteltaste + Ziehen', 'Den vergrößerten Ausschnitt verschieben.'),
        ('Strg + 1', '100-%-Ansicht.'),
        ('Strg + 0 / Esc / Doppelklick', 'Ansicht einpassen.'),
        ('Bild auf / Bild ab', 'Vorheriges oder nächstes Ergebnis.'),
        ('F1', 'Bedienhilfe öffnen oder schließen.'),
    )),),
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
    width = min(max(900, 110 * panels.unit), dialog.winfo_screenwidth() - 48)
    height_limit = max(220, dialog.winfo_screenheight() - 88)
    dialog.minsize(min(400, width), min(250, height_limit))
    dialog.geometry(f'{width}x{height_limit}')
    dialog.update_idletasks()
    # A withdrawn toplevel may not have laid out its canvas yet.
    panels.arrange(width - 24, width - 24)
    dialog.update_idletasks()
    height = min(height_limit, panels.body.winfo_reqheight() + heading.winfo_reqheight()
                 + close_button.winfo_reqheight() + 38)
    x = max(0, min(dialog.winfo_screenwidth() - width, parent.winfo_rootx() + (parent.winfo_width() - width) // 2))
    y = max(0, min(dialog.winfo_screenheight() - height - 48, parent.winfo_rooty() + (parent.winfo_height() - height) // 2))
    dialog.geometry(f'{width}x{height}+{x}+{y}')
    dialog.deiconify()
    dialog.focus_set()
    return dialog
