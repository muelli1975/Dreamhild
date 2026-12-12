"""Non-modal prompt editor and series selection for Dreamhild."""
from contextlib import nullcontext
from language import tr
import json
import re
from time import monotonic
from pathlib import Path
from tempfile import NamedTemporaryFile
from queue import Queue, Empty
from threading import Event, Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from dreamhild_workflows import DISTILLED, MODELS

from assistant_backend import split_prefix, complete, prepare_assistant, apply_reply, revision_target, german_prompt, local_gguf
from storage import ROOT, Store, CAT, write_json, Cancelled, available_path, exclusive
from theme import attach_tooltip, APP_BG, SECONDARY_BG, HOVER_BG, GOLD_LIGHT, TEXT, MUTED, attach_text_menu, checkbox


CONSOLE_BG = '#0c0c0c'


class PromptAssistant(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app.win, bg=APP_BG)
        self.app = app
        self.update_checkpoint(app.prompt_model)
        self.session_path = ROOT / 'chats' / 'current.json'
        self.save_timer = None
        self.geometry('820x680')
        self.minsize(480, 420)
        self.transient(app.win)
        self.messages, self.drafts, self.turns = [], [], []
        self.edit_index = None
        self.editor = None
        self.selected = set()
        self.inline = []
        self.draft_controls = {}
        self.live = ''
        self.transfer = None
        self.phase = ''
        self.started_at = 0
        self.cancel = Event()
        self.events = Queue()
        self.working = False
        self.protocol('WM_DELETE_WINDOW', self.close)
        body = ttk.Frame(self, padding=10)
        body.pack(fill='both', expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(1, weight=1)
        options = ttk.Frame(body)
        options.grid(row=0,column=0,sticky='ew',pady=(0,6))
        options.columnconfigure(1,weight=1)
        ttk.Label(options,text=tr('Sprachmodell')).grid(row=0,column=0,sticky='w',padx=(0,5))
        self.model_label = tk.StringVar(self)
        self.model_button=ttk.Menubutton(options,textvariable=self.model_label,
                                         style='Input.TMenubutton')
        self.model_button.grid(row=0,column=1,sticky='ew')
        self.model_menu=tk.Menu(self.model_button,tearoff=False,postcommand=self.build_model_menu,
                                background=SECONDARY_BG,foreground=TEXT,activebackground=HOVER_BG,
                                activeforeground=TEXT)
        self.model_button.configure(menu=self.model_menu)
        self.update_model_label()
        transcript = tk.Frame(body, bg=CONSOLE_BG)
        transcript.grid(row=1, column=0, sticky='nsew')
        transcript.columnconfigure(0, weight=1)
        transcript.rowconfigure(0, weight=1)
        self.chat = self.text(transcript, 0, 8)
        self.chat.configure(bg=CONSOLE_BG, fg=GOLD_LIGHT, padx=12, pady=10,
                            font=('Segoe UI',11), spacing2=2)
        self.chat.tag_configure('speaker', font=('Segoe UI',11,'bold'), foreground=GOLD_LIGHT)
        scroll = ttk.Scrollbar(transcript, orient='vertical', command=self.chat.yview)
        scroll.grid(row=0, column=1, sticky='ns')
        self.chat.configure(yscrollcommand=scroll.set)
        self.chat.configure(state='disabled')
        message_bar = ttk.Frame(body)
        message_bar.grid(row=3,column=0,sticky='ew',pady=(8,3))
        ttk.Label(message_bar,text=tr('Nachricht')).pack(side='left')
        self.include_prompt = tk.BooleanVar(self, value=False)
        self.include_box = checkbox(message_bar, tr('Aktuellen Prompt einbeziehen'), self.include_prompt)
        self.include_box.pack(side='right')
        self.entry = self.text(body, 4, 3)
        for key in ('Return','KP_Enter'):
            self.entry.bind(f'<{key}>', self.submit_message)
            self.entry.bind(f'<Shift-{key}>', self.newline)
            self.entry.bind(f'<Control-{key}>', self.submit_message)
        actions = ttk.Frame(body)
        actions.grid(row=5,column=0,sticky='ew',pady=4)
        self.status = tk.StringVar()
        ttk.Label(actions,textvariable=self.status,foreground=MUTED).pack(side='left')
        self.send_button=ttk.Button(actions,text=tr('Senden'),command=self.send)
        self.send_button.pack(side='right')
        self.cancel_button=ttk.Button(actions,text=tr('Abbrechen'),command=self.cancel.set,state='disabled')
        self.cancel_button.pack(side='right',padx=5)
        footer=ttk.Frame(body)
        self.draft_actions = footer
        footer.grid(row=2,column=0,sticky='ew',pady=(4,0))
        self.select_button = ttk.Button(footer,text=tr('Alle markieren'),command=self.select_all)
        self.select_button.pack(side='left')
        self.generate_button = ttk.Button(footer,text=tr('Auswahl generieren'),command=self.generate)
        self.generate_button.pack(side='right')
        toolbar = ttk.Frame(body)
        toolbar.grid(row=6, column=0, sticky='ew', pady=(3,0))
        ttk.Label(options,text=tr('Gerät')).grid(row=0,column=2,padx=(12,5))
        devices = ('NVIDIA (CUDA)','CPU') if app.has_cuda else ('CPU',)
        self.device_box = ttk.Combobox(options,textvariable=app.assistant_device_label,
                                       values=devices,width=14,state='readonly')
        self.device_box.grid(row=0,column=3)
        attach_tooltip(self.device_box, lambda: tr('CPU ermöglicht paralleles Chatten während der Bildgenerierung.\nCUDA nutzt die Grafikkarte im Wechsel mit der Bildgenerierung.'))
        self.device_box.bind('<<ComboboxSelected>>',lambda _:app.change_assistant_device())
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
        self.entry.edit_modified(False)
        self.entry.bind('<<Modified>>', self.text_changed)
        self.redraw_chat()
        self.chat.bind('<Configure>', self.resize_editor, add='+')
        self.bind('<MouseWheel>', self.scroll_inline, add='+')
        if self.tk.call('tk','windowingsystem') == 'x11':
            for key in ('<Button-4>', '<Button-5>'):
                self.bind(key,self.scroll_inline,add='+')
        self.update_send_label()
        self.entry.focus_set()
        self.timer=self.after(70,self.poll)

    def update_model_label(self):
        if self.app.use_custom_gguf:
            label = Path(self.app.gguf_path).name
        elif self.app.assistant_model == 'gemma':
            label = 'Gemma 4 E4B'
        else:
            label = tr('Qwen3.5-4B · Standard')
        self.model_label.set(label)

    def build_model_menu(self):
        self.model_menu.delete(0,'end')
        self.model_choice=tk.StringVar(self,value=self.app.assistant_model)
        self.model_menu.add_radiobutton(label=tr('Qwen3.5-4B · Standard'),variable=self.model_choice,
                                        value='qwen',command=lambda:self.choose_model('qwen'))
        self.model_menu.add_radiobutton(label='Gemma 4 E4B',variable=self.model_choice,
                                        value='gemma',command=lambda:self.choose_model('gemma'))
        if self.app.gguf_path:
            self.model_menu.add_radiobutton(label=Path(self.app.gguf_path).name,variable=self.model_choice,
                                            value='custom',command=lambda:self.choose_model('custom'))
        self.model_menu.add_separator()
        self.model_menu.add_command(label=tr('GGUF-Datei öffnen …'),command=self.open_gguf)

    def choose_model(self,choice,path=None):
        if choice == 'custom':
            try:
                path=local_gguf(path or self.app.custom_gguf_path())
            except (OSError,ValueError) as exc:
                messagebox.showerror(tr('Sprachmodell'),str(exc),parent=self)
                return
        if not self.app.set_assistant_model(choice,path):
            self.status.set(tr('Sprachmodellwechsel nach der laufenden Antwort möglich.'))

    def open_gguf(self):
        current=self.app.custom_gguf_path()
        file=filedialog.askopenfilename(parent=self,title=tr('GGUF-Datei öffnen …'),
                                        initialdir=current.parent if current and current.parent.is_dir() else ROOT,
                                        filetypes=[('GGUF','*.gguf'),(tr('Alle Dateien'),'*')])
        if file:
            self.choose_model('custom',Path(file))

    def submit_message(self,_):
        if self.entry.get('1.0','end-1c').strip():
            self.send()
        return 'break'

    def newline(self,_):
        self.entry.insert('insert','\n')
        return 'break'

    def text(self,parent,row,height,column=0):
        widget=tk.Text(parent,height=height,width=1,wrap='word',undo=True,bg=SECONDARY_BG,fg=TEXT,
                       insertbackground=TEXT,selectbackground=HOVER_BG,relief='flat',padx=7,pady=5,
                       font=('Segoe UI',10))
        widget.grid(row=row,column=column,sticky='nsew')
        attach_text_menu(widget)
        return widget

    def scroll_inline(self, event):
        # The Text class already scrolls text and editors. Embedded controls
        # are separate Tk windows and do not inherit that wheel binding.
        widget = event.widget
        if widget is self.editor or not str(widget).startswith(str(self.chat) + '.'):
            return
        if event.num in (4, 5):
            self.chat.event_generate(f'<Button-{event.num}>', state=event.state)
        else:
            self.chat.event_generate('<MouseWheel>', delta=event.delta, state=event.state)
        return 'break'

    def redraw_chat(self, focus_draft=None):
        self.commit_edit()
        top = self.chat.index('@0,0')
        line = self.chat.dlineinfo(top)
        self.editor = None
        for widget in self.inline:
            widget.destroy()
        self.inline.clear()
        self.draft_controls.clear()
        self.chat.configure(state='normal')
        self.chat.delete('1.0','end')
        # Locate the last reply that introduced each active numbered draft. This
        # also reconstructs inline controls from conversations saved by 0.5.2.
        locations = {}
        for index,(title,_) in enumerate(self.drafts):
            marker = f'{index+1}. {title}\n'
            for t in range(len(self.turns)-1,-1,-1):
                turn = self.turns[t]
                if turn['speaker'] == 'Prompt-Assistent':
                    match = re.search('^'+re.escape(marker),turn['body'],re.M)
                    if match:
                        end = re.search(r'\n\n\d+\. [^\n]+\n', turn['body'][match.end():])
                        limit = match.end()+end.start() if end else len(turn['body'])
                        locations[t,match.start()] = (index,limit)
                        break
        drawn = set()
        for t,turn in enumerate(self.turns):
            self.chat.insert('end', tr(turn['speaker'])+'\n','speaker')
            start = 0
            for (_,pos),(index,limit) in sorted((k,v) for k,v in locations.items() if k[0]==t):
                self.chat.insert('end',turn['body'][start:pos])
                self.inline_draft(index)
                drawn.add(index)
                start=limit
            self.chat.insert('end',turn['body'][start:]+'\n\n')
        for index in range(len(self.drafts)):
            if index not in drawn:
                self.inline_draft(index)
                self.chat.insert('end','\n\n')
        self.chat.mark_set('live_start','end-1c')
        self.chat.mark_gravity('live_start','left')
        self.chat.configure(state='disabled')
        live, self.live = self.live, ''
        self.draw_live(live)
        self.selection_changed()
        if focus_draft is not None:
            self.chat.see(f'draft_{focus_draft}')
            if self.editor is not None:
                self.editor.focus_set()
        else:
            self.chat.yview(top)
            if line and line[1] < 0:
                self.chat.yview_scroll(-line[1], 'pixels')

    def inline_draft(self,index):
        title,prompt = self.drafts[index]
        row = tk.Frame(self.chat,bg=CONSOLE_BG)
        value = tk.BooleanVar(row, index in self.selected)
        def select():
            if value.get():
                self.selected.add(index)
            else:
                self.selected.discard(index)
            self.selection_changed()
        toggle = checkbox(row, f'{index+1}. {title}', value, select)
        toggle.configure(bg_color=CONSOLE_BG,text_color=GOLD_LIGHT)
        toggle.pack(side='left')
        editing = self.edit_index == index
        ttk.Button(row,text=tr('Fertig' if editing else 'Bearbeiten'),
                   command=lambda:self.edit_draft(None if editing else index),
                   style='Input.TButton').pack(side='left',padx=(8,0))
        use = ttk.Button(row, text=tr('Prompt übernehmen'), style='Input.TButton',
                         command=lambda: self.accept(index))
        use.pack(side='left', padx=(5,0))
        self.draft_controls[index] = (value, use)
        self.chat.mark_set(f'draft_{index}','end-1c')
        self.chat.mark_gravity(f'draft_{index}','left')
        self.chat.window_create('end',window=row)
        self.inline.append(row)
        self.chat.insert('end','\n')
        if editing:
            self.editor = tk.Text(self.chat, height=4,width=28,wrap='word',undo=True,
                                  font=('Segoe UI',11),bg=SECONDARY_BG,fg=GOLD_LIGHT,
                                  insertbackground=GOLD_LIGHT,selectbackground=HOVER_BG,
                                  highlightthickness=1,highlightbackground=GOLD_LIGHT,relief='flat')
            self.editor.insert('1.0',prompt)
            self.editor.edit_modified(False)
            self.editor.bind('<<Modified>>',self.text_changed)
            self.editor.bind('<Control-Return>',lambda _:self.edit_draft(None) or 'break')
            attach_text_menu(self.editor)
            self.chat.window_create('end',window=self.editor)
            self.inline.append(self.editor)
            self.resize_editor()
        else:
            self.chat.insert('end',prompt)

    def resize_editor(self,_=None):
        if self.editor is not None:
            from tkinter import font
            unit = font.Font(self,font=self.editor.cget('font')).measure('0')
            self.editor.configure(width=max(20,(self.chat.winfo_width()-52)//max(1,unit)))

    def draw_live(self,text):
        previous = self.live
        if text == previous:
            return
        follow = self.chat.yview()[1] >= 1.0
        self.live = text
        self.chat.configure(state='normal')
        if previous and text.startswith(previous):
            self.chat.insert('end', text[len(previous):])
        else:
            self.chat.delete('live_start','end-1c')
            if text:
                self.chat.insert('end',tr('Prompt-Assistent')+'\n','speaker')
                self.chat.insert('end',text)
        self.chat.configure(state='disabled')
        if follow:
            self.chat.see('end')

    def update_checkpoint(self, key):
        self.model_key = key
        self.title(tr('Prompt-Assistent · ') + MODELS[key])

    def update_language(self):
        self.update_checkpoint(self.model_key)
        self.include_box.configure(text=tr('Aktuellen Prompt einbeziehen'))
        self.update_model_label()
        self.update_send_label()
        self.redraw_chat()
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
            # An empty session prevents "New chat" from reviving a legacy chat.
            write_json(self.session_path, dict(turns=self.turns, messages=self.messages,
                                               drafts=self.drafts, entry=entry))
        except OSError as exc:
            self.status.set(tr('Chat konnte nicht gespeichert werden: {}', exc))

    def restore_session(self):
        paths = [self.session_path]
        if not self.session_path.exists():
            legacy = [self.session_path.with_name(key + '.json') for key in MODELS]
            paths = sorted((p for p in legacy if p.is_file()),
                           key=lambda p: p.stat().st_mtime_ns, reverse=True)
        for path in paths:
            try:
                state = json.loads(path.read_text(encoding='utf-8'))
                turns = [(row['speaker'],row['body']) for row in state['turns']]
                messages = state['messages']
                drafts = [tuple(row) for row in state['drafts']]
                entry = state['entry']
                if (not isinstance(entry,str) or not all(isinstance(s,str) and isinstance(b,str) for s,b in turns)
                        or not all(isinstance(t,str) and isinstance(p,str) for t,p in drafts)
                        or not isinstance(messages, list)
                        or not all(row['role'] in ('user','assistant') and isinstance(row['content'],str) for row in messages)):
                    raise ValueError(tr('Ungültiger Chatverlauf'))
            except (OSError, ValueError, TypeError, KeyError) as exc:
                self.status.set(tr('Chat konnte nicht geladen werden: {}', exc))
                continue
            self.messages, self.drafts = messages, drafts
            for speaker, body in turns:
                self.record_turn(speaker, body)
            self.entry.insert('1.0',entry)
            if drafts:
                self.selected = {0}
            self.status.set(tr('{} Entwürfe', len(drafts)) if drafts else '')
            if path != self.session_path:
                self.save_session()
            return

    @staticmethod
    def draft_text(rows):
        return '\n\n'.join(f'{row["index"]}. {row["title"]}\n{row["prompt"]}' for row in rows)

    def transcript(self):
        return '\n\n'.join(f'{tr(turn["speaker"])}\n{turn["body"]}' for turn in self.turns)

    def record_turn(self, speaker, body):
        self.turns.append(dict(speaker=speaker, body=body))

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
                tr('Neuer Chat'), tr('Den gemeinsamen Chat und alle aktuellen Entwürfe verwerfen?'), parent=self):
            return
        self.include_prompt.set(False)
        self.turns.clear()
        self.messages.clear()
        self.drafts.clear()
        self.edit_index = None
        self.chat.configure(state='normal')
        self.chat.delete('1.0','end')
        self.chat.configure(state='disabled')
        self.entry.delete('1.0','end')
        self.selected.clear()
        self.redraw_chat()
        self.status.set('')
        self.save_session()

    def commit_edit(self):
        if self.edit_index is not None and self.editor is not None:
            i=self.edit_index
            self.drafts[i]=(self.drafts[i][0],self.editor.get('1.0','end-1c').strip())

    def edit_draft(self,index):
        self.commit_edit()
        self.editor = None
        self.edit_index = index
        self.redraw_chat(index)
        self.save_session()

    def selection_changed(self):
        self.model_button.configure(state='disabled' if self.working else 'normal')
        self.device_box.configure(state='disabled' if self.working else 'readonly')
        if self.drafts:
            self.draft_actions.grid()
        else:
            self.draft_actions.grid_remove()
        self.select_button.configure(text=tr('Auswahl aufheben' if self.drafts and len(self.selected)==len(self.drafts) else 'Alle markieren'))
        for _, button in self.draft_controls.values():
            button.configure(state='disabled' if self.working else 'normal')
        self.generate_button.configure(state='normal' if self.selected and not self.working else 'disabled')

    def select_all(self):
        all_selected = len(self.selected) == len(self.drafts)
        self.set_selection(set() if all_selected else set(range(len(self.drafts))))

    def set_selection(self, indices):
        self.selected = indices
        for index, (value, _) in self.draft_controls.items():
            value.set(index in indices)
        self.selection_changed()

    def accept(self, index):
        if self.working:
            return
        self.set_selection({index})
        self.use_drafts(False)

    def generate(self):
        self.use_drafts(True)

    def use_drafts(self, generate):
        self.commit_edit()
        if self.working:return
        indices = sorted(self.selected)
        selected = [self.drafts[i][1] for i in indices]
        if not selected or not all(selected) or (not generate and len(selected)!=1):return
        if any(german_prompt(text) for text in selected):
            self.start_worker([],None,(generate,indices,selected))
            return
        self.apply_prompts(generate,selected)

    def apply_prompts(self,generate,prompts):
        if not generate:
            self.app.put_text(self.app.prompt,prompts[0])
            self.app.prompt_tab.set('Positiv')
            self.app.switch_prompt()
        elif self.app.busy:
            self.status.set(tr('Bildauftrag läuft.'))
        else:
            self.app.submit(False,prompts=prompts)

    def send(self):
        if self.working:return
        self.commit_edit()
        instruction = self.entry.get('1.0','end-1c').strip()
        improve = not instruction
        positive = self.app.prompt.get('1.0','end-1c')
        prefix, subject = split_prefix(positive)
        if improve:
            if not subject:
                self.status.set(tr('Positivprompt oder Nachricht eingeben.'))
                return
            instruction = tr('Den aktuellen Positivprompt ausarbeiten.')
        include = improve or self.include_prompt.get()
        negative = self.app.negative.get('1.0','end-1c') if include and self.model_key not in DISTILLED else ''
        context = dict(checkpoint=MODELS[self.model_key], positive=positive if include else prefix,
                       negative=negative, instruction=instruction, improve_current=improve)
        try:
            target=revision_target(instruction,self.drafts) if self.drafts else None
        except ValueError as exc:
            self.status.set(str(exc))
            return
        if self.selected:
            context['selected_draft_indices'] = [i+1 for i in sorted(self.selected)]
        numbered=[{'index':i,'title':title,'prompt':prompt}
                  for i,(title,prompt) in enumerate(self.drafts,1)]
        context['drafts']=[numbered[target-1]] if target else numbered
        message={'role':'user','content':json.dumps(context,ensure_ascii=False)}
        messages=[*self.messages,message]
        self.pending_message=message
        self.pending_drafts=list(self.drafts)
        if self.start_worker(messages,target):
            self.entry.delete('1.0','end')
            self.record_turn('Anfrage',instruction)
            self.redraw_chat()
            self.chat.see('end')
            self.save_session()

    def start_worker(self,messages,target,transfer=None):
        device = 'cuda' if self.app.assistant_device=='NVIDIA (CUDA)' else 'cpu'
        key = self.app.assistant_bundle()
        custom = self.app.custom_gguf_path() if self.app.use_custom_gguf else None
        if custom is not None:
            try:
                custom=local_gguf(custom)
            except (OSError,ValueError) as exc:
                self.status.set(str(exc))
                return False
        missing=sum(spec['size'] for spec in CAT[key] if not available_path(spec))
        if missing and not messagebox.askyesno(tr('Prompt-Assistent'),tr('Fehlende Dateien für {} herunterladen (bis zu {:.2f} GB)?',self.app.assistant_device,missing/1e9),parent=self):
            return
        self.transfer = transfer
        model_key = self.model_key
        self.request_checkpoint = model_key
        self.started_at = monotonic()
        self.phase = tr('Vorbereitung …')
        self.cancel.clear()
        self.working=True
        self.new_button.configure(state='disabled')
        self.send_button.configure(state='disabled')
        self.cancel_button.configure(state='normal')
        self.selection_changed()
        def work():
            def status(text):self.events.put(('status',text))
            try:
                exe, standard = prepare_assistant(Store(status,self.cancel), key)
                model = custom or standard
                gpu = self.app.gpu_for_inference(image=False, event=self.cancel, status=status) if device=='cuda' else nullcontext()
                with exclusive('prompt-assistant-inference', self.cancel), gpu:
                    result=complete(exe,model,messages,self.cancel,status,edit_index=target,
                                    model_key=model_key,runtime=self.app.assistant_runtime,device=device,
                                    preview=lambda text:self.events.put(('preview',text)),
                                    translations=transfer[2] if transfer else None)
                self.events.put(('reply',result))
            except Cancelled:self.events.put(('error',tr('Abgebrochen')))
            except Exception as exc:self.events.put(('error',str(exc)))
        Thread(target=work,daemon=False).start()
        return True

    def poll(self):
        try:
            while True:
                kind,value=self.events.get_nowait()
                if kind=='status':
                    self.phase=value
                    continue
                if kind=='preview':
                    if value:
                        self.phase=tr('Antwort wird erstellt …')
                        self.draw_live(value)
                    continue
                follow_end = self.chat.yview()[1] >= 1.0
                self.draw_live('')
                self.cancel_button.configure(state='disabled')
                self.new_button.configure(state='normal')
                self.send_button.configure(state='normal')
                self.working=False
                self.selection_changed()
                transfer,self.transfer = self.transfer,None
                if kind=='error':
                    self.status.set(value)
                    continue
                self.commit_edit()
                if transfer:
                    if self.request_checkpoint != self.model_key:
                        self.status.set(tr('Bildmodell gewechselt. Bitte die Auswahl erneut bestätigen.'))
                        continue
                    generate,indices,original=transfer
                    if original != [self.drafts[i][1] for i in indices]:
                        self.status.set(tr('Entwurf inzwischen bearbeitet. Anfrage erneut senden.'))
                        continue
                    for i,prompt in zip(indices,value,strict=True):
                        self.drafts[i]=(self.drafts[i][0],prompt)
                    self.editor=None
                    self.edit_index=None
                    self.redraw_chat()
                    self.save_session()
                    self.status.set(tr('{} Entwürfe',len(self.drafts)))
                    self.apply_prompts(generate,value)
                    continue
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
                    self.editor=None
                    self.selected={0} if drafts else set()
                self.redraw_chat()
                if follow_end:
                    self.chat.see('end')
                if value['drafts']:
                    duration = monotonic() - self.started_at
                    count = len(value['drafts'])
                    self.status.set(tr('1 Entwurf · {:.1f} s', duration) if count == 1 else tr('{} Entwürfe · {:.1f} s', count, duration))
                else:
                    self.status.set('')
                self.save_session()
        except Empty:pass
        if self.working:
            self.status.set(f'{self.phase} · {int(monotonic()-self.started_at)} s')
        elif self.state()=='withdrawn':
            self.release_if_idle()
        self.timer=self.after(70,self.poll)

    def close(self):
        self.save_session()
        self.withdraw()
        self.release_if_idle()

    def release_if_idle(self):
        if self.app.assistant_runtime.process is not None and not self.working and self.state()=='withdrawn':
            self.app.assistant_runtime.stop()

    def shutdown(self):
        self.save_session()
        self.cancel.set()
        self.after_cancel(self.timer)
        self.destroy()
