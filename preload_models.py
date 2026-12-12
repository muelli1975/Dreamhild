"""Model selection and independent model downloads, following RestoRenate and Scalerina."""
from language import tr
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser

from upscalers import GROUPS as UPSCALER_GROUPS
from dreamhild_workflows import MODELS, UPSCALERS
import storage
from storage import CAT, Cancelled, Store, available_path, check, runtime_ready
from theme import APP_BG, PANEL_BG, MUTED, TEXT, GOLD, BORDER, checkbox, set_control_state
from progress_track import ProgressTrack


LABELS = {'runtime':'ComfyUI · Windows NVIDIA', **MODELS, 'dmd':'SDXL Turbo · DMD2',
          'dream_hires':'DreamShaper 8 · Original-HiRes','photon_hires':'Photon V1 · Original-HiRes',
          **{key:label for key,label in UPSCALERS.items() if key != 'lanczos'},
          'assistant':'Qwen3.5-4B · Q4_K_M'}
GROUPS = ((('SDXL', ('pony','ponyrealism','semi11','ill','real','jug')), ('SD 1.5', ('dream','photon')),
           ('Bildmodelle', ('z','flux')), ('HiRes', ('dmd','dream_hires','photon_hires')),
           ('Prompt-Assistent', ('assistant',))), UPSCALER_GROUPS[:2], UPSCALER_GROUPS[2:])
NOTES = {'assistant':'Apache 2.0','nickel':'GPL-3.0-only','supersp':'WTFPL','real':'OpenRAIL++', 'z':'Apache 2.0', 'vosr':'Apache 2.0','seedvr':'Apache 2.0',
         'dmd':'CC BY-NC 4.0','ultra':'CC BY-NC-SA 4.0','photon':'OpenRAIL-M'}


def amount(size):
    return f'{size / 1e9:.1f} GB' if size >= 1e9 else f'{size / 1e6:.1f} MB'


def inspect_files(key, store, folder, overrides):
    """Report only network bytes still needed. A complete row requires verified files."""
    if key=='runtime' and runtime_ready():
        return {}
    missing={}
    for spec in CAT[key]:
        check(store.event)
        path=available_path(spec,folder,overrides)
        if path:
            if store.verify(path,spec):
                continue
            raise ValueError(tr('Prüfsumme oder Größe stimmt nicht: {}', path.name))
        part=Path(str(storage.ROOT/spec['path'])+'.part')
        size=spec['size']
        try:
            offset=part.stat().st_size
            if offset==size and not store.verify(part,spec):
                offset=0
        except FileNotFoundError:
            offset=0
        missing[spec['path']]=size-offset if offset<=size else size
    return missing


