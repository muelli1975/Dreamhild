"""Non-modal prompt editor and series selection for Dreamhild."""
from language import tr
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from queue import Queue, Empty
from threading import Event, Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from dreamhild_workflows import MODELS

from assistant_backend import complete, install_server, apply_reply, revision_target
from storage import ROOT, Store, CAT, write_json, Cancelled, available_path, exclusive
from theme import APP_BG, SECONDARY_BG, HOVER_BG, GOLD_LIGHT, TEXT, MUTED, attach_text_menu


CONSOLE_BG = '#0c0c0c'
AMBER = '#c19c00'
AMBER_LIGHT = '#e8c15a'


class PromptAssistant(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app.win, bg=APP_BG)
        self.app = app
        self.model = app.model.get()
        self.model_key = next(key for key, label in MODELS.items() if label == self.model)
        self.session_path = ROOT / 'chats' / (self.model_key + '.json')
        self.save_timer = None
        self.title(tr('Prompt-Assistent · ')+self.model)
        self.geometry('820x680')
        self.minsize(480, 420)
        self.transient(app.win)
        self.messages, self.drafts, self.turns = [], [], []
        self.edit_index = None
        self.cancel = Event()
        self.events = Queue()
        self.working = False
        self.protocol('WM_DELETE_WINDOW', self.close)
        body = ttk.Frame(self, padding=10)
        body.pack(fill='both', expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=4)
        body.rowconfigure(2, weight=1)
        body.rowconfigure(4, weight=2)
        transcript = tk.Frame(body, bg=CONSOLE_BG)
        transcript.grid(row=0, column=0, sticky='nsew')
        transcript.columnconfigure(0, weight=1)
        transcript.rowconfigure(0, weight=1)
        self.chat = self.text(transcript, 0, 8)
        self.chat.configure(bg=CONSOLE_BG, fg=AMBER, padx=12, pady=10,
                            font=('Consolas',11), spacing2=1)
        self.chat.tag_configure('speaker', font=('Consolas',11,'bold'), foreground=AMBER_LIGHT)
        scroll = ttk.Scrollbar(transcript, orient='vertical', command=self.chat.yview)
        scroll.grid(row=0, column=1, sticky='ns')
        self.chat.configure(yscrollcommand=scroll.set)
        self.chat.configure(state='disabled')
        ttk.Label(body,text=tr('Nachricht')).grid(row=1,column=0,sticky='w',pady=(6,2))
        self.entry = self.text(body, 2, 4)
        self.entry.bind('<Control-Return>',lambda _:self.send() or 'break')
        actions = ttk.Frame(body)
        actions.grid(row=3,column=0,sticky='ew',pady=4)
        self.status = tk.StringVar()
        ttk.Label(actions,textvariable=self.status,foreground=MUTED).pack(side='left')
        self.send_button=ttk.Button(actions,text=tr('Senden'),command=self.send)
        self.send_button.pack(side='right')
        self.cancel_button=ttk.Button(actions,text=tr('Abbrechen'),command=self.cancel.set,state='disabled')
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
        ttk.Button(footer,text=tr('Alle markieren'),command=self.select_all).pack(side='left')
        ttk.Button(footer,text=tr('Auswahl generieren'),command=self.generate).pack(side='right')
        self.accept_button = ttk.Button(footer,text=tr('Prompt übernehmen'),command=self.accept,state='disabled')
        self.accept_button.pack(side='right',padx=5)
        toolbar = ttk.Frame(body)
        toolbar.grid(row=6, column=0, sticky='ew', pady=(3,0))
        self.new_button = ttk.Button(toolbar, text=tr('Neuer Chat'), command=self.new_chat)
        self.new_button.pack(side='left')
        save_button = ttk.Menubutton(toolbar, text=tr('Text speichern …'))
        save_button.pack(side='right')
        self.save_menu = tk.Menu(save_button, tearoff=False, postcommand=self.build_save_menu,
                                 background=SECONDARY_BG, foreground=TEXT, activebackground=HOVER_BG,
                                 activeforeground=TEXT)
        self.answer_menu = tk.Menu(self.save_menu, tearoff=False, background=SECONDARY_BG,
                                   foreground=TEXT, activebackground=HOVER_BG, activeforeground=TEXT)
        save_button.configure(menu=self.save_menu)
        self.restore_session()
        for field in (self.entry, self.editor):
            field.edit_modified(False)
            field.bind('<<Modified>>', self.text_changed)
        self.update_send_label()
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
        self.chat.insert('end',tr(name)+'\n','speaker')
        self.chat.insert('end',text+'\n\n')
        self.chat.see('end')
        self.chat.configure(state='disabled')

    def update_language(self):
        self.title(tr('Prompt-Assistent · ') + self.model)
        self.update_send_label()
        self.chat.configure(state='normal')
        self.chat.delete('1.0', 'end')
        self.chat.configure(state='disabled')
        for turn in self.turns:
            self.append_chat(turn['speaker'], turn['body'])
        if not self.working:
            self.status.set(tr('{} Entwürfe', len(self.drafts)) if self.drafts else '')

    def update_send_label(self):
        self.send_button.configure(text=tr('Senden') if self.entry.get('1.0','end-1c').strip() else tr('Prompt verbessern'))

    def text_changed(self, event):
        if not event.widget.edit_modified():
            return
        event.widget.edit_modified(False)
        self.update_send_label()
        if self.save_timer is not None:
            self.after_cancel(self.save_timer)
        self.save_timer = self.after(500, self.save_session)

    def save_session(self):
        if self.save_timer is not None:
            self.after_cancel(self.save_timer)
            self.save_timer = None
        self.commit_edit()
        entry = self.entry.get('1.0','end-1c')
        try:
            if self.turns or self.drafts or entry:
                write_json(self.session_path, dict(turns=self.turns, messages=self.messages,
                                                   drafts=self.drafts, entry=entry))
            else:
                self.session_path.unlink(missing_ok=True)
        except OSError as exc:
            self.status.set(tr('Chat konnte nicht gespeichert werden: {}', exc))

    def restore_session(self):
        try:
            state = json.loads(self.session_path.read_text(encoding='utf-8'))
            turns = [(row['speaker'],row['body']) for row in state['turns']]
            messages = state['messages']
            drafts = [tuple(row) for row in state['drafts']]
            entry = state['entry']
            if (not isinstance(entry,str) or not all(isinstance(s,str) and isinstance(b,str) for s,b in turns)
                    or not all(isinstance(t,str) and isinstance(p,str) for t,p in drafts)
                    or not all(row['role'] in ('user','assistant') and isinstance(row['content'],str) for row in messages)):
                raise ValueError(tr('Ungültiger Chatverlauf'))
        except FileNotFoundError:
            return
        except (OSError, ValueError, TypeError, KeyError) as exc:
            self.status.set(tr('Chat konnte nicht geladen werden: {}', exc))
            return
        self.messages, self.drafts = messages, drafts
        for speaker, body in turns:
            self.record_turn(speaker, body)
        self.entry.insert('1.0',entry)
        for i,(title,_) in enumerate(drafts,1):
            self.list.insert('end',f'{i}. {title}')
        if drafts:
            self.list.selection_set(0)
            self.select()
            self.status.set(tr('{} Entwürfe', len(drafts)))

    @staticmethod
    def draft_text(rows):
        return '\n\n'.join(f'{row["index"]}. {row["title"]}\n{row["prompt"]}' for row in rows)

    def transcript(self):
        return '\n\n'.join(f'{tr(turn["speaker"])}\n{turn["body"]}' for turn in self.turns)

    def record_turn(self, speaker, body):
        self.turns.append(dict(speaker=speaker, body=body))
        self.append_chat(speaker, body)

    def build_save_menu(self):
        self.commit_edit()
        self.save_menu.delete(0, 'end')
        self.answer_menu.delete(0, 'end')
        self.save_menu.add_command(label=tr('Gesamten Chat …'), state='normal' if self.turns else 'disabled',
                                   command=lambda: self.export_text('Chat', self.transcript()))
        answers = [turn['body'] for turn in self.turns if turn['speaker'] == 'Prompt-Assistent']
        for number, body in enumerate(answers, 1):
            self.answer_menu.add_command(label=f'{number}. {body.splitlines()[0][:48]}' if body else str(number),
                                         command=lambda n=number, b=body: self.export_text(f'Reply-{n}', b))
        self.save_menu.add_cascade(label=tr('Einzelne Antwort'), menu=self.answer_menu,
                                   state='normal' if answers else 'disabled')
        rows = [dict(index=i,title=t,prompt=p) for i,(t,p) in enumerate(self.drafts,1)]
        self.save_menu.add_command(label=tr('Aktuelle Entwürfe …'), state='normal' if rows else 'disabled',
                                   command=lambda: self.export_text('Drafts', self.draft_text(rows)))

    def export_text(self, name, text):
        filename = filedialog.asksaveasfilename(parent=self, title=tr('Text speichern'),
                       initialfile=f'Dreamhild-{name}.txt', defaultextension='.txt',
                       filetypes=[(tr('Textdatei'),'*.txt'),(tr('Alle Dateien'),'*.*')])
        if not filename:
            return
        path = Path(filename)
        temp = None
        try:
            with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as output:
                temp = Path(output.name)
                output.write(text.rstrip('\n') + '\n')
            temp.replace(path)
        except OSError as exc:
            messagebox.showerror(tr('Text speichern'), str(exc), parent=self)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)

    def new_chat(self):
        if self.working:
            return
        if (self.turns or self.drafts or self.entry.get('1.0','end-1c')) and not messagebox.askyesno(
                tr('Neuer Chat'), tr('Den bisherigen Chat und die Entwürfe dieses Bildmodells verwerfen?'), parent=self):
            return
        self.turns.clear()
        self.messages.clear()
        self.drafts.clear()
        self.edit_index = None
        self.chat.configure(state='normal')
        self.chat.delete('1.0','end')
        self.chat.configure(state='disabled')
        self.entry.delete('1.0','end')
        self.list.delete(0,'end')
        self.select()
        self.status.set('')
        self.save_session()

    def commit_edit(self):
        if self.edit_index is not None:
            i=self.edit_index
            self.drafts[i]=(self.drafts[i][0],self.editor.get('1.0','end-1c').strip())

    def select(self,_=None):
        self.commit_edit()
        indices=self.list.curselection()
        self.edit_index=indices[0] if len(indices)==1 else None
        self.accept_button.configure(state='normal' if self.edit_index is not None else 'disabled')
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
        self.status.set(tr('Im Hauptfenster das zugehörige Bildmodell wählen.'))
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
            self.status.set(tr('Bildauftrag läuft.'))
        elif all(selected):
            self.app.submit(False,prompts=selected)

    def send(self):
        if self.working or not self.model_matches():return
        self.commit_edit()
        instruction = self.entry.get('1.0','end-1c').strip()
        if not instruction:
            if not self.app.prompt.get('1.0','end-1c').strip():
                self.status.set(tr('Positivprompt oder Nachricht eingeben.'))
                return
            instruction = tr('Den aktuellen Positivprompt ausarbeiten.')
        folder,overrides=self.app.folder,dict(self.app.overrides)
        missing=any(not available_path(spec,folder,overrides) for spec in CAT['assistant'])
        if missing and not messagebox.askyesno(tr('Prompt-Assistent'),tr('Qwen3.5-4B und die CPU-Laufzeit herunterladen (2,72 GB)?'),parent=self):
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
        self.record_turn('Anfrage',instruction)
        self.save_session()
        self.cancel.clear()
        self.working=True
        self.new_button.configure(state='disabled')
        self.send_button.configure(state='disabled')
        self.cancel_button.configure(state='normal')
        def work():
            def status(text):self.events.put(('status',text))
            try:
                model,archive=Store(status,self.cancel).ensure('assistant',folder,overrides)
                exe=install_server(archive,self.cancel)
                with exclusive('prompt-assistant-inference', self.cancel):
                    result=complete(exe,model,messages,self.cancel,status,edit_index=target,model_key=self.model_key)
                self.events.put(('reply',result))
            except Cancelled:self.events.put(('error',tr('Abgebrochen')))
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
                self.new_button.configure(state='normal')
                self.send_button.configure(state='normal')
                self.working=False
                if kind=='error':
                    self.status.set(value)
                    continue
                self.commit_edit()
                try:
                    drafts=apply_reply(self.drafts,value)
                    if self.drafts != self.pending_drafts and value['action']!='answer':
                        raise ValueError(tr('Entwurf inzwischen bearbeitet. Anfrage erneut senden.'))
                except (KeyError,ValueError,TypeError) as exc:
                    self.status.set(str(exc))
                    continue
                body = '\n\n'.join(part for part in (value['message'], self.draft_text(value['drafts'])) if part)
                self.messages.extend([{'role':'user','content':json.loads(self.pending_message['content'])['instruction']},
                                      {'role':'assistant','content':body}])
                self.record_turn('Prompt-Assistent',body)
                if value['action']!='answer':
                    self.edit_index=None
                    self.drafts=drafts
                    self.list.delete(0,'end')
                    for i,(title,_) in enumerate(drafts,1):self.list.insert('end',f'{i}. {title}')
                    self.list.selection_set(0)
                    self.select()
                self.status.set(tr('{} Entwürfe', len(drafts)))
                self.save_session()
        except Empty:pass
        self.timer=self.after(70,self.poll)

    def close(self):
        self.save_session()
        self.withdraw()

    def shutdown(self):
        self.save_session()
        self.cancel.set()
        self.after_cancel(self.timer)
        self.destroy()
