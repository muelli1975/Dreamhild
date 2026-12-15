"""Optional prompt fragments shared by every checkpoint in a model family."""
from dataclasses import dataclass
import re
import webbrowser
import tkinter as tk
from tkinter import ttk

from language import tr
from theme import GOLD, MUTED, SECONDARY_BG, TEXT


@dataclass(frozen=True)
class Snippet:
    title: str
    text: str
    note: str
    source: str
    kind: str = 'tags'


SOURCES = {
    'Lykon · Modellkarte': 'https://huggingface.co/Lykon/dreamshaper-8',
    'SG161222 · Modellkarte': 'https://huggingface.co/SG161222/Realistic_Vision_V5.1_noVAE',
    'Fooocus · SAI-Stile': 'https://github.com/lllyasviel/Fooocus/blob/main/sdxl_styles/sdxl_styles_sai.json',
    'Community · Promptgalerie': 'https://stablediffusion.fr/prompts',
    'Onoma AI · Modellkarte': 'https://huggingface.co/OnomaAIResearch/Illustrious-xl-early-release-v0',
    'Pony V6 XL · Modellkarte': 'https://huggingface.co/relimount/Pony_Diffusion_V6_XL/blob/main/README.md',
    'Community · Pony-Workflow': 'https://github.com/zombiehausAI/ComfyUI-Zombiehaus/blob/main/docs/guides/pony-v6-faces-and-quality.md',
    'Community · PonyXL-Leitfaden': 'https://docs.moescape.ai/image-and-video-generation-guide/ponyxl-model-guide',
    'Black Forest Labs · Promptbeispiel': 'https://help.bfl.ai/articles/7592221790-how-do-i-generate-quickly-with-flux-2-klein',
    'Black Forest Labs · Promptleitfaden': 'https://github.com/black-forest-labs/skills/blob/master/skills/flux-image-best-practices/AGENTS.md',
    'Community · Z-Image-Galerie': 'https://telegram.piratediffusion.com/en/examples/?page=8&s=rnu9tusdt7',
}

PORTRAIT = Snippet('Fotoporträt · ausführlich',
                   'weird eyes, mutated hands, ugly, drawing, illustration, low quality, watermark, tiling, mutation, '
                   'poorly drawn hands, poorly drawn face, bad anatomy, missing fingers, crooked teeth, extra fingers, '
                   'disfigured, error, abstract, 3d render, cgi, fused fingers',
                   'Kombiniert Anatomie, Bildmarken und Stil. Bei Zeichnungen oder bewusst markanten Gesichtern einzelne Begriffe auslassen.',
                   'Dreamhild · Projektbeispiel')
