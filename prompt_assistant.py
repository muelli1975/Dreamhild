"""Non-modal prompt editor and series selection for Dreamhild."""
import json
from queue import Queue, Empty
from threading import Event, Thread
import tkinter as tk
from tkinter import messagebox, ttk

from assistant_backend import complete, install_server, apply_reply, revision_target
from storage import Store, CAT, Cancelled, available_path
from theme import APP_BG, SECONDARY_BG, HOVER_BG, GOLD_LIGHT, TEXT, MUTED, attach_text_menu


class PromptAssistant(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app.win, bg=APP_BG)
        self.app = app
        self.model = app.model.get()
        self.title('Prompt-Assistent · '+self.model)
        self.geometry('740x620')
        self.minsize(480, 420)
        self.transient(app.win)
        self.messages, self.drafts = [], []
        self.edit_index = None
        self.cancel = Event()
        self.events = Queue()
        self.working = False
        self.protocol('WM_DELETE_WINDOW', self.close)
        body = ttk.Frame(self, padding=10)
        body.pack(fill='both', expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        body.rowconfigure(2, weight=1)
        body.rowconfigure(4, weight=1)
        self.chat = self.text(body, 0, 5)
        self.chat.configure(state='disabled')
        ttk.Label(body,text='Nachricht oder Gedicht').grid(row=1,column=0,sticky='w',pady=(6,2))
        self.entry = self.text(body, 2, 4)
        self.entry.bind('<Control-Return>',lambda _:self.send() or 'break')
        actions = ttk.Frame(body)
        actions.grid(row=3,column=0,sticky='ew',pady=4)
        self.status = tk.StringVar()
        ttk.Label(actions,textvariable=self.status,foreground=MUTED).pack(side='left')
        self.send_button=ttk.Button(actions,text='Senden',command=self.send)
        self.send_button.pack(side='right')
        self.cancel_button=ttk.Button(actions,text='Abbrechen',command=self.cancel.set,state='disabled')
        self.cancel_button.pack(side='right',padx=5)
        panel=ttk.Frame(body)
        panel.grid(row=4,column=0,sticky='nsew')
        panel.columnconfigure(1,weight=1)
        panel.rowconfigure(0,weight=1)
        self.list=tk.Listbox(panel,selectmode='extended',exportselection=False,width=24,height=4,
                             bg=SECONDARY_BG,fg=TEXT,selectbackground=HOVER_BG,selectforeground=GOLD_LIGHT)
        self.list.grid(row=0,column=0,sticky='nsw',padx=(0,5))
        self.list.bind('<<ListboxSelect>>',self.select)
        self.editor=self.text(panel,0,4,column=1)
        self.editor.configure(state='disabled')
        footer=ttk.Frame(body)
        footer.grid(row=5,column=0,sticky='ew',pady=(6,0))
        ttk.Button(footer,text='Alle markieren',command=self.select_all).pack(side='left')
        ttk.Button(footer,text='Auswahl generieren',command=self.generate).pack(side='right')
        ttk.Button(footer,text='Übernehmen',command=self.accept).pack(side='right',padx=5)
        self.entry.focus_set()
        self.timer=self.after(70,self.poll)

    def text(self,parent,row,height,column=0):
        widget=tk.Text(parent,height=height,width=1,wrap='word',undo=True,bg=SECONDARY_BG,fg=TEXT,
                       insertbackground=TEXT,selectbackground=HOVER_BG,relief='flat',padx=7,pady=5,
                       font=('Segoe UI',10))
        widget.grid(row=row,column=column,sticky='nsew')
        attach_text_menu(widget)
        return widget

    def append_chat(self,name,text):
        self.chat.configure(state='normal')
        self.chat.insert('end',name+'\n'+text+'\n\n')
        self.chat.see('end')
        self.chat.configure(state='disabled')

    def commit_edit(self):
        if self.edit_index is not None:
            i=self.edit_index
            self.drafts[i]=(self.drafts[i][0],self.editor.get('1.0','end-1c').strip())

    def select(self,_=None):
        self.commit_edit()
        indices=self.list.curselection()
        self.edit_index=indices[0] if len(indices)==1 else None
        self.editor.configure(state='normal')
        self.editor.delete('1.0','end')
        if self.edit_index is not None:
            self.editor.insert('1.0',self.drafts[self.edit_index][1])
        else:self.editor.configure(state='disabled')

    def select_all(self):
        self.list.select_set(0,'end')
        self.select()

    def model_matches(self):
        if self.app.model.get()==self.model:return True
        self.status.set('Im Hauptfenster das zugehörige Bildmodell wählen.')
        return False

    def accept(self):
        self.commit_edit()
        if self.model_matches() and self.edit_index is not None:
            self.app.put_text(self.app.prompt,self.drafts[self.edit_index][1])
            self.app.prompt_tab.set('Positiv')
            self.app.switch_prompt()

    def generate(self):
        self.commit_edit()
        selected=[self.drafts[i][1] for i in self.list.curselection()]
        if not selected or not self.model_matches():return
        if self.app.busy:
            self.status.set('Bildauftrag läuft.')
        elif all(selected):
            self.app.submit(False,prompts=selected)

    def send(self):
        if self.working or not self.model_matches():return
        self.commit_edit()
        instruction=self.entry.get('1.0','end-1c').strip() or 'Den aktuellen Positivprompt ausarbeiten.'
        folder,overrides=self.app.folder,dict(self.app.overrides)
        missing=any(not available_path(spec,folder,overrides) for spec in CAT['assistant'])
        if missing and not messagebox.askyesno('Prompt-Assistent','Qwen3.5-4B und die CPU-Laufzeit herunterladen (2,72 GB)?',parent=self):
            return
        context=dict(checkpoint=self.model,positive=self.app.prompt.get('1.0','end-1c'),
                     negative=self.app.negative.get('1.0','end-1c'),drafts=self.drafts,instruction=instruction)
        try:
            target=revision_target(instruction,self.drafts) if self.drafts else None
        except ValueError as exc:
            self.status.set(str(exc))
            return
        numbered=[{'index':i,'title':title,'prompt':prompt}
                  for i,(title,prompt) in enumerate(self.drafts,1)]
        context['drafts']=[numbered[target-1]] if target else numbered
        message={'role':'user','content':json.dumps(context,ensure_ascii=False)}
        messages=[*self.messages,message]
        self.pending_message=message
        self.pending_drafts=list(self.drafts)
        self.entry.delete('1.0','end')
        self.append_chat('Anfrage',instruction)
        self.cancel.clear()
        self.working=True
        self.send_button.configure(state='disabled')
        self.cancel_button.configure(state='normal')
        def work():
            def status(text):self.events.put(('status',text))
            try:
                model,archive=Store(status,self.cancel).ensure('assistant',folder,overrides)
                exe=install_server(archive,self.cancel)
                result=complete(exe,model,messages,self.cancel,status,edit_index=target)
                self.events.put(('reply',result))
            except Cancelled:self.events.put(('error','Abgebrochen'))
            except Exception as exc:self.events.put(('error',str(exc)))
        Thread(target=work,daemon=False).start()

    def poll(self):
        try:
            while True:
                kind,value=self.events.get_nowait()
                if kind=='status':
                    self.status.set(value)
                    continue
                self.cancel_button.configure(state='disabled')
                self.send_button.configure(state='normal')
                self.working=False
                if kind=='error':
                    self.status.set(value)
                    continue
                self.commit_edit()
                try:
                    drafts=apply_reply(self.drafts,value)
                    if self.drafts != self.pending_drafts and value['action']!='answer':
                        raise ValueError('Entwurf inzwischen bearbeitet. Anfrage erneut senden.')
                except (KeyError,ValueError,TypeError) as exc:
                    self.status.set(str(exc))
                    continue
                # Preserve the source text and conversation. Current drafts travel with each new request.
                self.messages.extend([{'role':'user','content':json.loads(self.pending_message['content'])['instruction']},
                                      {'role':'assistant','content':value['message']}])
                self.append_chat('Prompt-Assistent',value['message'])
                if value['action']!='answer':
                    self.edit_index=None
                    self.drafts=drafts
                    self.list.delete(0,'end')
                    for i,(title,_) in enumerate(drafts,1):self.list.insert('end',f'{i}. {title}')
                    self.list.selection_set(0)
                    self.select()
                self.status.set(f'{len(drafts)} Entwürfe')
        except Empty:pass
        self.timer=self.after(70,self.poll)

    def close(self):
        self.cancel.set()
        self.after_cancel(self.timer)
        self.destroy()
