"""Dreamhild 0.3.0 – portable Windows front end."""
from math import ceil, gcd
from pathlib import Path
import queue
import secrets
import shutil
import sys
import threading
import tkinter as tk
from tkinter import font, ttk, filedialog, messagebox, simpledialog
import traceback
import uuid
import webbrowser
from PIL import Image
from preview import Comparison
from results import read_base
from prompting import EXAMPLE_SOURCES, EXAMPLES, NEGATIVE, PREFIX, positive
from engine import Engine
from storage import ROOT, RES, CAT, Store, Cancelled, check, runtime_ready, available_path, load_json, write_json
from dreamhild_workflows import LATENT, TURBO, SD15_SIZES, Z_SIZES, REFINE, sizes_for, methods_for, MODELS, UPSCALERS, PROCEDURES, SIZES, HEIGHTS, base_graph, output_graph, target_size

VERSION = '0.3.0'
from theme import (APP_BG as BG, PANEL_BG as PANEL, SECONDARY_BG, BORDER, TEXT, MUTED,
                   GOLD, GOLD_LIGHT, apply_theme, attach_tooltip, checkbox, set_control_state)
from titlebar import install_tk_titlebars
from progress_track import ProgressTrack
# Presets store just the pixel dimensions. Ratios belong to the display label.
def size_label(width, height):
    divisor = gcd(width, height)
    return f'{width} × {height} ({width // divisor}:{height // divisor})'


SIZE_LABELS = {f'{w} × {h}': size_label(w, h) for w, h in (*SIZES, *SD15_SIZES, *Z_SIZES)}

LABELS = {'runtime':'ComfyUI · Windows NVIDIA',**MODELS,'dmd':'SDXL Turbo · DMD2',**UPSCALERS}
URLS = {'pony':'https://huggingface.co/cyberdelia/CyberRealisticPony',
        'semi11':'https://huggingface.co/cyberdelia/CyberIllustrious_Semi_Real',

        'ultra':'https://huggingface.co/Kim2091/UltraSharp','vosr':'https://huggingface.co/CSWRY/VOSR',
        'seedvr':'https://huggingface.co/Comfy-Org/SeedVR2','runtime':'https://github.com/Comfy-Org/ComfyUI/releases/tag/v0.44.0'}
URLS.update({key: CAT[key][0]['url'].split('/resolve/')[0] for key in (*MODELS, 'dmd')})
def identity(labels, value):
    return next(k for k,v in labels.items() if v==value)

