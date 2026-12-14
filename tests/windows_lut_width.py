"""Measure every localized LUT entry against native ttk on Windows."""
import tkinter as tk
from tkinter import ttk
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from ui_review import App, snapshot
from language import lut_label
from looks import catalog
from PIL import Image

def measure():
    win = tk.Tk()
    app = App(win)
    look = app.look_controls
    output = Path('work/lut')
    output.mkdir(parents=True, exist_ok=True)
    app.accept_base((Path('base.png'), dict(width=768,height=512,seed=12,model='dream'),2.1),
                    Image.new('RGB',(768,512),'steelblue'))
    win.update()
    look.check.toggle()
    probe = ttk.Menubutton(win, style=look.choose.cget('style'))
    failures = []
    for lang in ('de','en'):
        app.change_language(lang)
        win.update()
        for width, height in ((760,480),(800,510),(860,555),(980,670),(1280,860)):
            win.geometry(f'{width}x{height}+0+0')
            win.update()
            margins = []
            with patch.object(app.canvas,'preview_look'):
                for key, entry in catalog().items():
                    name = lut_label(entry)
                    menu, index = look.menu.choices[key]
                    assert menu.entrycget(index,'label') == name
                    menu.invoke(index)
                    probe.configure(text=name)
                    win.update_idletasks()
                    assert look.choose.cget('text') == name
                    margins.append((look.choose.winfo_width()-probe.winfo_reqwidth(),name,key))
            margin, name, key = min(margins)
            clipped = [n for slack,n,k in margins if slack < 0]
            print(lang, win.winfo_width(), 'px', len(margins), 'labels, widest:', name, 'available:',look.choose.winfo_width(),'margin:',margin,'clipped:',clipped,flush=True)
            look.select(key)
            win.update()
            snapshot(win,output/f'LUT-{lang}-{width}.png')
            if clipped:
                failures.append((lang,width,clipped))
    probe.destroy()
    app.close()
    assert not failures, failures

if __name__ == '__main__':
    with TemporaryDirectory() as tmp, patch('app.ROOT', Path(tmp)), patch('prompt_assistant.ROOT', Path(tmp)):
        measure()