class PreloadDialog(tk.Toplevel):
    def __init__(self, app, start, excluded=()):
        super().__init__(app.win,bg=APP_BG)
        self.app, self.start = app, start
        self.title(tr('Modelle vorab laden …'))
        self.transient(app.win)
        self.protocol('WM_DELETE_WINDOW',self.destroy)
        self.file_labels={}
        self.values, self.notes, self.plans, self.errors = {}, {}, {}, {}
        self.touched=set()
        self.timer=None
        body=tk.Frame(self,bg=APP_BG,padx=14,pady=12)
        body.pack(fill='both',expand=True)
        for col,sections in enumerate(GROUPS):
            panel=tk.Frame(body,bg=PANEL_BG,padx=12,pady=8)
            panel.grid(row=0,column=col,sticky='nsew',padx=(8 if col else 0,0))
            for idx,(title,keys) in enumerate(sections):
                ttk.Label(panel,text=tr(title),background=PANEL_BG).pack(anchor='w',pady=(7 if idx else 0,4))
                for key in keys:
                    display=LABELS[key]
                    if key=='assistant':
                        key=app.assistant_bundle()
                        display = (tr('Sprachmodell-Laufzeit') if app.use_custom_gguf else display)+' · '+app.assistant_device
                    row=tk.Frame(panel,bg=PANEL_BG)
                    row.pack(fill='x',pady=(0,2))
                    value=tk.BooleanVar(self)
                    control=checkbox(row,display,value,lambda k=key:self.changed(k))
                    control.pack(side='left')
                    note=tk.Label(row,bg=PANEL_BG,fg=MUTED,padx=5)
                    note.pack(side='right')
                    self.file_labels[key]=note
                    if key in excluded:
                        set_control_state(control,'disabled')
                        note.configure(text=tr('Im Bildauftrag'))
                    else:
                        self.values[key]=value
                        self.notes[key]=note
                        note.configure(text=NOTES.get(key,tr('Modellhinweise')),cursor='hand2')
                        url=('https://github.com/ggml-org/llama.cpp/releases/tag/b9000' if key.endswith('_custom')
                             else CAT[key][0]['url'].split('/resolve/')[0])
                        note.bind('<Button-1>',lambda _,url=url:webbrowser.open(url))
        footer=tk.Frame(self,bg=APP_BG,padx=14,pady=10)
        footer.pack(fill='x')
        sources=tk.Frame(footer,bg=APP_BG)
        sources.pack(fill='x',pady=(0,8))
        ttk.Button(sources,text=tr('Modellordner wählen …'),command=self.folder).pack(side='left')
        ttk.Button(sources,text=tr('Datei zuordnen …'),command=self.assign).pack(side='left',padx=6)
        self.total=tk.StringVar(self)
        self.runtime=tk.StringVar(self)
        for variable in (self.total,self.runtime):
            tk.Label(footer,textvariable=variable,bg=APP_BG,fg=MUTED,anchor='w',wraplength=620).pack(fill='x',pady=(0,5))
        actions=tk.Frame(footer,bg=APP_BG)
        actions.pack(fill='x')
        ttk.Button(actions,text=tr('Alle auswählen'),command=lambda:self.select_all(True)).pack(side='left')
        ttk.Button(actions,text=tr('Auswahl leeren'),command=lambda:self.select_all(False)).pack(side='left',padx=6)
        self.submit=ttk.Button(actions,text=tr('Vorab laden'),style='Primary.TButton',command=self.apply)
        self.submit.pack(side='right')
        ttk.Button(actions,text=tr('Abbrechen'),command=self.destroy).pack(side='right',padx=6)
        self.bind('<Escape>',lambda _:self.destroy())
        self.bind('<Return>',lambda _:self.apply())
        self.scan()
        self.grab_set()
        self.focus_set()

    def folder(self):
        path=filedialog.askdirectory(parent=self,initialdir=self.app.folder or storage.ROOT,title=tr('Modellordner wählen'))
        if path:
            self.app.folder=path
            self.app.persist()
            self.scan()

    def assign(self):
        path=filedialog.askopenfilename(parent=self,initialdir=self.app.settings.get('weights_folder',self.app.folder or storage.ROOT),
                                       title=tr('Originaldatei auswählen'),filetypes=[(tr('Modell'),'*.safetensors *.pth *.gguf'),(tr('Alle Dateien'),'*')])
        if path:
            self.scan(Path(path))

    def scan(self, assign=None):
        if self.timer is not None:
            self.after_cancel(self.timer)
        if hasattr(self,'cancel'):
            self.cancel.set()
        self.cancel=cancel=Event()
        self.queue=events=Queue()
        self.plans.clear()
        self.errors.clear()
        folder,overrides=self.app.folder,dict(self.app.overrides)
        keys=tuple(self.values)
        for k in keys:
            if k not in self.touched:self.values[k].set(False)
        def work():
            store=Store(lambda _:None,cancel)
            try:
                if assign:
                    candidates=[s for k in keys for s in CAT[k] if s['size']==assign.stat().st_size]
                    match=next((s for s in candidates if store.verify(assign,s)),None)
                    if match:
                        overrides[match['sha256']]=str(assign)
                        events.put(('assigned',(match['sha256'],assign)))
                    else:
                        events.put(('notice',tr('Die Datei gehört zu keiner der angebotenen Modellversionen.')))
                for k in ('runtime',*keys):
                    try:
                        events.put(('plan',(k,inspect_files(k,store,folder,overrides))))
                    except (OSError,ValueError) as exc:
                        events.put(('error',(k,str(exc))))
            except Cancelled:
                return
            except OSError as exc:
                events.put(('notice',str(exc)))
            finally:
                events.put(('done',None))
        self.update_total()
        Thread(target=work,daemon=True).start()
        self.timer=self.after(50,self.poll)

    def poll(self):
        self.timer=None
        try:
            while True:
                kind,data=self.queue.get_nowait()
                if kind=='done':
                    self.update_total()
                    return
                if kind=='plan':
                    k,missing=data
                    self.plans[k]=missing
                    if k in self.notes:
                        self.notes[k].configure(text=amount(sum(missing.values())) if missing else tr('Vorhanden'))
                    if k in self.values and k not in self.touched:
                        self.values[k].set(not missing)
                elif kind=='assigned':
                    sha,path=data
                    self.app.overrides[sha]=str(path)
                    self.app.settings['weights_folder']=str(path.parent)
                    self.app.persist()
                elif kind=='notice':
                    messagebox.showinfo(tr('Datei zuordnen'),data,parent=self)
                elif kind=='error':
                    k,msg=data
                    self.errors[k]=msg
        except Empty:
            pass
        self.update_total()
        self.timer=self.after(75,self.poll)

    def changed(self,key):
        self.touched.add(key)
        self.update_total()

    def select_all(self,value):
        self.touched.update(self.values)
        for option in self.values.values():
            option.set(value)
        self.update_total()

    def update_total(self):
        selected=[k for k,v in self.values.items() if v.get()]
        needs_comfy=any(not k.startswith('assistant') for k in selected)
        required=(['runtime'] if needs_comfy else [])+selected
        issue=next((self.errors[k] for k in required if k in self.errors),None)
        ready=bool(selected) and all(k in self.plans for k in required)
        missing={p:n for k in required for p,n in self.plans.get(k,{}).items()}
        if not selected:
            msg=tr('Keine Auswahl')
        elif issue:
            msg=issue
        elif not ready:
            msg=tr('Modelldateien werden geprüft …')
        else:
            size=sum(missing.values())
            msg=tr('Noch etwa {} Download', amount(size)) if size else tr('Keine Downloads erforderlich')
        self.total.set(msg)
        self.runtime.set((tr('ComfyUI · bereits eingerichtet') if runtime_ready() else
                          tr('ComfyUI · wird mitgeladen') if self.plans.get('runtime') else tr('ComfyUI · wird eingerichtet')) if needs_comfy else '')
        self.submit.configure(state='normal' if ready else 'disabled')

    def apply(self):
        if 'disabled' not in self.submit.state():
            selected=tuple(k for k,v in self.values.items() if v.get())
            self.destroy()
            self.start(selected)

    def destroy(self):
        self.cancel.set()
        if self.timer is not None:self.after_cancel(self.timer)
        super().destroy()


