"""Dreamhild 0.1.0 – portable Windows front end."""
import json
import os
from pathlib import Path
import queue
import secrets
import shutil
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import traceback
import uuid
import webbrowser
from PIL import Image, ImageTk
from engine import Engine
from storage import ROOT, RES, CAT, Store, Cancelled, check, runtime_ready, available_path, load_json, write_json
from dreamhild_workflows import MODELS, UPSCALERS, PROCEDURES, SIZES, HEIGHTS, base_graph, output_graph, target_size, prompts

VERSION = '0.1.0'
BG, PANEL, TEXT, MUTED, GOLD = '#202226','#292c31','#eeeae2','#bdb9b2','#ebc275'
LABELS = {'runtime':'ComfyUI · Windows NVIDIA',**MODELS,**UPSCALERS}
URLS = {'pony':'https://cyberdelia.nl/models/cyberrealistic-pony',
        'semi':'https://cyberdelia.nl/models/cyberillustrious-semi-realistic',
        'ultra':'https://huggingface.co/Kim2091/UltraSharp','vosr':'https://huggingface.co/CSWRY/VOSR',
        'seedvr':'https://huggingface.co/Comfy-Org/SeedVR2','runtime':'https://github.com/Comfy-Org/ComfyUI/releases/tag/v0.44.0'}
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
        self.ratio=0.5
        self.left_image=self.right_image=None
        self.preview_job=None
        self.win.title('Dreamhild '+VERSION)
        self.win.geometry('1180x800')
        self.win.minsize(890,675)
        self.win.configure(bg=BG)
        if sys.platform=='win32': self.win.iconbitmap(str(RES/'assets/dreamhild.ico'))
        style=ttk.Style(win)
        style.theme_use('clam')
        style.configure('.',background=BG,foreground=TEXT,font=('Segoe UI',10))
        style.configure('TButton',background=PANEL,padding=(8,5))
        style.map('TButton',background=[('active','#40444a')],foreground=[('disabled','#888888')])
        style.configure('TEntry',fieldbackground=PANEL,foreground=TEXT,insertcolor=TEXT)
        style.configure('TCombobox',fieldbackground=PANEL,foreground=TEXT,background=PANEL)
        style.map('TCombobox',fieldbackground=[('readonly',PANEL)],foreground=[('readonly',TEXT)])
        style.configure('Gold.TButton',foreground='#191919',background=GOLD)
        style.map('Gold.TButton',background=[('active','#f2d598')])
        win.option_add('*TCombobox*Listbox.background',PANEL)
        win.option_add('*TCombobox*Listbox.foreground',TEXT)
        self.status=tk.StringVar(value='Bereit')
        self.summary=tk.StringVar()
        self.caption=tk.StringVar()
        self.model=tk.StringVar(value=next(iter(MODELS.values())))
        self.format=tk.StringVar(value='1216 × 832')
        self.method=tk.StringVar(value=PROCEDURES[0])
        self.height=tk.StringVar(value='Grundgröße')
        self.up=tk.StringVar(value=UPSCALERS['ultra'])
        self.seed=tk.StringVar()
        self.profile=tk.StringVar(value='Modellvorgabe')
        self.folder=self.settings.get('model_folder','')
        self.overrides=self.settings.get('files',{})
        self.output=Path(self.settings.get('output',str(ROOT/'output')))
        self.presets=self.settings.get('presets',{})
        self.sound=tk.BooleanVar(value=self.settings.get('sound',True))
        self.controls=[]
        menu=tk.Menu(win)
        tools=tk.Menu(menu,tearoff=False)
        tools.add_command(label='Modelle herunterladen …',command=self.downloads)
        tools.add_command(label='Vorhandenen Modellordner wählen …',command=self.select_models)
        tools.add_command(label='Ausgabeordner wählen …',command=self.select_output)
        tools.add_command(label='Ausgabeordner öffnen',command=self.open_output)
        tools.add_separator()
        tools.add_checkbutton(label='Abschlusston',variable=self.sound,command=self.persist)
        menu.add_cascade(label='Einstellungen',menu=tools)
        win.config(menu=menu)
        layout=ttk.Frame(win,padding=13)
        layout.pack(fill='both',expand=True)
        layout.columnconfigure(1,weight=1)
        layout.rowconfigure(0,weight=1)
        left=ttk.Frame(layout,padding=(0,0,15,0),width=315)
        left.grid(row=0,column=0,sticky='nsew')
        left.columnconfigure(0,weight=1)
        def combo(label,var,options):
            row=left.grid_size()[1]
            ttk.Label(left,text=label).grid(row=row,column=0,sticky='w',pady=(6,2))
            widget=ttk.Combobox(left,textvariable=var,values=options,state='readonly',width=33)
            widget.grid(row=row+1,column=0,sticky='ew')
            self.controls.append((widget,'readonly'))
            return widget
        self.modelbox=combo('Modell',self.model,list(MODELS.values()))
        self.profilebox=combo('Preset',self.profile,['Modellvorgabe',*self.presets])
        self.profilebox.bind('<<ComboboxSelected>>',lambda _:self.apply_profile())
        r=left.grid_size()[1]
        line=ttk.Frame(left);line.grid(row=r,column=0,sticky='ew',pady=(4,0))
        ttk.Button(line,text='Preset speichern …',command=self.save_profile).pack(side='left')
        ttk.Button(line,text='Modelle laden …',command=self.downloads).pack(side='right')
        r+=1
        ttk.Label(left,text='Prompt').grid(row=r,column=0,sticky='w',pady=(9,2))
        self.prompt=tk.Text(left,height=5,width=30,wrap='word',undo=True,background=PANEL,
                            foreground=TEXT,insertbackground=TEXT,relief='flat',padx=7,pady=5)
        self.prompt.grid(row=r+1,column=0,sticky='ew')
        self.controls.append((self.prompt,'normal'))
        self.formatbox=combo('Grundgröße',self.format,[f'{w} × {h}' for w,h in SIZES])
        combo('Verfahren',self.method,PROCEDURES)
        combo('Ausgabegröße',self.height,list(HEIGHTS))
        self.upbox=combo('Upscaler',self.up,list(UPSCALERS.values()))
        row=left.grid_size()[1]
        ttk.Label(left,text='Seed · leer für Zufall').grid(row=row,column=0,sticky='w',pady=(7,2))
        line=ttk.Frame(left);line.grid(row=row+1,column=0,sticky='ew')
        line.columnconfigure(0,weight=1)
        seedentry=ttk.Entry(line,textvariable=self.seed,width=15);seedentry.grid(row=0,column=0,sticky='ew')
        ttk.Button(line,text='Übernehmen',command=self.reuse_seed).grid(row=0,column=1,padx=(3,0))
        self.controls.append((seedentry,'normal'))
        ttk.Label(left,textvariable=self.summary,foreground=GOLD).grid(row=row+2,column=0,sticky='w',pady=6)
        self.start=ttk.Button(left,text='Generieren',style='Gold.TButton',command=lambda:self.submit(False))
        self.start.grid(row=row+3,column=0,sticky='ew')
        self.apply=ttk.Button(left,text='Auf Grundbild anwenden',command=lambda:self.submit(True))
        self.apply.grid(row=row+4,column=0,sticky='ew',pady=3)
        self.abort=ttk.Button(left,text='Stoppen',state='disabled',command=self.cancel.set)
        self.abort.grid(row=row+5,column=0,sticky='ew')
        right=ttk.Frame(layout);right.grid(row=0,column=1,sticky='nsew')
        right.columnconfigure(0,weight=1);right.rowconfigure(0,weight=1)
        self.canvas=tk.Canvas(right,bg='#181a1d',highlightthickness=0)
        self.canvas.grid(row=0,column=0,sticky='nsew')
        self.canvas.bind('<Configure>',lambda _:self.schedule_draw())
        self.canvas.bind('<Button-1>',self.drag);self.canvas.bind('<B1-Motion>',self.drag)
        self.canvas.bind('<Double-Button-1>',lambda _:self.open_result())
        ttk.Label(right,textvariable=self.caption,wraplength=620).grid(row=1,column=0,sticky='w',pady=5)
        ttk.Separator(win).pack(fill='x')
        ttk.Label(win,textvariable=self.status,padding=(12,6),wraplength=1020).pack(fill='x')
        for v in (self.height,self.method,self.format):v.trace_add('write',lambda *_:self.refresh())
        self.restore(self.settings.get('last',{}))
        self.refresh()
        self.win.protocol('WM_DELETE_WINDOW',self.close)
        self.win.after(70,self.drain)

    def state(self):
        return dict(model=self.model.get(),size=self.format.get(),method=self.method.get(),
                    height=self.height.get(),up=self.up.get(),seed=self.seed.get(),prompt=self.prompt.get('1.0','end-1c'))

    def restore(self, d):
        for key,var,allowed in [('model',self.model,MODELS.values()),('size',self.format,self.formatbox['values']),
                                ('method',self.method,PROCEDURES),('height',self.height,HEIGHTS),('up',self.up,UPSCALERS.values())]:
            if d.get(key) in allowed:var.set(d[key])
        self.seed.set(d.get('seed',''))
        self.prompt.delete('1.0','end');self.prompt.insert('1.0',d.get('prompt',''))

    def persist(self):
        self.settings.update(last=self.state(),model_folder=self.folder,files=self.overrides,
                             output=str(self.output),sound=self.sound.get(),presets=self.presets)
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
                           'height':'Grundgröße','up':UPSCALERS['ultra'],'prompt':self.prompt.get('1.0','end-1c')})
        self.refresh()

    def select_models(self):
        if self.busy:return
        directory=filedialog.askdirectory(title='Modellordner wählen (z. B. ComfyUI/models)')
        if directory:self.folder=directory;self.persist()

    def select_output(self):
        if self.busy:return
        directory=filedialog.askdirectory(title='Ausgabeordner wählen')
        if directory:self.output=Path(directory);self.persist()

    def open_output(self):
        self.output.mkdir(parents=True,exist_ok=True)
        if sys.platform=='win32':os.startfile(self.output)

    def open_result(self):
        current=self.variant or self.base
        if current and sys.platform=='win32':os.startfile(current[0])

    def reuse_seed(self):
        if not self.busy and self.last_seed is not None:self.seed.set(str(self.last_seed))

    def downloads(self):
        if self.busy:return
        dlg=tk.Toplevel(self.win);dlg.title('Modelle herunterladen');dlg.transient(self.win);dlg.grab_set()
        frame=ttk.Frame(dlg,padding=14);frame.pack(fill='both',expand=True)
        checks={}
        for i,(k,label) in enumerate(LABELS.items()):
            ready=(runtime_ready() if k=='runtime' else all(available_path(s,self.folder,self.overrides) for s in CAT[k]))
            var=tk.BooleanVar(value=False);checks[k]=var
            ttk.Checkbutton(frame,text=label,variable=var).grid(row=i,column=0,sticky='w',pady=3)
            mb=sum(s.get('size',0) for s in CAT[k])/1e6
            ttk.Label(frame,text='Vorhanden' if ready else (f'{mb:,.0f} MB'.replace(',','.') if mb else 'ca. 6.940 MB')).grid(row=i,column=1,padx=10)
            ttk.Button(frame,text='Quelle',command=lambda key=k:webbrowser.open(URLS[key])).grid(row=i,column=2)
            if k in ('pony','semi','ultra'):
                def assign(key=k):
                    fn=filedialog.askopenfilename(parent=dlg,title='Originaldatei auswählen',filetypes=[('Modell','*.safetensors *.pth'),('Alle Dateien','*')])
                    if fn:
                        self.overrides[CAT[key][0]['sha256']]=fn;self.persist();dlg.destroy();self.downloads()
                ttk.Button(frame,text='Datei zuordnen …',command=assign).grid(row=i,column=3,padx=3)
        def preload():
            keys=[k for k,v in checks.items() if v.get()]
            if keys:
                dlg.destroy()
                self.run(lambda store: self.prepare(store,keys))
        ttk.Button(frame,text='Auswahl herunterladen',command=preload).grid(row=len(checks),column=0,sticky='w',pady=(10,0))

    def prepare(self,store,keys):
        files={}
        for k in keys:
            if k=='runtime':store.runtime();continue
            paths=store.ensure(k,self.folder,self.overrides)
            if k in MODELS:files['checkpoint']=paths[0]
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

    def refresh(self):
        w,h=map(int,self.format.get().split(' × '))
        target=HEIGHTS[self.height.get()]
        detail=self.method.get()==PROCEDURES[1]
        if detail and not target:
            self.height.set('2160 px Höhe')
            return
        a,b=target_size(w,h,target)
        self.summary.set(f'{w} × {h}  →  {a} × {b}' if (w,h)!=(a,b) else f'{w} × {h}')
        self.upbox.configure(state='readonly' if target>h and not self.busy else 'disabled')
        self.apply.configure(state='normal' if self.base and not self.busy and target else 'disabled')

    def submit(self,reuse):
        if self.busy or (reuse and not self.base):return
        if reuse:
            recipe=dict(self.base[1]);base_path=self.base[0]
        else:
            subject=self.prompt.get('1.0','end-1c').strip()
            if not subject:
                self.prompt.focus_set();self.status.set('Bitte einen Prompt eingeben.');return
            key=identity(MODELS,self.model.get())
            try:
                seed=int(self.seed.get().strip()) if self.seed.get().strip() else secrets.randbits(53)
                if not 0<=seed<=2**63-1:raise ValueError
            except ValueError:
                messagebox.showerror('Seed','Bitte eine ganze Zahl zwischen 0 und 9223372036854775807 eingeben.');return
            w,h=map(int,self.format.get().split(' × '))
            pos,neg=prompts(key,subject)
            recipe=dict(model=key,checkpoint=MODELS[key],width=w,height=h,seed=seed,subject=subject,positive=pos,negative=neg)
            base_path=None
        height=HEIGHTS[self.height.get()]
        refine=self.method.get()==PROCEDURES[1]
        up=identity(UPSCALERS,self.up.get())
        keys=['runtime']
        if not reuse or refine:keys.append(recipe['model'])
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
                graph=base_graph(recipe,names['checkpoint'])
                base,elapsed=self.engine.render(graph,recipe,self.output,'Grundbild',store.status,preview,self.cancel)
                self.events.put(('base',(base,recipe,elapsed)))
            if height:
                check(self.cancel)
                inputfile=self.engine.input/(uuid.uuid4().hex+'.png')
                shutil.copyfile(base,inputfile)
                try:
                    store.status('Variante wird berechnet …')
                    graph=output_graph(recipe,inputfile.name,names,up,height,refine)
                    method='SDXL-Test' if refine else (up if height>recipe['height'] else 'Lanczos')
                    variant=dict(recipe,source=base.name,method=method,upscaler=up if height>recipe['height'] else None,height_output=height)
                    result,elapsed=self.engine.render(graph,variant,self.output,method,store.status,preview,self.cancel)
                    self.events.put(('variant',(result,variant,elapsed)))
                finally:
                    inputfile.unlink(missing_ok=True)
        self.run(process)

    def run(self,work):
        self.busy=True;self.cancel.clear();self.start.state(['disabled']);self.abort.state(['!disabled'])
        for widget,_ in self.controls:widget.configure(state='disabled')
        self.apply.configure(state='disabled')
        self.status.set('Vorbereitung …')
        def worker():
            try:
                work(Store(lambda msg:self.events.put(('status',msg)),self.cancel))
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
            if kind=='status':self.status.set(value)
            elif kind=='preview':last_preview=value
            elif kind in ('base','variant'):
                last_preview=None
                with Image.open(value[0]) as im: picture=im.convert('RGB')
                if kind=='base':
                    self.base=value;self.variant=None;self.last_seed=value[1]['seed']
                    self.left_image=picture;self.right_image=None
                else:self.variant=value;self.right_image=picture
                self.show_caption();self.schedule_draw()
            elif kind in ('done','error'):
                last_preview=None;self.busy=False
                for widget,state in self.controls:widget.configure(state=state)
                self.start.state(['!disabled']);self.abort.state(['disabled']);self.refresh()
                self.status.set(value)
                if self.base:
                    with Image.open(self.base[0]) as im:self.left_image=im.convert('RGB')
                if self.variant:
                    with Image.open(self.variant[0]) as im:self.right_image=im.convert('RGB')
                self.schedule_draw()
                if self.closing:
                    self.close();return
                if kind=='error':messagebox.showerror('Dreamhild',value)
                elif value=='Fertig' and self.sound.get() and sys.platform=='win32':
                    import winsound
                    winsound.PlaySound(str(RES/'assets/ready.wav'),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
        if last_preview is not None:
            self.left_image=last_preview;self.right_image=None;self.schedule_draw()
        self.win.after(70,self.drain)

    def show_caption(self):
        if not self.base:return
        text=f'Grundbild · {self.base[2]:.1f} s · Seed {self.base[1]["seed"]}'
        if self.variant:text+=f'     |     {self.variant[1]["method"]} · {self.variant[2]:.1f} s · Trennlinie ziehen'
        self.caption.set(text)

    def schedule_draw(self):
        if self.preview_job:self.win.after_cancel(self.preview_job)
        self.preview_job=self.win.after(10,self.draw)

    def draw(self):
        self.preview_job=None
        self.canvas.delete('all')
        if self.left_image is None:return
        w,h=self.canvas.winfo_width(),self.canvas.winfo_height()
        img=self.left_image
        factor=min(w/img.width,h/img.height)
        size=(max(1,round(img.width*factor)),max(1,round(img.height*factor)))
        render=img.resize(size,Image.Resampling.LANCZOS)
        start=(w-size[0])//2
        if self.right_image:
            x=min(size[0],max(0,round(self.ratio*size[0])))
            right=self.right_image.resize(size,Image.Resampling.LANCZOS)
            render.paste(right.crop((x,0,*size)),(x,0))
        self.photo=ImageTk.PhotoImage(render)
        top=(h-size[1])//2
        self.canvas.create_image(start,top,image=self.photo,anchor='nw')
        self.bounds=(start,size[0])
        if self.right_image:self.canvas.create_line(start+x,top,start+x,top+size[1],fill=GOLD,width=2)

    def drag(self,event):
        if self.right_image and hasattr(self,'bounds'):
            start,width=self.bounds;self.ratio=max(0,min(1,(event.x-start)/width));self.schedule_draw()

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
            app.method.set(PROCEDURES[1]);app.refresh()
            assert app.height.get()=='2160 px Höhe' and '3157' in app.summary.get()
            app.method.set(PROCEDURES[0]);app.height.set('Grundgröße')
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
