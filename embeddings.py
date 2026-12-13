"""Optional negative embeddings. The editable prompt is the source of truth."""
import re
import tkinter as tk
from tkinter import ttk

from language import tr
from prompting import NEGATIVE
from theme import BORDER, PANEL_BG, checkbox, set_control_state

PAIR = ('BadDream', 'UnrealisticDream')
ALTERNATIVES = {'cyber':'CyberRealistic_Negative_New', 'pony':'CyberRealistic_Negative_PONY',
                'cyberxl':'CyberRealistic_Negative_SDXL'}
OPTIONS = {'dream':PAIR, 'rv':PAIR, 'rev':('EasyNegative',),
           **{key:(name,) for key,name in ALTERNATIVES.items()}}
NAMES = tuple(dict.fromkeys(name for names in OPTIONS.values() for name in names))
TOKEN = re.compile(r'(?<![\w:])embedding:('+'|'.join(NAMES)+r')(?:\.(?:pt|safetensors))?(?![\w.-])')


def active(text):
    return set(TOKEN.findall(text))


def update(key, text, name, checked):
    if checked == (name in active(text)):
        return text
    token = 'embedding:'+name
    if name=='UnrealisticDream':
        token = '('+token+':1.2)'
    standard = NEGATIVE[key]
    alternative = key in ALTERNATIVES
    if checked:
        if alternative and (text==standard or text.startswith(standard+',')):
            return token + text[len(standard):]
        return text.rstrip().rstrip(',')+', '+token if text.strip() else token
    target = r'(?<![\w:])embedding:'+re.escape(name)+r'(?:\.(?:pt|safetensors))?(?![\w.-])'
    pattern = re.compile(r'\(\s*'+target+r'(?:\s*:\s*[-+.\d]+)?\s*\)|'+target)
    if alternative and pattern.match(text) and pattern.match(text).end()==len(text.split(',',1)[0]):
        return pattern.sub(standard,text,count=1)
    # Delete one neighbouring separator only, preserving other terms and weights.
    for match in reversed(list(pattern.finditer(text))):
        left,right=text[:match.start()],text[match.end():]
        if re.match(r'^\s*,',right):
            right=re.sub(r'^\s*,\s*','',right)
        else:
            left=re.sub(r',\s*$','',left)
        text=left+right
    return text.strip()


class EmbeddingPicker:
    def __init__(self,parent,app):
        self.app=app
        self.popup=None
        self.button=ttk.Button(parent,style='Input.TButton',command=self.open)
        self.button.grid(row=1,column=0,sticky='ew',pady=(4,0))
        self.variables={}

    def refresh(self):
        names=OPTIONS.get(self.app.prompt_model,())
        selected=active(self.app.negative.get('1.0','end-1c'))
        if self.popup and (tuple(self.variables)!=names or self.app.busy):
            self.close()
        for name,value in self.variables.items():
            value.set(name in selected)
        label=(tr('Negative Embeddings · {} von {} aktiv',len(selected.intersection(names)),len(names))+'  ▾'
               if names else tr('Negative Embeddings · Keine vorgesehen'))
        self.button.configure(text=label,state='normal' if names and not self.app.busy else 'disabled')

    def open(self):
        names=OPTIONS.get(self.app.prompt_model,())
        if self.popup or not names or self.app.busy:
            return
        win=self.popup=tk.Toplevel(self.app.win,bg=PANEL_BG,highlightthickness=1,highlightbackground=BORDER)
        win.withdraw()
        win.overrideredirect(True)
        win.transient(self.app.win)
        for name in names:
            var=self.variables[name]=tk.BooleanVar(win)
            item=checkbox(win,name,var,lambda n=name:self.change(n))
            set_control_state(item,'normal')
            item.pack(fill='x',padx=9,pady=4)
        self.refresh()
        win.update_idletasks()
        b=self.button
        x,y=b.winfo_rootx(),b.winfo_rooty()+b.winfo_height()
        if y+win.winfo_reqheight()>b.winfo_screenheight():
            y=b.winfo_rooty()-win.winfo_reqheight()
        win.geometry(f'{b.winfo_width()}x{win.winfo_reqheight()}+{x}+{y}')
        win.bind('<Escape>',self.close)
        win.bind('<ButtonPress>',self.outside)
        win.bind('<FocusOut>',lambda e:win.after_idle(self.check_focus))
        win.deiconify()
        win.lift()
        win.grab_set()
        win.focus_set()

    def check_focus(self):
        if self.popup and self.popup.focus_displayof() is None:
            self.close()

    def outside(self,event):
        w=self.popup
        if w and not (0<=event.x_root-w.winfo_rootx()<w.winfo_width()
                      and 0<=event.y_root-w.winfo_rooty()<w.winfo_height()):
            self.close()

    def close(self,_=None):
        if self.popup:
            win,self.popup=self.popup,None
            self.variables.clear()
            win.grab_release()
            win.destroy()
            self.button.focus_set()

    def change(self,name):
        app=self.app
        text=app.negative.get('1.0','end-1c')
        app.put_text(app.negative,update(app.prompt_model,text,name,self.variables[name].get()))
        app.prompt_tab.set('Negativ')
        app.switch_prompt()
        self.refresh()
