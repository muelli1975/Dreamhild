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
    usual = neg.cget("text")
    original_width = head.winfo_width()
    for name, label, slim in (("current", usual, False),
                              ("long", ("Negativ · ohne Wirkung" if lang=="de" else "Negative · no effect"), False),
                              ("long-slim", ("Negativ · ohne Wirkung" if lang=="de" else "Negative · no effect"), True),
                              ("short-slim", ("Negativ · inaktiv" if lang=="de" else "Negative · inactive"), True)):
        neg.configure(text=label)
        if slim:
            prompt.configure(style="Slim.Input.TMenubutton", width=0)
            prompt.grid_configure(padx=(0,4))
        win.update()
        gap = assistant.winfo_rootx() - (neg.winfo_rootx()+neg.winfo_width())
        print("ROW", lang, scale, name, "original", original_width, "actual", head.winfo_width(), "needed",head.winfo_reqwidth(),"gap",gap,"prompt",prompt.winfo_width(),"editor",app.prompt.winfo_height(),"minwindow",win.minsize()[0], flush=True)
    win.destroy()
