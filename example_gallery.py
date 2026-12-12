"""The three selected reference images for each checkpoint, cached on first use."""
from contextlib import suppress
from http.client import HTTPException
from io import BytesIO
import json
from queue import SimpleQueue, Empty
from threading import Thread
from urllib.request import Request, urlopen
from uuid import uuid4
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageOps, ImageTk
from language import tr
from storage import RES
from theme import APP_BG, MUTED, PREVIEW_BG, GOLD_LIGHT, TEXT, SECONDARY_BG

GALLERY = json.loads((RES/'assets/examples.json').read_text(encoding='utf-8'))


def preview_path(root, model, item):
    return root/'work'/'examples'/f"{model}-{item['id']}.webp"


def load_preview(root, model, item):
    path = preview_path(root, model, item)
    try:
        with Image.open(path) as cached:
            return cached.convert('RGB')
    except OSError:
        pass
    with urlopen(Request(item['url'], headers={'User-Agent':'Dreamhild'}),timeout=15) as response:
        data = response.read(12*1024*1024+1)
    if len(data)>12*1024*1024:
        raise ValueError('Oversized preview')
    with Image.open(BytesIO(data)) as original:
        if original.width*original.height > 16_000_000:
            raise ValueError('Oversized image')
        original.thumbnail((960,960),Image.Resampling.LANCZOS)
        image = ImageOps.exif_transpose(original).convert('RGB')
        image.info.clear()
    tmp = path.with_suffix(f'.{uuid4().hex}.webp')
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(tmp,quality=88)
        tmp.replace(path)
    except OSError:
        # A read-only folder should not prevent viewing a downloaded image.
        pass
    finally:
        with suppress(OSError):
            tmp.unlink(missing_ok=True)
    return image


def prompt_column(frame, column, item, apply, *, caption=None):
    frame.columnconfigure(column,weight=1,uniform='examples')
    frame.rowconfigure(2,weight=1)
    if caption:
        ttk.Label(frame,text=caption,foreground=GOLD_LIGHT).grid(row=0,column=column,pady=5)
    note = ('Nach Bild formuliert' if item.get('derived') else
            'Ohne externes Embedding' if item.get('adapted') else
            'Ohne Zusatzmodelle' if item.get('extras') else
            'Positivprompt gekürzt' if item.get('shortened') else '')
    if note:
        ttk.Label(frame,text=tr(note),foreground=MUTED).grid(row=1,column=column)
    pane=ttk.Frame(frame)
    pane.grid(row=2,column=column,sticky='nsew',padx=4,pady=6)
    field=tk.Text(pane,wrap='word',width=1,height=4,font=('Segoe UI',10),bg=SECONDARY_BG,
                  fg=TEXT,relief='flat',bd=0,highlightthickness=0,padx=9,pady=6)
    scroll=ttk.Scrollbar(pane,command=field.yview)
    field.configure(yscrollcommand=scroll.set)
    scroll.pack(side='right',fill='y')
    field.pack(fill='both',expand=True)
    field.tag_configure('heading',foreground=GOLD_LIGHT,font=('Segoe UI',10,'bold'))
    for key,label in (('positive','Positiv'),('negative','Negativ')):
        if item[key]:
            if key=='negative':
                field.insert('end','\n\n')
            field.insert('end',tr(label)+'\n','heading')
            field.insert('end',item[key])
    field.configure(state='disabled')
    ttk.Button(frame,text=tr('Prompt übernehmen'),style='Input.TButton',
               command=lambda:apply(item['positive'],item['negative'])).grid(
                   row=3,column=column,padx=4,sticky='ew')


def show_gallery(parent, root, model, apply, groups):
    items = GALLERY[model]
    tabs=ttk.Frame(parent)
    tabs.pack(fill='x',pady=(0,8))
    pages=ttk.Frame(parent)
    pages.pack(fill='both',expand=True)
    pages.columnconfigure(0,weight=1)
    pages.rowconfigure(0,weight=1)
    active=tk.IntVar(parent,0)
    tabs.active=active

    def page(index,title):
        panel=tk.Frame(pages,bg=APP_BG,name='gallery' if not index else f'group{index}')
        panel.grid(row=0,column=0,sticky='nsew')
        ttk.Radiobutton(tabs,style='Mode.TRadiobutton',text=tr(title),variable=active,
                        value=index,command=panel.tkraise).pack(side='left',padx=3)
        return panel

    frame=page(0,'Beispielbilder')
    for index,(source,entries) in enumerate(groups,1):
        panel=page(index,source)
        for column,(name,pos,neg,_,shortened) in enumerate(entries):
            prompt_column(panel,column,dict(positive=pos,negative=neg,shortened=shortened),
                          apply,caption=tr(name))
    frame.tkraise()
    width=min(320,(parent.winfo_screenwidth()-100)//3)
    height=min(250,max(125,parent.winfo_screenheight()//4))
    results = SimpleQueue()
    slots = []

    def fetch(index, item):
        try:
            image = load_preview(root,model,item)
        except (OSError,ValueError,SyntaxError,HTTPException,Image.DecompressionBombError):
            image = None
        results.put((index,image))

    pending = None
    def cancel(event):
        for slot in slots:
            slot.photo=None
        if pending is not None:
            frame.after_cancel(pending)
    frame.bind('<Destroy>',cancel)

    def display(remaining):
        nonlocal pending
        pending = None
        while remaining:
            try:
                index,image = results.get_nowait()
            except Empty:
                pending = frame.after(40,display,remaining)
                return
            remaining -= 1
            slot = slots[index]
            if image is None:
                slot.configure(text=tr('Vorschau nicht verfügbar'))
                continue
            thumb = image.copy()
            thumb.thumbnail((width,height),Image.Resampling.LANCZOS)
            slot.photo = ImageTk.PhotoImage(thumb,master=slot)
            slot.configure(image=slot.photo,text='')

    for i,item in enumerate(items):
        box = tk.Frame(frame,bg=PREVIEW_BG,width=width,height=height)
        box.grid(row=0,column=i,padx=4,sticky='ew')
        box.pack_propagate(False)
        slot = tk.Label(box,bg=PREVIEW_BG,fg=MUTED,bd=0,text=tr('Bild wird geladen …'))
        slot.pack(fill='both',expand=True)
        slots.append(slot)
        prompt_column(frame,i,item,apply)
        Thread(target=fetch,args=(i,item),daemon=True).start()
    display(len(items))