PONY_CARD = 'Pony V6 XL · Modellkarte'
SHORT = 'score_9, score_8_up, score_7_up'
PONY = (
    Snippet('Score-Tags · vollständig', SHORT + ', score_6_up, score_5_up, score_4_up',
            'Am Promptanfang. Eine vorhandene kurze Kette wird ergänzt.', PONY_CARD, 'prefix'),
    Snippet('Score-Tags · kurz', SHORT, 'Kürzere Variante aus einem Community-Workflow.', 'Community · Pony-Workflow', 'prefix'),
    *(Snippet(tag, tag, note, PONY_CARD) for tag, note in (
        ('source_anime', 'Anime als Stilrichtung.'), ('source_cartoon', 'Cartoon als Stilrichtung.'),
        ('source_furry', 'Anthropomorphe Tierfiguren als Stilrichtung.'), ('source_pony', 'Pony-Figuren als Stilrichtung.'),
        ('rating_safe', 'Allgemeinverträgliche Bildsprache.'), ('rating_questionable', 'Anzügliche Bildsprache.'),
        ('rating_explicit', 'Explizite Bildsprache.'))),
)
FOO = 'Fooocus · SAI-Stile'
ILL = 'Onoma AI · Modellkarte'
Z = 'Community · Z-Image-Galerie'
# Family names are shared with the model selector. A source identifies evidence,
# never a condition for finding a snippet in the catalog.
CATALOG = {
    'SD 1.5': {
        'Positiv': (
            Snippet('Schärfe', 'sharp focus', 'Betont scharf gezeichnete Motivdetails.', 'Lykon · Modellkarte'),
            Snippet('Weiches Licht', 'soft lighting', 'Für sanfte Lichtübergänge und weiche Schatten.', 'Lykon · Modellkarte')),
        'Negativ': (
            Snippet('Niedrige Qualität', 'worst quality, low quality', 'Kurze Ausschlussliste für Bildqualität.', 'SG161222 · Modellkarte'),
            Snippet('Hände', 'extra fingers, mutated hands, poorly drawn hands', 'Zum Ausprobieren bei sichtbaren Händen.', 'SG161222 · Modellkarte'),
            PORTRAIT)},
    'SDXL': {
        'Positiv': (
            Snippet('Detailzeichnung', 'highly detailed', 'Für detailreiche Motive.', FOO),
            Snippet('Geringe Schärfentiefe', 'shallow depth of field', 'Hebt das Motiv vor einem unscharfen Hintergrund hervor.', FOO),
            Snippet('Filmkorn', 'film grain', 'Regt eine körnige Foto- oder Filmtextur an.', FOO)),
        'Negativ': (
            Snippet('Zeichnung und Malerei', 'drawing, painting, crayon, sketch', 'Für einen fotografischen Bildeindruck.', FOO),
            Snippet('Bildmarken', 'watermark, text, signature, logo', 'Für Motive ohne Schriftzüge oder Signaturen.', 'Community · Promptgalerie'),
            PORTRAIT)},
    'Illustrious': {
        'Positiv': (Snippet('Qualitäts-Tags', 'masterpiece, best quality', 'Zwei Qualitätsbegriffe aus dem Training.', ILL),),
        'Negativ': (
            Snippet('Niedrige Qualität', 'bad quality, low quality, lowres', 'Ausschnitt aus einem dokumentierten Negativprompt.', ILL),
            Snippet('Anatomie und Hände', 'bad anatomy, bad hands', 'Zum Ausprobieren bei Figuren und Händen.', ILL))},
    'Pony': {'Positiv': PONY,
             'Negativ': (Snippet('Niedrige Scores', 'score_4, score_5, score_6', 'Optionale Score-Tags aus der Community.', 'Community · PonyXL-Leitfaden'),)},
    'FLUX': {'Positiv': (
        Snippet('Goldene Stunde', 'at golden hour', 'Ergänzt die Tageszeit in einer Szenenbeschreibung.', 'Black Forest Labs · Promptbeispiel', 'phrase'),
        Snippet('Weiches Studiolicht', 'captured with soft studio lighting', 'Ergänzt die Lichtführung eines Porträts.', 'Black Forest Labs · Promptleitfaden', 'phrase'))},
    'Z-Image': {'Positiv': (
        Snippet('Goldene Stunde', 'during golden hour', 'Ergänzt die Tageszeit in einer Szenenbeschreibung.', Z, 'phrase'),
        Snippet('Geringe Schärfentiefe', 'shallow depth of field', 'Hebt das Motiv vor einem unscharfen Hintergrund hervor.', Z))},
}


def insertion(text, cursor, item):
    """Return one insertion (offset, text), preserving every existing character."""
    if item.kind == 'prefix':
        start = len(text) - len(text.lstrip())
        # Reuse a matching leading chain, including hand-edited comma spacing.
        tags = item.text.split(', ')
        for i, tag in enumerate(tags):
            match = re.match(re.escape(tag) + r'(?=\s*(?:,|$|\n))', text[start:])
            if not match:
                return start, ', '.join(tags[i:]) + (', ' if text[start:] else '')
            end = start + match.end()
            if i == len(tags) - 1:
                return end, ''
            separator = re.match(r'[ \t]*,[ \t]*', text[end:])
            if not separator:
                return end, ', ' + ', '.join(tags[i + 1:])
            start = end + separator.end()
    # Keep words and existing spacing intact when the caret is inside a word
    # or immediately after the separator between two tags.
    if 0 < cursor < len(text) and text[cursor - 1].isalnum() and text[cursor].isalnum():
        while cursor < len(text) and text[cursor].isalnum():
            cursor += 1
    if item.kind == 'tags':
        cursor = len(text[:cursor].rstrip(' \t'))
    before, after = text[:cursor], text[cursor:]
    left = ''
    if before and not before[-1].isspace():
        left = ' ' if item.kind == 'phrase' or before[-1] in ',.;:!?' else ', '
    right = ''
    tail = after.lstrip(' \t')
    if tail and tail[0] not in ',.;:!?\n':
        if item.kind == 'tags':
            right = ','
        if not after[0].isspace():
            right += ' '
    return cursor, left + item.text + right