class App:
    def __init__(self, win):
        self.win=win
        self.settings=load_json(ROOT/'settings.json',{})
        self.engine=Engine()
        self.events=queue.Queue()
        self.cancel=threading.Event()
        self.busy=False
        self.closing=False
        self.base=None
        self.variant=None
        self.last_seed=None
        self.variants = []
        self.base_image = self.variant_image = None
        self.after_work = None
        self.play_on_finish = False
        self.win.title('Dreamhild '+VERSION)
        width = min(1280, win.winfo_screenwidth() - 40)
        height = min(860, win.winfo_screenheight() - 95)
        self.win.geometry(f'{width}x{height}')
        self.win.minsize(min(760, width), min(480, height))
        self.win.configure(bg=BG)
        if sys.platform=='win32': self.win.iconbitmap(str(RES/'assets/dreamhild.ico'))
        apply_theme(win)
        install_tk_titlebars(win)
        self.status=tk.StringVar(value='Bereit')
        self.summary=tk.StringVar()
        self.caption=tk.StringVar()
        self.model=tk.StringVar(value=next(iter(MODELS.values())))
        self.format=tk.StringVar(value='1216 × 832')
        self.method=tk.StringVar(value=PROCEDURES[0])
        self.height=tk.StringVar(value='2160 px Höhe')
        self.up=tk.StringVar(value=UPSCALERS['ultra'])
        self.seed=tk.StringVar()
        self.profile=tk.StringVar(value='Modellvorgabe')
        self.folder=self.settings.get('model_folder','')
        self.overrides=self.settings.get('files',{})
        self.output=Path(self.settings.get('output',str(ROOT/'output')))
        self.presets=self.settings.get('presets',{})
        self.auto_tags = tk.BooleanVar(value=True)
        self.prompt_tab = tk.StringVar(value='Positiv')
        self.prompt_model = 'pony'
        self.controls = []
        self.destination = tk.StringVar(value=str(self.output))
        win.bind('<Control-o>', lambda _: self.open_base())
        win.bind('<Control-Key-0>', lambda _: self.fit_view())
        win.bind('<Control-Key-1>', lambda _: self.canvas.set_zoom(True))
        win.bind('<Escape>', lambda _: self.fit_view())
        win.bind('<Prior>', lambda event: self.browse(event,-1))
        win.bind('<Next>', lambda event: self.browse(event,1))
        win.bind('<F1>', lambda _: self.help())
        header = tk.Frame(win, bg=BG, padx=16, pady=9)
        header.pack(fill='x')
        header.columnconfigure(1, weight=1)
        tk.Label(header, text='Dreamhild', bg=BG, fg=GOLD_LIGHT,
                 font=('Segoe UI', 18, 'bold')).grid(row=0, column=0, sticky='w')
        self.subtitle = tk.Label(header, text='Bildgenerierung', bg=BG, fg=MUTED)
        self.subtitle.grid(row=0, column=1, sticky='w', padx=12)
        tk.Label(header, text='Preset', bg=BG, fg=MUTED).grid(row=0, column=2, padx=(0,5))
        self.profilebox = ttk.Combobox(header, textvariable=self.profile, values=['Modellvorgabe', *self.presets],
                                       width=19, state='readonly')
        self.profilebox.grid(row=0, column=3)
        self.profilebox.bind('<<ComboboxSelected>>', lambda _: self.apply_profile())
        self.controls.append((self.profilebox, 'readonly'))

        def button(parent, text, callback, *, primary=False, lock=True):
            control = ttk.Button(parent, text=text, command=callback, width=-1,
                                 style='Input.Primary.TButton' if primary else 'Input.TButton')
            if lock:
                self.controls.append((control, 'normal'))
            return control

        button(header, 'Preset speichern …', self.save_profile).grid(row=0, column=4, padx=(5,0))
        footer = tk.Frame(win, bg=PANEL, padx=10, pady=5)
        footer.pack(side='bottom', fill='x', padx=14, pady=(7,8))
        footer.columnconfigure(1, weight=1)
        button(footer, 'F1 · Bedienhilfe', self.help, lock=False).grid(row=0, column=0, padx=(0,8))
        ttk.Label(footer, textvariable=self.status, width=1).grid(row=0, column=1, sticky='ew')
        self.progress = ProgressTrack(footer, PANEL, GOLD, BORDER)
        self.progress.grid(row=1,column=0,columnspan=2,sticky='ew',pady=(3,0))

        body = tk.Frame(win, bg=BG, padx=14)
        body.pack(fill='both', expand=True)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        sidebar = tk.Frame(body, bg=PANEL, padx=11, pady=8)
        sidebar.grid(row=0,column=0,sticky='ns',padx=(0,10))
        sidebar.rowconfigure(0, weight=1)
        sidebar.columnconfigure(0, weight=1)
        scroll = tk.Canvas(sidebar, highlightthickness=0, background=PANEL, width=330, height=150)
        scroll.grid(row=0,column=0,sticky='nsew')
        bar = ttk.Scrollbar(sidebar, orient='vertical', command=scroll.yview)
        scroll.configure(yscrollcommand=bar.set)
        form = tk.Frame(scroll,bg=PANEL)
        field_font = font.Font(root=win, font=ttk.Style(win).lookup('TCombobox','font'))
        form.columnconfigure(0,weight=1,minsize=max(350, max(field_font.measure(v) for v in MODELS.values()) + 32))
        form.rowconfigure(3,weight=1)
        window = scroll.create_window(0,0,window=form,anchor='nw')

        def fit_sidebar(_=None):
            width, height = form.winfo_reqwidth(), form.winfo_reqheight()
            available = scroll.winfo_height()
            scroll.configure(width=width, scrollregion=(0,0,width,max(height,available)))
            scroll.itemconfigure(window,width=width,height=max(height,available))
            if height > available:
                bar.grid(row=0,column=1,sticky='ns')
            else:
                bar.grid_remove()
                scroll.yview_moveto(0)
        form.bind('<Configure>',fit_sidebar)
        scroll.bind('<Configure>',fit_sidebar)

        def scroll_sidebar(event):
            if str(event.widget).startswith(str(form)) and bar.winfo_ismapped() and event.widget.winfo_class() != 'Text':
                scroll.yview_scroll(-1 if event.delta > 0 else 1, 'units')
        win.bind('<MouseWheel>', scroll_sidebar, add='+')

        def label(parent, text, bold=False):
            return tk.Label(parent, text=text, bg=PANEL, fg=TEXT if bold else MUTED,
                            font=('Segoe UI',10,'bold' if bold else 'normal'), anchor='w')

        def choices(parent, variable, values, width=12):
            widget = ttk.Combobox(parent,textvariable=variable,values=values,state='readonly',width=width)
            self.controls.append((widget,'readonly'))
            return widget

        head = ttk.Frame(form)
        head.grid(row=0,column=0,sticky='ew',pady=(0,4))
        label(head,'Modell',True).pack(side='left')
        button(head,'Modelle vorab laden …',self.downloads).pack(side='right')
        self.modelbox = choices(form,self.model,list(MODELS.values()),37)
        self.modelbox.grid(row=1,column=0,sticky='ew')
        prompt_head = ttk.Frame(form)
        prompt_head.grid(row=2,column=0,sticky='ew',pady=(9,3))
        label(prompt_head,'Prompt',True).pack(side='left',padx=(0,8))
        self.prompt_tabs = {}
        for tab in ('Positiv','Negativ'):
            self.prompt_tabs[tab] = opt = ttk.Radiobutton(prompt_head,text=tab,variable=self.prompt_tab,value=tab,
                            style='Mode.TRadiobutton',command=self.switch_prompt)
            opt.pack(side='left',padx=(0,2))
        button(prompt_head,'Beispiele …',self.examples).pack(side='right')
        editor = ttk.Frame(form)
        editor.grid(row=3,column=0,sticky='nsew')
        editor.rowconfigure(0,weight=1)
        editor.columnconfigure(0,weight=1)
        def prompt_box():
            field = tk.Text(editor,height=2,width=32,wrap='word',undo=True,bg=SECONDARY_BG,
                            fg=TEXT,insertbackground=TEXT,relief='flat',highlightthickness=1,
                            highlightbackground=BORDER,highlightcolor=GOLD_LIGHT,padx=7,pady=6,font=('Segoe UI',10))
            field.grid(row=0,column=0,sticky='nsew')
            return field
        self.prompt = prompt_box()
        self.negative = prompt_box()
        self.negative.insert('1.0',NEGATIVE['pony'])
        self.switch_prompt()
        self.tags_row = tags_row = ttk.Frame(editor)
        tags_row.grid(row=1,column=0,sticky='ew',pady=(3,0))
        self.tags = tags = checkbox(tags_row,'Pony-Qualitätstags automatisch voranstellen',self.auto_tags)
        tags.pack(side='left')
        self.controls.append((tags,'normal'))
        attach_tooltip(tags,lambda: ', '.join(PREFIX.get(self.prompt_model,())))
        self.modelbox.bind('<<ComboboxSelected>>',lambda _:self.change_model())

        base_fields = ttk.Frame(form)
        base_fields.grid(row=4,column=0,sticky='ew',pady=(7,0))
        base_fields.columnconfigure(1,weight=1)
        label(base_fields,'Grundgröße').grid(row=0,column=0,sticky='w')
        label(base_fields,'Seed · leer für Zufall').grid(row=0,column=1,columnspan=2,sticky='w')
        labels = tuple(SIZE_LABELS.values())
        size_width = ceil(max(field_font.measure(label) for label in labels) / field_font.measure('0')) + 1
        self.formatbox = choices(base_fields, None, labels, size_width)
        self.formatbox.bind('<<ComboboxSelected>>', self.select_size)
        self.formatbox.grid(row=1,column=0,sticky='ew',padx=(0,6))
        entry = ttk.Entry(base_fields,textvariable=self.seed,width=16,style='Seed.TEntry')
        entry.grid(row=1,column=1,sticky='ew')
        self.controls.append((entry,'normal'))
        self.seed_button = button(base_fields,'Übernehmen',self.reuse_seed)
        self.seed_button.grid(row=1,column=2,padx=(4,0))
        attach_tooltip(self.seed_button, lambda: 'Seed des letzten Grundbildes übernehmen')

        ttk.Separator(form).grid(row=5,column=0,sticky='ew',pady=(11,6))
        label(form,'Ausgabe',True).grid(row=6,column=0,sticky='w',pady=(0,3))
        self.methodbox = choices(form,self.method,methods_for('pony'),34)
        self.methodbox.grid(row=7,column=0,sticky='ew')
        self.scaling = scaling = ttk.Frame(form)
        scaling.grid(row=8,column=0,sticky='ew',pady=(5,0))
        scaling.columnconfigure(0,weight=1)
        label(scaling,'Upscaler').grid(row=0,column=0,sticky='w')
        label(scaling,'Ausgabehöhe').grid(row=0,column=1,sticky='w')
        self.upbox = choices(scaling,self.up,list(UPSCALERS.values()))
        self.upbox.grid(row=1,column=0,sticky='ew',padx=(0,6))
        height_box = choices(scaling,self.height,list(HEIGHTS),14)
        height_box.grid(row=1,column=1,sticky='ew')

        actions = ttk.Frame(sidebar)
        actions.grid(row=1,column=0,columnspan=2,sticky='ew',pady=(5,0))
        actions.columnconfigure(0,weight=1)
        ttk.Label(actions,textvariable=self.summary,foreground=MUTED).grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,5))
        self.start = button(actions,'Generieren',lambda:self.submit(False),primary=True,lock=False)
        self.start.grid(row=1,column=0,sticky='ew')
        self.abort = button(actions,'Stoppen',self.cancel.set,lock=False)
        self.abort.grid(row=1,column=1,padx=(5,0),sticky='ns')
        self.abort.state(['disabled'])
        right = tk.Frame(body,bg=PANEL,padx=9,pady=8)
        right.grid(row=0,column=1,sticky='nsew')
        right.columnconfigure(0,weight=1)
        right.rowconfigure(1,weight=1)
        view_head = ttk.Frame(right)
        view_head.grid(row=0,column=0,sticky='ew',pady=(0,5))
        self.view_title = label(view_head,'Vorschau',True)
        self.view_title.pack(side='left')
        self.compare_title = label(view_head,'')
        button(view_head,'Grundbild öffnen …',self.open_base).pack(side='right')
        self.compare_title.pack(side='right',padx=8)
        self.canvas = Comparison(right,self.fit_view,RES/'assets/dreamhild.ico')
        self.canvas.grid(row=1,column=0,sticky='nsew')
        self.navigation = nav = ttk.Frame(right)
        nav.grid(row=2,column=0,sticky='ew',pady=(6,0))
        nav.columnconfigure(0,weight=1)
        self.history = ttk.Combobox(nav,state='disabled',width=6)
        self.history.grid(row=0,column=0,sticky='ew')
        self.history.set('Grundbild')
        self.history.bind('<<ComboboxSelected>>',self.select_variant)
        self.zoom_button = button(nav,'100 %',lambda:self.canvas.set_zoom(True),lock=False)
        self.zoom_button.grid(row=0,column=1,padx=(6,0))
        self.fit_button = button(nav,'Einpassen',self.fit_view,lock=False)
        self.fit_button.grid(row=0,column=2,padx=(4,0))
        self.detail_line = ttk.Label(right,textvariable=self.caption,foreground=MUTED,anchor='w',width=1)
        self.detail_line.grid(row=3,column=0,sticky='ew',pady=(4,2))
        dest = ttk.Frame(form)
        dest.grid(row=9,column=0,sticky='ew',pady=(8,0))
        dest.columnconfigure(0,weight=1)
        label(dest,'Ausgabeordner').grid(row=0,column=0,columnspan=2,sticky='w')
        ttk.Entry(dest,textvariable=self.destination,state='readonly',width=1,style='Path.TEntry').grid(row=1,column=0,sticky='ew')
        button(dest,'Auswählen …',self.select_output).grid(row=1,column=1,padx=(4,0))
        self.result_actions = files = ttk.Frame(right)
        files.grid(row=4,column=0,sticky='ew',pady=(2,0))
        self.apply = button(files,'Variante berechnen',lambda:self.submit(True),lock=False)
        self.apply.pack(side='left')
        attach_tooltip(self.apply,lambda:'Ausgabe-Einstellungen auf das angezeigte Grundbild anwenden. Prompt und Seed stammen aus diesem Bild.')
        for v in (self.height,self.method,self.format):v.trace_add('write',lambda *_:self.refresh())
        self.restore(self.settings.get('last',{}))
        self.refresh()
        self.editors = (self.prompt,self.negative,entry)
        def leave_editor(event):
            focused = win.focus_get()
            if focused in self.editors and event.widget is not focused:
                win.focus_set()
        win.bind('<Button-1>',leave_editor,add='+')
        self.win.protocol('WM_DELETE_WINDOW',self.close)
        self.win.after(70,self.drain)

    def switch_prompt(self):
        field = self.negative if self.prompt_tab.get() == 'Negativ' else self.prompt
        field.tkraise()

    @staticmethod
    def put_text(field, value):
        field.delete('1.0','end')
        field.insert('1.0',value)

    def change_model(self):
        model = identity(MODELS,self.model.get())
        if self.negative.get('1.0','end-1c') == NEGATIVE[self.prompt_model]:
            self.put_text(self.negative,NEGATIVE[model])
        self.prompt_model = model
        self.sync_model()
        self.refresh()

    def sync_model(self):
        key=identity(MODELS,self.model.get())
        sizes=sizes_for(key)
        options=[f'{w} × {h}' for w,h in sizes]
        self.formatbox.configure(values=[SIZE_LABELS[size] for size in options])
        if self.format.get() not in options:
            self.format.set(options[0])
        methods=methods_for(key)
        self.methodbox.configure(values=methods)
        if self.method.get() not in methods:
            self.method.set(methods[0])
        if PREFIX.get(key):
            self.tags.configure(text='Pony-Qualitätstags automatisch voranstellen' if key=='pony' else 'Qualitätstags automatisch voranstellen')
            self.tags_row.grid()
        else:
            self.tags_row.grid_remove()
        if key=='z':
            self.prompt_tabs['Negativ'].pack_forget()
            self.prompt_tab.set('Positiv')
            self.switch_prompt()
        elif not self.prompt_tabs['Negativ'].winfo_manager():
            self.prompt_tabs['Negativ'].pack(side='left',padx=(0,2),after=self.prompt_tabs['Positiv'])

    def examples(self):
        if self.busy:
            return
        model=identity(MODELS,self.model.get())
        dialog=tk.Toplevel(self.win)
        dialog.title('Beispiele · '+MODELS[model])
        dialog.transient(self.win)
        body=ttk.Frame(dialog,padding=12)
        body.pack(fill='both',expand=True)
        ttk.Label(body,text=EXAMPLE_SOURCES[model],font=('Segoe UI',11,'bold')).pack(anchor='w')
        ttk.Label(body,text='Übernimmt Positiv- und Negativprompt. Größe, Seed und Verfahren bleiben bei deiner Auswahl.').pack(anchor='w',pady=(2,5))
        for entry in EXAMPLES[model]:
            name,pos,neg,image_id,shortened=entry
            row=ttk.Frame(body)
            row.pack(fill='x',pady=(4,0))
            ttk.Label(row,text=name).pack(side='left')
            if shortened:
                ttk.Label(row,text='· Positivprompt gekürzt',foreground=MUTED).pack(side='left',padx=4)
            def use(p=pos,n=neg):
                self.put_text(self.prompt,p)
                self.put_text(self.negative,n)
                self.auto_tags.set(False)
                self.prompt_tab.set('Positiv')
                self.switch_prompt()
                dialog.destroy()
            ttk.Button(row,text='Übernehmen',command=use,style='Input.TButton').pack(side='right')
            if image_id:
                attach_tooltip(row,lambda i=image_id: f'Cyberdelia · Beispielbild {i}')
        if model == 'pony':
            ttk.Label(body,text='Die CoreShift-Beispiele des Autors wurden in Forge Neo mit FP32 erstellt.',foreground=MUTED).pack(anchor='w',pady=(8,0))
        ttk.Button(body,text='Schließen',command=dialog.destroy,style='Input.TButton').pack(anchor='e',pady=(8,0))
        dialog.grab_set()

    def state(self):
        return dict(model=self.model.get(),size=self.format.get(),method=self.method.get(),
                    height=self.height.get(),up=self.up.get(),seed=self.seed.get(),prompt=self.prompt.get('1.0','end-1c'),
                    negative=self.negative.get('1.0','end-1c'),auto_tags=self.auto_tags.get())

    def restore(self, d):
        for key,var,allowed in [('model',self.model,MODELS.values()),('size',self.format,SIZE_LABELS),
                                ('method',self.method,(*PROCEDURES,LATENT,TURBO)),('height',self.height,HEIGHTS),('up',self.up,UPSCALERS.values())]:
            if d.get(key) in allowed:var.set(d[key])
        self.prompt_model=identity(MODELS,self.model.get())
        self.sync_model()
        self.put_text(self.negative,d.get('negative',NEGATIVE[self.prompt_model]))
        self.auto_tags.set(d.get('auto_tags',True))
        self.seed.set(d.get('seed',''))
        self.prompt.delete('1.0','end');self.prompt.insert('1.0',d.get('prompt',''))

    def persist(self):
        self.settings.pop('sound',None)
        self.settings.update(last=self.state(),model_folder=self.folder,files=self.overrides,
                             output=str(self.output),presets=self.presets)
        write_json(ROOT/'settings.json',self.settings)

    def save_profile(self):
        if self.busy:return
        name=simpledialog.askstring('Preset speichern','Name des Presets:',parent=self.win)
        if not name or not name.strip() or name.strip()=='Modellvorgabe':return
        name=name.strip()
        if name in self.presets and not messagebox.askyesno('Preset','Vorhandenes Preset ersetzen?'):return
        self.presets[name]=self.state()
        self.profilebox['values']=['Modellvorgabe',*self.presets]
        self.profile.set(name);self.persist()

    def apply_profile(self):
        if self.profile.get() in self.presets:self.restore(self.presets[self.profile.get()])
        else:self.restore({'model':self.model.get(),'size':'1216 × 832','method':PROCEDURES[0],
                           'height':'2160 px Höhe','up':UPSCALERS['ultra'],'prompt':self.prompt.get('1.0','end-1c')})
        self.refresh()

    def select_models(self, parent=None):
        if self.busy:return
        directory=filedialog.askdirectory(parent=parent or self.win,initialdir=self.folder or ROOT,title='Modellordner wählen (z. B. ComfyUI/models)')
        if directory:self.folder=directory;self.persist()

    def fit_view(self):
        self.canvas.set_zoom(False)

    def help(self):
        messagebox.showinfo('Dreamhild · Bedienhilfe',
            'Prompt eingeben und Generieren wählen. Mit Nur Grundbild erhältst du ein Bild ohne Hires.\n\n'
            'Beide Promptfelder bleiben während der Berechnung für den nächsten Auftrag editierbar. Ein Klick außerhalb verlässt die Eingabe. Z-Image Turbo verwendet nur den positiven Prompt.\n\n'
            'Für einen Vergleich „Hochskalieren“ oder „Hochskalieren und verfeinern“ wählen. Variante berechnen verwendet dasselbe Bild und denselben Seed. Bereits berechnete Varianten stehen unter der Vorschau.\n\n'
            'Mausrad: am Mauszeiger zoomen. Mittlere Maustaste: Ausschnitt verschieben. Linke Maustaste: Trennlinie ziehen. Bei fokussierter Vorschau verschieben die Pfeiltasten die Linie.\n\nStrg+1: 100 %. Strg+0, Esc oder Doppelklick: Ansicht einpassen. Bild auf/ab: Ergebnis wechseln.\n\n'
            'Strg+O öffnet ein gespeichertes Dreamhild-Grundbild mit seinen Parametern.', parent=self.win)

    def select_output(self):
        if self.busy:return
        directory=filedialog.askdirectory(title='Ausgabeordner wählen',initialdir=self.output)
        if directory:self.output=Path(directory);self.destination.set(str(self.output));self.persist()

    def open_base(self):
        if self.busy:
            return
        fn = filedialog.askopenfilename(title='Dreamhild-Grundbild öffnen', initialdir=self.settings.get('input_folder',str(ROOT/'output')),
                                        parent=self.win, filetypes=[('Dreamhild-PNG', '*.png')])
        if not fn:
            return
        path = Path(fn)
        try:
            recipe, image = read_base(path)
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            messagebox.showerror('Grundbild öffnen', str(exc))
            return
        self.settings['input_folder'] = str(path.parent)
        self.accept_base((path, recipe, None), image)
        self.model.set(MODELS[recipe['model']])
        self.sync_model()
        self.format.set(f"{recipe['width']} × {recipe['height']}")
        self.seed.set(str(recipe['seed']))
        self.prompt.delete('1.0', 'end')
        self.prompt.insert('1.0', recipe['subject'])
        self.prompt_model = recipe['model']
        automatic = recipe['positive'] == positive(self.prompt_model,recipe['subject'])
        self.auto_tags.set(automatic)
        if not automatic:
            self.put_text(self.prompt,recipe['positive'])
        self.put_text(self.negative,recipe['negative'])
        self.prompt_tab.set('Positiv')
        self.switch_prompt()
        self.profile.set('Modellvorgabe')
        self.status.set('Grundbild geöffnet · ' + path.name)
        self.refresh()

    def accept_base(self, result, image):
        self.base = result
        self.last_seed = result[1]['seed']
        self.base_image = image
        self.variants.clear()
        self.variant = self.variant_image = None
        self.history.configure(values=['Grundbild'], state='disabled')
        self.history.current(0)
        self.canvas.set_images(image, reset=True)
        self.show_caption()
        self.refresh()

    def accept_variant(self, result, image):
        self.variants.append(result)
        self.variant, self.variant_image = result, image
        recipe = result[1]
        up = UPSCALERS.get(recipe.get('upscaler'), 'Lanczos')
        label = f"{up} · verfeinert" if recipe["method"] == PROCEDURES[2] else (f'{up} · SDXL Turbo' if recipe['method']==TURBO else f'{up} · latent' if recipe['method']==LATENT else up)
        self.history.configure(values=[*self.history['values'],
            f'{len(self.variants)} · {label} · {image.width} × {image.height} · {result[2]:.1f} s'])
        self.history.current(len(self.variants))
        self.canvas.set_images(self.base_image, image)
        self.show_caption()

    def browse(self, event, delta):
        if self.busy or not self.variants or isinstance(event.widget,(tk.Text,ttk.Entry,ttk.Combobox)):
            return
        index = self.history.current() + delta
        if 0 <= index <= len(self.variants):
            self.history.current(index)
            self.select_variant()
        return 'break'

    def select_variant(self, _=None):
        if self.busy:
            return
        index = self.history.current()
        result = self.variants[index - 1] if index > 0 else None
        image = None
        if result:
            try:
                with Image.open(result[0]) as source:
                    image = source.convert('RGB')
            except OSError as exc:
                self.history.current(self.variants.index(self.variant) + 1 if self.variant else 0)
                messagebox.showerror('Variante öffnen', str(exc))
                return
        self.variant, self.variant_image = result, image
        self.canvas.set_images(self.base_image, image)
        self.show_caption()

    def reuse_seed(self):
        if not self.busy and self.last_seed is not None:self.seed.set(str(self.last_seed))

    def downloads(self, selected=()):
        if self.busy:return
        dlg=tk.Toplevel(self.win);dlg.title('Modelle herunterladen');dlg.transient(self.win);dlg.grab_set()
        frame=ttk.Frame(dlg,padding=14);frame.pack(fill='both',expand=True)
        folder_line = ttk.Frame(frame)
        folder_line.grid(row=0,column=0,columnspan=4,sticky='ew',pady=(0,8))
        folder_line.columnconfigure(0,weight=1)
        folder_text = tk.StringVar(value=self.folder or str(ROOT/'models'))
        ttk.Entry(folder_line,textvariable=folder_text,state='readonly',style='Path.TEntry').grid(row=0,column=0,sticky='ew')
        def choose_folder():
            self.select_models(dlg)
            selected = [k for k,v in checks.items() if v.get()]
            dlg.destroy()
            self.downloads(selected)
        ttk.Button(folder_line,text='Modellordner wählen …',command=choose_folder).grid(row=0,column=1,padx=(5,0))
        checks={}
        for i,(k,label) in enumerate(LABELS.items(),start=1):
            ready=(runtime_ready() if k=='runtime' else all(available_path(s,self.folder,self.overrides) for s in CAT[k]))
            var=tk.BooleanVar(value=k in selected);checks[k]=var
            checkbox(frame,label,var).grid(row=i,column=0,sticky='w',pady=3)
            mb=sum(s.get('size',0) for s in CAT[k])/1e6
            ttk.Label(frame,text='Vorhanden' if ready else (f'{mb:,.0f} MB'.replace(',','.') if mb else 'Größe unbekannt')).grid(row=i,column=1,padx=10)
            ttk.Button(frame,text='Quelle',command=lambda key=k:webbrowser.open(URLS[key])).grid(row=i,column=2)
            if k in (*MODELS,'ultra','dmd') and len(CAT[k])==1:
                def assign(key=k):
                    fn=filedialog.askopenfilename(parent=dlg,initialdir=self.settings.get('weights_folder',self.folder or str(ROOT/'models')),title='Originaldatei auswählen',filetypes=[('Modell','*.safetensors *.pth'),('Alle Dateien','*')])
                    if fn:
                        checked = [k for k, v in checks.items() if v.get()]
                        spec = CAT[key][0]
                        def verify(store):
                            if not store.verify(Path(fn), spec):
                                raise ValueError(f'{Path(fn).name} passt nicht zu {LABELS[key]}.')
                        def finish():
                            self.settings['weights_folder'] = str(Path(fn).parent)
                            self.overrides[spec['sha256']] = fn
                            self.persist()
                            self.downloads(checked)
                        dlg.destroy()
                        self.run(verify, after_work=finish)
                ttk.Button(frame,text='Datei zuordnen …',command=assign).grid(row=i,column=3,padx=3)
        def preload():
            keys=[k for k,v in checks.items() if v.get()]
            if keys:
                dlg.destroy()
                self.run(lambda store: self.prepare(store,keys))
        ttk.Button(frame,text='Auswahl herunterladen',command=preload).grid(row=len(checks)+1,column=0,sticky='w',pady=(10,0))

    def prepare(self,store,keys):
        files={}
        for k in keys:
            if k=='runtime':store.runtime();continue
            paths=store.ensure(k,self.folder,self.overrides)
            if k=='z':
                files.update(zip(('z_model','z_text','z_vae'),paths,strict=True))
            elif k=='dmd':files['dmd']=paths[0]
            elif k in MODELS:files['checkpoint']=paths[0]
            elif k=='ultra':files['ultra']=paths[0]
            elif k=='vosr':
                # Store resolves individual files. Keep the upstream bundle together.
                root=paths[0].parents[2]
                if not all(p.is_relative_to(root/'vosr2/VOSR2') for p in paths):
                    raise ValueError('Die VOSR-Dateien müssen zusammen im Ordner models/vosr2/VOSR2 liegen.')
                files['vosr_root']=root
            elif k=='seedvr':
                for p in paths:files['seed_vae' if 'vae' in p.name else 'seed_model']=p
        return files

    def select_size(self, _event):
        w, h = sizes_for(identity(MODELS,self.model.get()))[self.formatbox.current()]
        self.format.set(f'{w} × {h}')

    def output_height(self):
        return 0 if self.method.get() == PROCEDURES[0] else HEIGHTS[self.height.get()]

    def refresh(self):
        self.formatbox.set(SIZE_LABELS[self.format.get()])
        w,h=map(int,self.format.get().split(' × '))
        target=self.output_height()
        if target:
            self.scaling.grid()
        else:
            self.scaling.grid_remove()
        for tools in (self.navigation,self.detail_line,self.result_actions):
            if self.base:
                tools.grid()
            else:
                tools.grid_remove()
        a,b=target_size(w,h,target)
        summary = f'Ausgabe  {a} × {b} px'
        if self.method.get() == PROCEDURES[2]:
            steps,_,_,_,denoise=REFINE[identity(MODELS,self.model.get())]
            summary += f' · {steps} Schritte · Denoise {denoise:.2f}'.replace('.',',')
        self.summary.set(summary)
        if self.base and target and self.method.get() in methods_for(self.base[1]['model']):
            bw,bh=target_size(self.base[1]['width'],self.base[1]['height'],target)
            self.apply.configure(text=f'Variante berechnen · {bw} × {bh}')
            self.apply.pack(side='left')
        else:
            self.apply.pack_forget()
        base_h = self.base[1]['height'] if self.base else h
        self.upbox.configure(state='readonly' if target>min(h,base_h) and not self.busy else 'disabled')
        self.seed_button.configure(state='normal' if self.base and not self.busy else 'disabled')
        for widget in (self.zoom_button,self.fit_button):
            widget.configure(state='normal' if self.base else 'disabled')
        self.history.configure(state='readonly' if self.variants and not self.busy else 'disabled')
        self.apply.configure(state='normal' if self.base and not self.busy and target and self.method.get() in methods_for(self.base[1]['model']) else 'disabled')

    def submit(self,reuse):
        if self.busy or (reuse and not self.base):return
        if reuse:
            recipe=dict(self.base[1]);base_path=self.base[0]
        else:
            subject=self.prompt.get('1.0','end-1c').strip()
            if not subject:
                self.prompt_tab.set('Positiv');self.switch_prompt();self.prompt.focus_set();self.status.set('Bitte einen positiven Prompt eingeben.');return
            key=identity(MODELS,self.model.get())
            try:
                seed=int(self.seed.get().strip()) if self.seed.get().strip() else secrets.randbits(53)
                if not 0<=seed<=2**63-1:raise ValueError
            except ValueError:
                messagebox.showerror('Seed','Bitte eine ganze Zahl zwischen 0 und 9223372036854775807 eingeben.');return
            w,h=map(int,self.format.get().split(' × '))
            pos=positive(key,subject,self.auto_tags.get())
            neg='' if key=='z' else self.negative.get('1.0','end-1c').strip()
            recipe=dict(model=key,checkpoint=MODELS[key],width=w,height=h,seed=seed,subject=subject,positive=pos,negative=neg)
            base_path=None
        height=self.output_height()
        method=self.method.get()
        if method not in methods_for(recipe['model']):return
        refine=method in (PROCEDURES[2],LATENT,TURBO)
        if method==TURBO and not reuse:recipe['base_pass']='dmd'
        up=identity(UPSCALERS,self.up.get())
        keys=['runtime']
        if not reuse or refine:keys.append(recipe['model'])
        if method==TURBO:keys.append('dmd')
        if height>recipe['height']:keys.append(up)
        missing=[LABELS[k] for k in keys if (not runtime_ready() if k=='runtime' else
                 any(not available_path(s,self.folder,self.overrides) for s in CAT[k]))]
        if missing and not messagebox.askyesno('Fehlende Downloads','Jetzt vorbereiten?\n\n'+'\n'.join(missing)):
            return
        self.persist()
        def process(store):
            files=self.prepare(store,keys)
            self.engine.start(files,store.status,self.cancel)
            names={key:p.name for key,p in files.items()}
            base=base_path
            def preview(im):self.events.put(('preview',im))
            if base is None:
                store.status('Grundbild wird generiert …')
                graph=base_graph(recipe,names)
                base,elapsed=self.engine.render(graph,recipe,self.output,'Grundbild',store.status,preview,self.cancel)
                self.events.put(('base',(base,recipe,elapsed)))
            if height:
                check(self.cancel)
                inputfile=self.engine.input/(uuid.uuid4().hex+'.png')
                shutil.copyfile(base,inputfile)
                try:
                    store.status('Variante wird berechnet …')
                    graph=output_graph(recipe,inputfile.name,names,up,height,refine,method=method,fresh=not reuse)
                    scaler = up if height > recipe['height'] else 'Lanczos'
                    filename = f'{scaler}_{height}px' + ('_verfeinert' if refine else '')
                    variant=dict(recipe,source=base.name,method=method,upscaler=up if height>recipe['height'] else None,height_output=height)
                    result,elapsed=self.engine.render(graph,variant,self.output,filename,store.status,preview,self.cancel)
                    self.events.put(('variant',(result,variant,elapsed)))
                finally:
                    inputfile.unlink(missing_ok=True)
        self.run(process, play_sound=True)

    def run(self,work, *, after_work=None, play_sound=False):
        self.after_work = after_work
        self.play_on_finish = play_sound
        self.history.configure(state='disabled')
        self.busy=True;self.cancel.clear();self.start.state(['disabled']);self.abort.state(['!disabled'])
        for widget,_ in self.controls:set_control_state(widget,'disabled')
        self.apply.configure(state='disabled')
        self.status.set('Vorbereitung …')
        self.progress.set(None)
        def worker():
            try:
                work(Store(lambda msg:self.events.put(('status',msg)),self.cancel,lambda value:self.events.put(('progress',value))))
                self.events.put(('done','Fertig'))
            except Cancelled:self.events.put(('done','Gestoppt'))
            except Exception as exc:
                log=ROOT/'work/error.log';log.parent.mkdir(parents=True,exist_ok=True)
                with log.open('a',encoding='utf-8') as f:traceback.print_exc(file=f)
                self.events.put(('error',str(exc)))
        threading.Thread(target=worker,daemon=True).start()

    def drain(self):
        last_preview=None
        while not self.events.empty():
            kind,value=self.events.get_nowait()
            if kind=='status':
                self.status.set(value)
                self.progress.set(None)
            elif kind=='progress':
                self.progress.set(value)
            elif kind=='preview':last_preview=value
            elif kind in ('base','variant'):
                last_preview=None
                try:
                    with Image.open(value[0]) as source:
                        picture = source.convert('RGB')
                except OSError as exc:
                    self.status.set(str(exc))
                    continue
                if kind == 'base':
                    self.accept_base(value, picture)
                else:
                    self.accept_variant(value, picture)
            elif kind in ('done','error'):
                last_preview=None;self.busy=False
                for widget,state in self.controls:set_control_state(widget,state)
                self.start.state(['!disabled']);self.abort.state(['disabled']);self.refresh()
                self.status.set(value)
                self.progress.set(100 if value == 'Fertig' else 0)
                self.canvas.set_images(self.base_image, self.variant_image)
                if self.closing:
                    self.close();return
                if kind=='error':messagebox.showerror('Dreamhild',value)
                elif value=='Fertig' and self.after_work:
                    self.after_work()
                elif value=='Fertig' and self.play_on_finish and not self.cancel.is_set():
                    self.play_ready_sound()
        if last_preview is not None:
            self.canvas.set_images(last_preview)
        self.win.after(70,self.drain)

    def play_ready_sound(self):
        try:
            import winsound
            winsound.PlaySound(str(RES/'assets/ready.wav'), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        except (ImportError, OSError, RuntimeError):
            self.win.bell()

    def show_caption(self):
        if not self.base:return
        self.view_title.configure(text='Grundbild')
        self.compare_title.configure(text='Variante' if self.variant else '')
        recipe = self.base[1]
        parts = [f"Grundbild {recipe['width']} × {recipe['height']}", f"Seed {recipe['seed']}"]
        if self.base[2] is not None:
            parts.append(f'{self.base[2]:.1f} s')
        self.caption.set(' · '.join(parts))

    def close(self):
        if self.busy:
            self.closing=True;self.cancel.set();self.status.set('Wird beendet …');return
        self.persist();self.engine.stop();self.win.destroy()

def main():
    win=tk.Tk()
    if sys.platform=='win32':
        import msvcrt
        (ROOT/'work').mkdir(exist_ok=True)
        lock=(ROOT/'work/app.lock').open('a+b');lock.seek(0)
        try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            win.withdraw();messagebox.showinfo('Dreamhild','Dreamhild ist bereits geöffnet.');win.destroy();return
    app=App(win)
    if '--smoke-test' in sys.argv:
        def smoke():
            app.method.set(PROCEDURES[2]);app.refresh()
            assert app.height.get()=='2160 px Höhe' and '3157' in app.summary.get()
            app.method.set(PROCEDURES[0])
            app.downloads()
            assert any(isinstance(c,tk.Toplevel) for c in win.winfo_children())
            for c in win.winfo_children():
                if isinstance(c,tk.Toplevel):c.destroy()
            (ROOT/'work').mkdir(exist_ok=True)
            (ROOT/'work/smoke-ok').write_text(VERSION)
            app.close()
        win.after(250,smoke)
    win.mainloop()
if __name__=='__main__':main()
