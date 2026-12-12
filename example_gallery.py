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
from theme import APP_BG, MUTED, PREVIEW_BG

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


def show_gallery(parent, root, model, apply):
    items = GALLERY.get(model)
    if not items:
        return
    frame = tk.Frame(parent,bg=APP_BG,name='gallery')
    frame.pack(fill='x',pady=(0,8))
    width = min(244, (parent.winfo_screenwidth()-80)//3)
    height = min(292, max(140, parent.winfo_screenheight()-385))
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
                slot.configure(text=items[index]['positive'][:140]+'…',wraplength=width-24)
                continue
            thumb = image.copy()
            thumb.thumbnail((width,height),Image.Resampling.LANCZOS)
            slot.photo = ImageTk.PhotoImage(thumb,master=slot)
            slot.configure(image=slot.photo,text='',cursor='hand2')

    for i,item in enumerate(items):
        box = tk.Frame(frame,bg=PREVIEW_BG,width=width,height=height)
        box.grid(row=0,column=i,padx=(0 if not i else 6,0))
        box.pack_propagate(False)
        slot = tk.Label(box,bg=PREVIEW_BG,fg=MUTED,bd=0,text=tr('Bild wird geladen …'))
        slot.pack(fill='both',expand=True)
        slots.append(slot)
        def use(entry=item):
            apply(entry['positive'],entry['negative'])
        slot.bind('<Button-1>',lambda event,callback=use:callback())
        slot.configure(cursor='hand2')
        ttk.Button(frame,text=tr('Prompt übernehmen'),style='Input.TButton',command=use).grid(
            row=1,column=i,padx=(0 if not i else 6,0),pady=(5,0),sticky='ew')
        if item.get('derived') or item.get('adapted'):
            note = 'Nach Bild formuliert' if item.get('derived') else 'Ohne externes Embedding'
            ttk.Label(frame,text=tr(note),foreground=MUTED).grid(row=2,column=i,pady=(3,0))
        Thread(target=fetch,args=(i,item),daemon=True).start()
    display(len(items))