def open_snippets(parent, field, family, polarity):
    items = CATALOG[family][polarity]
    dialog = tk.Toplevel(parent)
    dialog.withdraw()
    dialog.transient(parent)
    dialog.title(tr('Textbausteine'))
    body = ttk.Frame(dialog, padding=12)
    body.pack(fill='both', expand=True)
    ttk.Label(body, text=f'{family} · {tr(polarity)}').pack(anchor='w', pady=(0, 6))
    choices = tk.Listbox(body, name='choices', height=len(items), exportselection=False,
                         bg=SECONDARY_BG, fg=TEXT, selectbackground=GOLD, selectforeground=TEXT,
                         activestyle='dotbox', font=('Segoe UI', 10))
    choices.pack(fill='x')
    for item in items:
        choices.insert('end', tr(item.title))
    details = ttk.Frame(body)
    details.pack(fill='x', pady=(10, 0))
    details.columnconfigure(0, weight=1)
    preview = ttk.Label(details, name='preview', justify='left', wraplength=410)
    preview.grid(row=0, column=0, sticky='nw')
    note = ttk.Label(details, foreground=MUTED, justify='left', wraplength=410)
    note.grid(row=1, column=0, sticky='nw', pady=(4, 0))
    # Measure this family's actual texts so browsing keeps the actions stationary.
    for row, widget, strings in ((0, preview, [item.text for item in items]),
                                 (1, note, [tr(item.note) for item in items])):
        heights = []
        for string in strings:
            widget.configure(text=string)
            heights.append(widget.winfo_reqheight())
        details.rowconfigure(row, minsize=max(heights) + (4 if row else 0))
    source = ttk.Button(body, command=lambda: webbrowser.open(SOURCES[selected().source]))
    source.pack(anchor='w', pady=(6, 0))
    buttons = ttk.Frame(body)
    buttons.pack(fill='x', pady=(10, 0))

    def close():
        dialog.destroy()
        field.focus_set()

    def selected():
        return items[choices.curselection()[0]]

    def refresh(_event=None):
        if not choices.curselection():
            return
        item = selected()
        preview.configure(text=item.text)
        note.configure(text=tr(item.note))
        source.configure(text=tr(item.source), state='normal' if item.source in SOURCES else 'disabled')
        existing = field.get('1.0', 'end-1c')
        present = item.kind == 'prefix' and not insertion(existing, 0, item)[1]
        insert.configure(text=tr('Bereits enthalten') if present else tr('Baustein einfügen'),
                         state='disabled' if present else 'normal')

    def apply(_event=None):
        if insert.instate(['disabled']):
            return 'break'
        text = field.get('1.0', 'end-1c')
        offset, addition = insertion(text, len(field.get('1.0', 'insert')), selected())
        # Tcl/Tk 8.6 on Windows counts some characters as two index units.
        units = field.tk.call('string', 'length', text[:offset])
        index = f'1.0 + {units} indices'
        field.edit_separator()
        field.insert(index, addition)
        field.edit_separator()
        field.tag_remove('sel', '1.0', 'end')
        field.see('insert')
        close()
        return 'break'

    ttk.Button(buttons, text=tr('Schließen'), command=close).pack(side='right')
    insert = ttk.Button(buttons, command=apply)
    insert.pack(side='right', padx=(0, 6))
    choices.selection_set(0)
    refresh()
    choices.bind('<<ListboxSelect>>', refresh)
    choices.bind('<Return>', apply)
    choices.bind('<Double-Button-1>', apply)
    dialog.bind('<Escape>', lambda _: close())
    dialog.protocol('WM_DELETE_WINDOW', close)
    dialog.update_idletasks()
    width = max(dialog.winfo_reqwidth(), 440)
    x = max(0, min(dialog.winfo_screenwidth() - width, parent.winfo_rootx() + (parent.winfo_width() - width) // 2))
    y = max(0, min(dialog.winfo_screenheight() - dialog.winfo_reqheight() - 50, parent.winfo_rooty() + 50))
    dialog.geometry(f'+{x}+{y}')
    dialog.minsize(width, 1)
    dialog.deiconify()
    dialog.wait_visibility()
    dialog.grab_set()
    choices.focus_set()
    return dialog
