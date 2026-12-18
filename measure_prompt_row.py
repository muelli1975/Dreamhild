from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
import tkinter as tk
from tkinter import ttk
from app import App
from builtin_presets import CPU_PRESETS, BUILTIN_PRESETS
import sys

lang = sys.argv[1]
scale = int(sys.argv[2])
with TemporaryDirectory() as temp, patch("app.ROOT", Path(temp)):
    win = tk.Tk()
    win.tk.call("tk", "scaling", scale / 75)
    app = App(win)
    app.change_language(lang)
    app.restore(BUILTIN_PRESETS[CPU_PRESETS[0]])
    win.update()
    win.geometry(f"{win.minsize()[0]}x555+0+0")
    win.update()
    neg = app.prompt_tabs["Negativ"]
    head = neg.master
    prompt = app.prompts_button
    assistant = head.grid_slaves(row=0,column=3)[0]
    style = ttk.Style(win)
    style.configure("Slim.Input.TMenubutton", padding=(2,2))
    plain = ttk.Menubutton(head,text="Prompt",style="Input.TMenubutton")
    natural = ttk.Menubutton(head,text="Prompt",width=0,padding=(2,2),style="Input.TMenubutton")
    for width,height in ((win.minsize()[0],555),(1280,860)):
        win.geometry(f"{width}x{height}+0+0")
        win.update()
        assert prompt.winfo_width() == natural.winfo_reqwidth() < plain.winfo_reqwidth()
        assert prompt.cget('text') == 'Prompt'
        assert prompt.winfo_rootx() + prompt.winfo_width() <= app.prompt_tabs['Positiv'].winfo_rootx()
        assert neg.winfo_rootx() + neg.winfo_width() <= assistant.winfo_rootx()
        print('WIDTH', lang, scale, width, plain.winfo_reqwidth(), prompt.winfo_width(),flush=True)
    win.destroy()
