"""Optional negative embeddings. The editable prompt is the source of truth."""
import ui_standard as ui
import re
import tkinter as tk
from tkinter import ttk

from language import tr
from model_hints import ModelHints
from prompting import NEGATIVE
from theme import BORDER, PANEL_BG, checkbox, set_control_state

PAIR = ('BadDream', 'UnrealisticDream')
ALTERNATIVES = {'cyber':'CyberRealistic_Negative_New', 'pony':'CyberRealistic_Negative_PONY',
                'cyberxl':'sdxl_cyberrealistic_simpleneg'}
OPTIONS = {'dream':PAIR, 'rev':('EasyNegative',),
           **{key:(name,) for key,name in ALTERNATIVES.items()}}
NAMES = tuple(dict.fromkeys(name for names in OPTIONS.values() for name in names))
LABELS = {ALTERNATIVES['cyberxl']: 'CyberRealistic Negative SDXL v2.0'}
TOKEN = re.compile(r'(?<![\w:])embedding:('+'|'.join(NAMES)+r')(?:\.(?:pt|safetensors))?(?![\w.-])')


def picker_hint(key):
    if key not in OPTIONS:
        return tr('Für dieses Modell ist in Dreamhild kein negatives Embedding vorgesehen.')
    return tr('Negative Embeddings können unerwünschte Bildmerkmale abschwächen. Sie können auch Stil und Bildaufbau verändern. Die Häkchen ändern den Negativprompt.')


def embedding_hint(name):
    if name == 'BadDream':
        return tr('Soll unter anderem Unschärfe und zusätzliche Gliedmaßen reduzieren. Kann auch den Zeichenstil beeinflussen.')
    if name == 'UnrealisticDream':
        return tr('Für realistischere Bilder. Kann Zeichnungen und Nahaufnahmen abschwächen. Mit BadDream oder eigenem Negativtext kombinieren. Startgewicht 1,2.')
    if name == 'EasyNegative':
        return tr('Option für stilisierte Bilder mit ReV Animated. Ergänzt den Negativprompt und kann den Zeichenstil verändern.')
    if name in ALTERNATIVES.values():
        return tr('Für realistischere Bilder. Ersetzt die unveränderte Negativvorgabe des Modells. Eigene Zusätze bleiben erhalten.')
    return ''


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
    LEAVE_DELAY_MS = 180

    def __init__(self,parent,app):
        self.app=app
        self.popup=None
        self.leave_job=None
        self.button=ttk.Button(parent,style='Input.TButton',command=self.open)
        self.button.grid(row=1,column=0,sticky='ew',pady=(ui.GAP_LABEL, 0))
        self.hint=ModelHints(self.button,lambda:app.prompt_model,lambda:app.language,picker_hint)
        self.button.bind('<Enter>',self.cancel_leave,add='+')
        self.button.bind('<Leave>',self.schedule_leave,add='+')
        # A nonmodal picker must not consume the first click into an editor.
        app.win.bind('<ButtonPress-1>',self.outside,add='+')
        app.win.bind('<FocusOut>',self.focus_out,add='+')
        app.win.bind('<Configure>',self.owner_configured,add='+')
        self.item_hints={}
        self.variables={}

    def refresh(self):
        names=OPTIONS.get(self.app.prompt_model,())
        if self.hint.key is not None and self.hint.key != self.app.prompt_model:
            self.hint.hide()
        selected=active(self.app.negative.get('1.0','end-1c'))
        if self.popup and tuple(self.variables)!=names:
            self.close()
        for name,value in self.variables.items():
            value.set(name in selected)
        label=(tr('Negative Embeddings · {} von {} aktiv',len(selected.intersection(names)),len(names))+'  ▾'
               if names else tr('Negative Embeddings · Keine vorgesehen'))
        self.button.configure(text=label,state='normal' if names else 'disabled')

    def open(self):
        names=OPTIONS.get(self.app.prompt_model,())
        if self.popup:
            self.close(return_focus=True)
            return
        if not names:
            return
        self.hint.hide()
        # A floating child of the main window, not a second native window.
        # Closing a separate Windows popup can deactivate its owner even
        # without an explicit grab; an in-window overlay cannot do that.
        win=self.popup=tk.Frame(self.app.win,bg=PANEL_BG,highlightthickness=1,highlightbackground=BORDER)
        for name in names:
            var=self.variables[name]=tk.BooleanVar(win)
            row=tk.Frame(win,bg=PANEL_BG)
            row.pack(fill='x',padx=ui.GAP_CONTROL,pady=ui.HALF_CONTROL)
            item=checkbox(row,LABELS.get(name,name),var,lambda n=name:self.change(n))
            set_control_state(item,'normal')
            item.pack(fill='x')
            self.item_hints[name]=ModelHints(row,lambda n=name:n,lambda:self.app.language,embedding_hint)
        self.refresh()
        win.update_idletasks()
        b=self.button
        owner=self.app.win
        x=b.winfo_rootx()-owner.winfo_rootx()
        y=b.winfo_rooty()-owner.winfo_rooty()+b.winfo_height()
        height=win.winfo_reqheight()
        if y+height>owner.winfo_height():
            y=max(0,y-b.winfo_height()-height)
        win.place(x=x,y=y,width=b.winfo_width(),height=height)
        # Frame bindings alone do not see all descendant crossings.
        def watch(widget):
            widget.bind('<Enter>',self.cancel_leave,add='+')
            widget.bind('<Leave>',self.schedule_leave,add='+')
            for child in widget.winfo_children():
                watch(child)
        watch(win)
        win.lift()

    @staticmethod
    def contains(widget,x,y):
        return (0<=x-widget.winfo_rootx()<widget.winfo_width()
                and 0<=y-widget.winfo_rooty()<widget.winfo_height())

    def in_picker(self,x,y):
        return self.popup is not None and (self.contains(self.popup,x,y)
                                           or self.contains(self.button,x,y))

    def schedule_leave(self,_=None):
        if self.popup:
            self.cancel_leave()
            self.leave_job=self.app.win.after(self.LEAVE_DELAY_MS,self.dismiss_if_outside)

    def cancel_leave(self,_=None):
        if self.leave_job is not None:
            self.app.win.after_cancel(self.leave_job)
            self.leave_job=None

    def dismiss_if_outside(self):
        self.leave_job=None
        if self.popup and not self.in_picker(*self.popup.winfo_pointerxy()):
            self.close()

    def focus_out(self,_=None):
        if self.popup is not None:
            self.app.win.after_idle(self.check_focus,self.popup)

    def check_focus(self,win):
        if self.popup is not win:
            return
        focused=self.app.win.focus_get()
        if focused is None or focused.winfo_toplevel() is not self.app.win:
            self.close()

    def owner_configured(self,event):
        if self.popup and event.widget is self.app.win:
            self.close()

    def outside(self,event):
        if self.popup and not self.in_picker(event.x_root,event.y_root):
            self.close()

    def close(self,*,return_focus=False):
        if self.popup:
            self.cancel_leave()
            win,self.popup=self.popup,None
            for hint in self.item_hints.values():
                hint.hide()
            self.item_hints.clear()
            self.variables.clear()
            win.destroy()
            if return_focus:
                self.button.focus_set()

    def change(self,name):
        app=self.app
        self.item_hints[name].hide()
        text=app.negative.get('1.0','end-1c')
        app.put_text(app.negative,update(app.prompt_model,text,name,self.variables[name].get()))
        self.refresh()
