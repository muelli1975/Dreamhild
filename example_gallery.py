"""Display the selected prompts locally, one column per example."""
import tkinter as tk
from tkinter import ttk

from language import tr
from theme import BORDER, MUTED, GOLD_LIGHT, HOVER_BG, TEXT, SECONDARY_BG


def show_examples(parent, items, apply):
    frame=ttk.Frame(parent)
    frame.pack(fill='both',expand=True)
    frame.rowconfigure(2,weight=1)
    for column,item in enumerate(items):
        frame.columnconfigure(column,weight=1,uniform='examples')
        prompt_column(frame,column,item,apply)


def prompt_column(frame, column, item, apply):
    ttk.Label(frame,text=tr('Beispiel {}',column+1),foreground=GOLD_LIGHT,
              font=('Segoe UI',10,'bold')).grid(row=0,column=column,padx=4,pady=(0,4),sticky='w')
    note = ('Nach Bild formuliert' if item.get('derived') else
            'Ohne externes Embedding' if item.get('adapted') else
            'Ohne Zusatzmodelle' if item.get('extras') else '')
    if note:
        ttk.Label(frame,text=tr(note),foreground=MUTED).grid(row=1,column=column,padx=4,sticky='w')
    pane=ttk.Frame(frame)
    pane.grid(row=2,column=column,sticky='nsew',padx=4,pady=6)
    field=tk.Text(pane,wrap='word',width=1,height=4,font=('Segoe UI',10),bg=SECONDARY_BG,
                  fg=TEXT,selectbackground=HOVER_BG,selectforeground=TEXT,relief='flat',
                  bd=0,highlightthickness=1,highlightbackground=BORDER,highlightcolor=GOLD_LIGHT,
                  padx=7,pady=6)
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