class ModelDownloads:
    def __init__(self,app):
        self.app=app
        self.dialog=self.window=None
        self.active=False
        self.keys=()
        self.events=Queue()

    def update_language(self):
        if self.dialog is not None and self.dialog.winfo_exists():
            self.dialog.title(tr('Modelle vorab laden …'))
            self.dialog.update_total()
        if self.window is not None and self.window.winfo_exists():
            self.window.title(tr('Modelldownloads'))

    def open(self):
        if self.window is not None:
            self.window.deiconify()
            self.window.lift()
        elif self.dialog is not None and self.dialog.winfo_exists():
            self.dialog.lift()
        elif not self.app.closing:
            self.dialog=PreloadDialog(self.app,self.begin,self.app.job_keys)

    def begin(self,keys):
        self.keys=keys
        self.active=True
        self.cancel=Event()
        self.window=win=tk.Toplevel(self.app.win,bg=APP_BG,padx=14,pady=12)
        win.title(tr('Modelldownloads'))
        win.transient(self.app.win)
        win.protocol('WM_DELETE_WINDOW',self.dismiss)
        win.bind('<Escape>',lambda _:self.dismiss())
        panel=tk.Frame(win,bg=PANEL_BG,padx=12,pady=10)
        panel.pack(fill='both',expand=True)
        self.title=tk.Label(panel,bg=PANEL_BG,fg=TEXT,width=48,anchor='w',justify='left')
        self.title.pack(fill='x')
        self.bar=ProgressTrack(panel,PANEL_BG,GOLD,BORDER)
        self.bar.pack(fill='x',pady=6)
        self.detail=tk.Label(panel,bg=PANEL_BG,fg=MUTED,wraplength=410,justify='left',anchor='w')
        self.detail.pack(fill='x')
        actions=tk.Frame(win,bg=APP_BG)
        actions.pack(fill='x',pady=(8,0))
        self.hide=ttk.Button(actions,text=tr('Ausblenden'),command=self.dismiss)
        self.hide.pack(side='right')
        self.stop=ttk.Button(actions,text=tr('Abbrechen'),command=self.abort)
        self.stop.pack(side='right',padx=6)
        self.app.preload_button.configure(text=tr('Modelldownloads …'))
        folder,overrides=self.app.folder,dict(self.app.overrides)
        def work():
            store=Store(lambda m:self.events.put(('status',m)),self.cancel,lambda p:self.events.put(('progress',p)))
            failures=[]
            try:
                for k in keys:
                    check(self.cancel)
                    if k.endswith('_custom'):
                        label=tr('Sprachmodell-Laufzeit')
                    else:
                        label = LABELS['assistant'] if k=='assistant_cuda' else LABELS[k]
                    self.events.put(('name',label))
                    try:
                        store.ensure(k,folder,overrides)
                    except (OSError,ValueError,RuntimeError) as exc:
                        failures.append(f'{label} · {exc}')
                check(self.cancel)
                if any(not k.startswith('assistant') for k in keys):
                    self.events.put(('name',LABELS['runtime']))
                    store.runtime()
            except Cancelled:
                pass
            except Exception as exc:
                failures.append(str(exc))
            finally:
                self.events.put(('done',failures))
        Thread(target=work,daemon=True).start()

    def abort(self):
        if self.active:
            self.cancel.set()
            self.stop.state(['disabled'])
            self.title.configure(text=tr('Abbruch läuft …'))

    def dismiss(self):
        if self.active:
            self.window.withdraw()
        else:
            self.window.destroy()
            self.window=None
            self.app.preload_button.configure(text=tr('Modelle vorab laden …'))

    def tick(self):
        while self.active:
            try:kind,data=self.events.get_nowait()
            except Empty:return
            if kind=='done':
                self.active=False
                self.keys=()
                cancelled=self.cancel.is_set()
                self.stop.pack_forget()
                self.hide.configure(text=tr('Schließen'))
                msg=(tr('Einrichtung abgebrochen. Teil-Downloads bleiben erhalten.') if cancelled else
                     tr('Vorab-Laden mit Fehlern.') if data else tr('Einrichtung abgeschlossen.'))
                self.title.configure(text=msg)
                self.detail.configure(text='\n'.join(data))
                self.bar.set(0 if cancelled or data else 100)
                if self.window.state()=='withdrawn':
                    if data:self.open()
                    else:self.dismiss()
            elif not self.cancel.is_set():
                if kind=='name':
                    self.title.configure(text=data)
                    self.detail.configure(text='')
                    self.bar.set(None)
                elif kind=='status':
                    self.detail.configure(text=data)
                    self.bar.set(None)
                else:self.bar.set(data)
