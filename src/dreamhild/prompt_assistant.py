"""Non-modal prompt editor and series selection for Dreamhild."""
from dialog_buttons import DialogButton
import download_view
from preload_models import inspect_files
from contextlib import nullcontext
from typing import NamedTuple
from language import tr
import json
from time import monotonic
from pathlib import Path
from tempfile import NamedTemporaryFile
from queue import Queue, Empty
from threading import Event, Thread
import tkinter as tk
from titlebar import set_program_icon, bind_dialog_caption
import ui_standard as ui
from windows_dpi import pixels
from tkinter import filedialog, ttk
import app_dialogs as messagebox

from dreamhild_workflows import DISTILLED, MODELS

from assistant_backend import complete, prepare_assistant, normalize_reply, revision_target, german_prompt, local_gguf
from storage import ROOT, Store, CAT, write_json, Cancelled, exclusive
from selection_menu import SelectionMenu
from theme import (APP_BG, DIALOG_PADDING, PANEL_BG, SECONDARY_BG, HOVER_BG, GOLD_LIGHT, TEXT,
                   BORDER, MUTED, attach_text_menu, attach_tooltip, checkbox, prompt_editor)


CONSOLE_BG = '#0c0c0c'

# Keep the role identifiers in chat/session.json independent of the displayed names.
USER_ROLE = 'Anfrage'
ASSISTANT_ROLE = 'Prompt-Assistent'


def read_system_prompt(path):
    try:
        text = path.read_text(encoding='utf-8-sig').strip()
    except UnicodeDecodeError as exc:
        raise ValueError(tr('Bitte eine UTF-8-Textdatei für den Systemprompt wählen.')) from exc
    if not text or '\x00' in text:
        raise ValueError(tr('Die Datei enthält keinen lesbaren Systemprompt.'))
    return text


def draft_count(count):
    if not count:
        return ''
    return tr('1 Entwurf') if count == 1 else tr('{} Entwürfe', count)


def speaker_label(role):
    if role == USER_ROLE:
        return tr(USER_ROLE)
    if role == ASSISTANT_ROLE:
        return 'Dreamhild'
    return role


class EditorTranslation(NamedTuple):
    original: str


def text_scrollbar(field, *, command=None):
    """Place the scrollbar flush against the field for short and long text."""
    bar = ttk.Scrollbar(field.master, orient='vertical', command=command or field.yview)
    bar.grid(row=0, column=1, sticky='ns')
    field.configure(yscrollcommand=bar.set)
    return bar


def field_focus(event):
    """Route a click without moving focus in response to generated text."""
    widget = event.widget
    window = widget.winfo_toplevel()
    if isinstance(widget, tk.Text):
        widget.focus_set()
    elif isinstance(widget, (ttk.Button, ttk.Checkbutton, ttk.Menubutton, ttk.Combobox)):
        if widget.instate(('!disabled',)):
            widget.focus_set()
    elif isinstance(window.focus_get(), tk.Text) and isinstance(widget, (tk.Frame, ttk.Frame, tk.Label, ttk.Label)):
        window.focus_set()


class PromptAssistant(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app.win, bg=APP_BG)
        self.withdraw()
        set_program_icon(self)
        self.app = app
        self.update_checkpoint(app.prompt_model)
        self.session_path = ROOT / 'chat/session.json'
        self.save_timer = None
        px = pixels(self)
        self.geometry(f'{px(820)}x{px(680)}')
        self.minsize(px(480), px(420))
        self.initial_size = ui.fit_window(self, px(820), px(680), (px(480), px(420))) or (px(820), px(680))
        bind_dialog_caption(self)
        self.bind('<Escape>', lambda event: self.close())
        self.transient(app.win)
        self.messages, self.drafts, self.turns = [], [], []
        # Transcript indices never change. The current series and the last
        # reply can refer to different subsets after a single-draft revision.
        self.active = []
        self.latest = []
        self.request_ids = []
        self.request_target = None
        self.edit_index = None
        self.editor = None
        self.selected = set()
        self.inline = []
        self.draft_controls = {}
        self.live = ''
        self.follow_reply = False
        self.transfer = None
        self.phase = ''
        self.started_at = 0
        self.cancel = Event()
        self.events = Queue()
        self.working = False
        self.protocol('WM_DELETE_WINDOW', self.close)
        body = ttk.Frame(self, padding=DIALOG_PADDING)
        body.pack(fill='both', expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(1, weight=1)
        options = ttk.Frame(body)
        options.grid(row=0,column=0,sticky='ew',pady=(0, ui.GAP_LABEL))
        options.columnconfigure(1,weight=1)
        ttk.Label(options,text=tr('Sprachmodell')).grid(row=0,column=0,sticky='w',padx=(0, ui.GAP_CONTROL))
        self.model_label = tk.StringVar(self)
        self.model_button=ttk.Menubutton(options,textvariable=self.model_label,
                                         style='Input.TMenubutton')
        self.model_button.grid(row=0,column=1,sticky='ew')
        self.model_menu=tk.Menu(self.model_button,tearoff=False,postcommand=self.build_model_menu,
                                background=SECONDARY_BG,foreground=TEXT,activebackground=HOVER_BG,
                                activeforeground=TEXT)
        self.model_button.configure(menu=self.model_menu)
        self.update_model_label()
        ttk.Label(options, text=tr('Systemprompt')).grid(row=1, column=0, sticky='w', padx=(0, ui.GAP_CONTROL), pady=(ui.GAP_LABEL, 0))
        self.system_label = tk.StringVar(self)
        self.system_button = ttk.Menubutton(options, textvariable=self.system_label, style='Input.TMenubutton')
        self.system_button.grid(row=1, column=1, columnspan=3, sticky='ew', pady=(ui.GAP_LABEL, 0))
        self.system_choice = tk.BooleanVar(self, value=self.app.use_system_prompt)
        self.system_menu = SelectionMenu(self.system_button, self.system_choice, tearoff=False, postcommand=self.build_system_menu,
                                   background=SECONDARY_BG, foreground=TEXT, activebackground=HOVER_BG,
                                   activeforeground=TEXT)
        self.system_button.configure(menu=self.system_menu)
        self.update_system_label()
        attach_tooltip(self.system_button, lambda: self.app.system_prompt_path if self.app.use_system_prompt else '')
        transcript = tk.Frame(body, bg=CONSOLE_BG)
        transcript.grid(row=1, column=0, sticky='nsew')
        transcript.columnconfigure(0, weight=1)
        transcript.rowconfigure(0, weight=1)
        self.chat = tk.Text(transcript, height=3, width=1, wrap='word', bg=CONSOLE_BG, fg=GOLD_LIGHT,
                            insertbackground=TEXT, selectbackground=HOVER_BG, relief='flat', cursor='arrow',
                            highlightthickness=1, highlightbackground=BORDER, highlightcolor=GOLD_LIGHT,
                            padx=12, pady=10, font=('Segoe UI',11), spacing2=2)
        self.chat.grid(row=0, column=0, sticky='nsew')
        attach_text_menu(self.chat)
        self.chat.tag_configure('speaker', font=('Segoe UI',11,'bold'), foreground=GOLD_LIGHT)
        self.chat_scroll = text_scrollbar(self.chat, command=self.scroll_chat)
        self.chat.configure(state='disabled')
        message_bar = ttk.Frame(body)
        message_bar.grid(row=3,column=0,sticky='ew',pady=(ui.GAP_LABEL, ui.GAP_LABEL))
        self.message_label = tk.Label(message_bar, text=tr('Nachricht'), bg=PANEL_BG, fg=TEXT,
                                      font=('Segoe UI',10,'bold'), anchor='w')
        self.message_label.pack(side='left')
        self.include_prompt = tk.BooleanVar(self, value=False)
        self.include_box = checkbox(message_bar, tr('Aktuellen Prompt einbeziehen'), self.include_prompt)
        self.include_box.pack(side='right')
        panel = ttk.Frame(body)
        panel.grid(row=4,column=0,sticky='ew')
        panel.columnconfigure(0,weight=1)
        panel.rowconfigure(0,weight=1)
        self.entry = prompt_editor(panel, height=5, width=1)
        self.bind('<Button-1>', field_focus, add='+')
        self.entry_scroll = text_scrollbar(self.entry)
        # Reuse the text widget's normal newline handling, including selection and undo.
        newline = self.entry.bind_class('Text', '<Return>')
        for key in ('Return','KP_Enter'):
            self.entry.bind(f'<{key}>', self.submit_message)
            self.entry.bind(f'<Shift-{key}>', newline + '\nbreak')
            self.entry.bind(f'<Control-{key}>', lambda _: 'break')
        actions = ttk.Frame(body)
        actions.grid(row=5,column=0,sticky='ew',pady=ui.HALF_CONTROL)
        self.status = tk.StringVar()
        status_label = ttk.Label(actions,textvariable=self.status,foreground=MUTED,width=1,anchor='w')
        self.send_button=DialogButton(actions,text=tr('Senden'),command=self.send)
        self.send_button.pack(side='right')
        self.cancel_button=DialogButton(actions,text=tr('Abbrechen'),command=self.cancel.set,state='disabled')
        self.cancel_button.pack(side='right',padx=ui.GAP_CONTROL)
        status_label.pack(side='left',fill='x',expand=True)
        footer=ttk.Frame(body)
        self.draft_actions = footer
        footer.grid(row=2,column=0,sticky='ew',pady=(ui.GAP_LABEL, 0))
        self.select_button = DialogButton(footer,text=tr('Neue markieren'),style='Input.TButton',width=-1,
                                        command=lambda:self.set_selection(set(self.latest)))
        self.clear_button = DialogButton(footer,text=tr('Auswahl aufheben'),style='Input.TButton',width=-1,
                                       command=lambda:self.set_selection(set()))
        self.generate_button = DialogButton(footer,style='Input.TButton',width=-1,command=self.generate)
        footer.columnconfigure(2,weight=1)
        self.select_button.grid(row=0,column=0,sticky='w',padx=(0, ui.GAP_LABEL))
        self.clear_button.grid(row=0,column=1,sticky='w')
        self.generate_button.grid(row=0,column=2,sticky='e')
        footer.bind('<Configure>', self.layout_actions)
        toolbar = ttk.Frame(body)
        toolbar.grid(row=6, column=0, sticky='ew', pady=(ui.GAP_LABEL, 0))
        ttk.Label(options,text=tr('Gerät')).grid(row=0,column=2,padx=(ui.INSET, ui.GAP_CONTROL))
        devices = ('NVIDIA (CUDA)','CPU') if app.has_cuda else ('CPU',)
        self.device_box = ttk.Combobox(options,textvariable=app.assistant_device_label,
                                       values=devices,width=14,state='readonly')
        self.device_box.grid(row=0,column=3)
        attach_tooltip(self.device_box, lambda: tr('CPU ermöglicht paralleles Chatten während der Bildgenerierung.\nWenn beide dieselbe NVIDIA-Grafikkarte nutzen, wechseln sich Chat und Bildgenerierung ab.\nBei knappem Grafikspeicher kann die CPU einen Teil des Modells übernehmen.'))
        self.device_box.bind('<<ComboboxSelected>>',lambda _:app.change_assistant_device())
        self.new_button = DialogButton(toolbar, text=tr('Neuer Chat'), command=self.new_chat)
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
        self.chat.bind('<Configure>', self.resize_drafts, add='+')
        for key in ('<KeyRelease>', '<ButtonRelease-1>'):
            self.chat.bind(key, self.sync_follow, add='+')
        self.bind('<MouseWheel>', self.scroll_inline, add='+')
        if self.tk.call('tk','windowingsystem') == 'x11':
            for key in ('<Button-4>', '<Button-5>'):
                self.bind(key,self.scroll_inline,add='+')
        self.bind('<Map>', lambda event: self.entry.focus_set() if event.widget is self else None, add='+')
        self.update_send_state()
        self.timer=self.after(70,self.poll)

    def layout_actions(self, event=None):
        width = self.draft_actions.winfo_width()
        required = sum(b.winfo_reqwidth() for b in (self.select_button,self.clear_button,self.generate_button)) + 8
        compact = width < required
        row = int(compact)
        if self.generate_button.grid_info()['row'] != row:
            self.generate_button.grid_configure(row=row,column=0 if compact else 2,
                                                columnspan=3 if compact else 1,pady=(4*row,0))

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
        self.model_menu.add_radiobutton(selectcolor=GOLD_LIGHT, label=tr('Qwen3.5-4B · Standard'),variable=self.model_choice,
                                        value='qwen',command=lambda:self.choose_model('qwen'))
        self.model_menu.add_radiobutton(selectcolor=GOLD_LIGHT, label='Gemma 4 E4B',variable=self.model_choice,
                                        value='gemma',command=lambda:self.choose_model('gemma'))
        if self.app.gguf_path:
            self.model_menu.add_radiobutton(selectcolor=GOLD_LIGHT, label=Path(self.app.gguf_path).name,variable=self.model_choice,
                                            value='custom',command=lambda:self.choose_model('custom'))
        self.model_menu.add_separator()
        if self.app.gguf_path:
            self.model_menu.add_command(label=tr('Eigene GGUF aus der Liste entfernen'),
                                        command=self.app.forget_custom_gguf)
        self.model_menu.add_command(label=tr('GGUF-Datei öffnen …'),command=self.open_gguf)

    def update_system_label(self):
        path = self.app.system_prompt_file()
        self.system_label.set(path.name if self.app.use_system_prompt else tr('Dreamhild-Standard'))

    def build_system_menu(self):
        menu = self.system_menu
        menu.clear_entries()
        path = self.app.system_prompt_file()
        self.system_choice.set(self.app.use_system_prompt)
        menu.add_choice(tr('Dreamhild-Standard'), False,
                        lambda: self.choose_system_prompt(path, False), menu=menu)
        if path:
            menu.add_choice(path.name, True, lambda: self.choose_system_prompt(path, True), menu=menu)
        menu.update_marks()
        menu.add_separator()
        if path:
            menu.add_command(label=tr('Eigenen Systemprompt aus der Liste entfernen'),
                             command=lambda: self.choose_system_prompt(None, False))
        menu.add_command(label=tr('Systemprompt-Datei öffnen …'), command=self.open_system_prompt)

    def choose_system_prompt(self, path, active):
        if active:
            try:
                read_system_prompt(path)
            except (OSError, ValueError) as exc:
                messagebox.showerror(tr('Systemprompt'), str(exc), parent=self)
                return
        self.app.set_system_prompt(path, active)
        self.update_system_label()

    def open_system_prompt(self):
        current = self.app.system_prompt_file()
        file = filedialog.askopenfilename(parent=self, title=tr('Systemprompt-Datei öffnen …'),
                                          initialdir=current.parent if current and current.parent.is_dir() else ROOT,
                                          filetypes=[(tr('Textdateien'), '*.txt')])
        if file:
            self.choose_system_prompt(Path(file).resolve(), True)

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

    def sync_follow(self, _event=None):
        # Only user navigation should pause following. Wrapping or showing the
        # draft controls can move the bottom even when the user hasn't scrolled.
        self.follow_reply = self.chat.yview()[1] >= 1.0

    def scroll_chat(self, *args):
        self.chat.yview(*args)
        self.sync_follow()

    def scroll_inline(self, event):
        # The Text class already scrolls text and editors. Embedded controls
        # are separate Tk windows and do not inherit that wheel binding.
        widget = event.widget
        if widget is self.chat:
            self.sync_follow()  # The Text wheel binding runs before this one.
            return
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
        for turn in self.turns:
            self.chat.insert('end', speaker_label(turn['speaker'])+'\n','speaker')
            if 'items' in turn:
                if turn['intro']:
                    self.chat.insert('end',turn['intro']+'\n\n')
                for number,index in turn['items']:
                    self.inline_draft(index, number)
                    self.chat.insert('end','\n\n')
            else:
                self.chat.insert('end',turn['body']+'\n\n')
        self.resize_drafts()
        self.chat.mark_set('live_start','end-1c')
        self.chat.mark_gravity('live_start','left')
        self.chat.configure(state='disabled')
        live, self.live = self.live, ''
        self.draw_live(live)
        self.selection_changed()
        if focus_draft is not None:
            self.follow_reply = False
            self.chat.see(f'draft_{focus_draft}')
            if self.editor is not None:
                self.editor.focus_set()
        elif self.follow_reply:
            self.chat.yview('end')
        else:
            self.chat.yview(top)
            if line and line[1] < 0:
                self.chat.yview_scroll(-line[1], 'pixels')

    def inline_draft(self,index,number):
        title,prompt = self.drafts[index]
        # Embedded widgets otherwise inherit the transcript's text cursor.
        row = tk.Frame(self.chat,bg=CONSOLE_BG,cursor=self.tk.call('ttk::cursor','standard'))
        value = tk.BooleanVar(row, index in self.selected)
        def select():
            if value.get():
                self.selected.add(index)
            else:
                self.selected.discard(index)
            self.selection_changed()
            self.save_session()
        toggle = checkbox(row, f'{number}. {title}', value, select)
        toggle.configure(bg_color=CONSOLE_BG,text_color=GOLD_LIGHT)
        toggle.pack(side='left')
        editing = self.edit_index == index
        DialogButton(row,text=tr('Fertig' if editing else 'Bearbeiten'),
                   command=lambda:self.edit_draft(None if editing else index),
                   style='Input.TButton').pack(side='left',padx=(ui.GAP_CONTROL, 0))
        use = DialogButton(row, text=tr('Prompt übernehmen'), style='Input.TButton',
                         command=lambda: self.accept(index))
        use.pack(side='left', padx=(ui.GAP_CONTROL, 0))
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
                                  highlightthickness=1,highlightbackground=BORDER,highlightcolor=GOLD_LIGHT,relief='flat')
            self.editor.insert('1.0',prompt)
            self.editor.edit_modified(False)
            self.editor.bind('<<Modified>>',self.text_changed)
            self.editor.bind('<Control-Return>',lambda _:self.edit_draft(None) or 'break')
            attach_text_menu(self.editor)
            self.editor.bind('<Tab>', 'tk::TabToWindow [tk_focusNext %W]\nbreak')
            self.editor.bind('<Shift-Tab>', 'tk::TabToWindow [tk_focusPrev %W]\nbreak')
            self.editor.bind('<ISO_Left_Tab>', 'tk::TabToWindow [tk_focusPrev %W]\nbreak')
            self.chat.window_create('end',window=self.editor)
            self.inline.append(self.editor)
        else:
            self.chat.insert('end',prompt)

    def resize_drafts(self, _event=None):
        width = self.chat.winfo_width()
        if width <= 1:
            return
        for _,use in self.draft_controls.values():
            toggle,edit,_ = use.master.winfo_children()
            caption = next(child for child in toggle.winfo_children() if isinstance(child,tk.Label))
            available = width - edit.winfo_reqwidth() - use.winfo_reqwidth() - 88
            caption.configure(wraplength=max(70,available),justify='left')
        if self.editor is not None:
            from tkinter import font
            unit = font.Font(self,font=self.editor.cget('font')).measure('0')
            self.editor.configure(width=max(20,(self.chat.winfo_width()-52)//max(1,unit)))

        if _event is not None and self.follow_reply:
            self.chat.yview('end')

    def draw_live(self,text):
        previous = self.live
        if text == previous:
            return
        self.live = text
        self.chat.configure(state='normal')
        if previous and text.startswith(previous):
            self.chat.insert('end', text[len(previous):])
        else:
            self.chat.delete('live_start','end-1c')
            if text:
                self.chat.insert('end',speaker_label(ASSISTANT_ROLE)+'\n','speaker')
                self.chat.insert('end',text)
        self.chat.configure(state='disabled')
        if self.follow_reply:
            self.chat.yview('end')

    def update_checkpoint(self, key):
        self.model_key = key
        self.title(tr('Prompt-Assistenz') + ' · ' + MODELS[key])

    def update_language(self):
        self.update_checkpoint(self.model_key)
        self.include_box.configure(text=tr('Aktuellen Prompt einbeziehen'))
        self.update_model_label()
        self.update_system_label()
        self.update_send_state()
        self.redraw_chat()
        if not self.working:
            self.status.set(draft_count(len(self.drafts)))

    def update_send_state(self):
        ready=not self.working and self.entry.get('1.0','end-1c').strip()
        self.send_button.configure(text=tr('Senden'),state='normal' if ready else 'disabled')

    def text_changed(self, event):
        if not event.widget.edit_modified():
            return
        event.widget.edit_modified(False)
        self.update_send_state()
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
            write_json(self.session_path, dict(turns=self.turns, messages=self.messages,
                                               drafts=self.drafts, active=self.active,
                                               selected=sorted(self.selected), entry=entry))
        except OSError as exc:
            self.status.set(tr('Chat konnte nicht gespeichert werden: {}', exc))

    def restore_session(self):
        if not self.session_path.is_file():
            return
        try:
            state = json.loads(self.session_path.read_text(encoding='utf-8'))
            turns = state['turns']
            messages = state['messages']
            drafts = [tuple(row) for row in state['drafts']]
            entry = state['entry']
            active = state.get('active', list(range(len(drafts))))
            if (not isinstance(entry,str) or not isinstance(turns,list)
                    or not all(isinstance(t['speaker'],str) and isinstance(t['body'],str) for t in turns)
                    or not all(isinstance(t,str) and isinstance(p,str) for t,p in drafts)
                    or not isinstance(messages, list)
                    or not all(row['role'] in ('user','assistant') and isinstance(row['content'],str) for row in messages)):
                raise ValueError(tr('Ungültiger Chatverlauf'))
            if drafts and 'active' not in state:
                self.link_saved_drafts(turns, drafts)
            latest = []
            seen = set()
            for turn in turns:
                if 'items' in turn:
                    if not isinstance(turn['intro'],str):
                        raise ValueError(tr('Ungültiger Chatverlauf'))
                    latest = []
                    for number,index in turn['items']:
                        if type(number) is not int or number<1 or type(index) is not int or index in seen:
                            raise ValueError(tr('Ungültiger Chatverlauf'))
                        seen.add(index)
                        latest.append(index)
                    if 'series' in turn and (not isinstance(turn['series'],list)
                            or not all(type(i) is int and i in seen for i in turn['series'])):
                        raise ValueError(tr('Ungültiger Chatverlauf'))
            selected = state.get('selected',latest[:1])
            if (seen != set(range(len(drafts))) or not isinstance(active,list)
                    or not isinstance(selected,list) or not all(type(i) is int and i in seen for i in active+selected)):
                raise ValueError(tr('Ungültiger Chatverlauf'))
        except (OSError, ValueError, TypeError, KeyError) as exc:
            self.status.set(tr('Chat konnte nicht geladen werden: {}', exc))
            return
        self.messages, self.drafts, self.turns = messages, drafts, turns
        self.active, self.latest, self.selected = active, latest, set(selected)
        self.entry.insert('1.0',entry)
        self.status.set(draft_count(len(drafts)))

    @staticmethod
    def link_saved_drafts(turns, drafts):
        # Only attach known drafts to their original headings, never infer
        # new prompts from arbitrary numbered paragraphs in a conversation.
        for index,(title,_) in enumerate(drafts):
            marker = f'{index+1}. {title}\n'
            for turn in reversed(turns):
                if turn['speaker']==ASSISTANT_ROLE and marker in turn['body']:
                    turn.setdefault('intro',turn['body'].split(marker,1)[0].rstrip())
                    turn.setdefault('items',[]).append([index+1,index])
                    break
            else:
                turns.append(dict(speaker=ASSISTANT_ROLE,body=marker+drafts[index][1],
                                  intro='',items=[[index+1,index]]))

    @staticmethod
    def draft_text(rows):
        return '\n\n'.join(f'{row["index"]}. {row["title"]}\n{row["prompt"]}' for row in rows)

    def transcript(self):
        return '\n\n'.join(f'{speaker_label(turn["speaker"])}\n{turn["body"]}' for turn in self.turns)

    def record_turn(self, speaker, body):
        self.turns.append(dict(speaker=speaker, body=body))

    def build_save_menu(self):
        self.commit_edit()
        self.save_menu.delete(0, 'end')
        self.answer_menu.delete(0, 'end')
        self.save_menu.add_command(label=tr('Gesamten Chat …'), state='normal' if self.turns else 'disabled',
                                   command=lambda: self.export_text('Chat', self.transcript()))
        answers = [turn['body'] for turn in self.turns if turn['speaker'] == ASSISTANT_ROLE]
        for number, body in enumerate(answers, 1):
            self.answer_menu.add_command(label=f'{number}. {body.splitlines()[0][:48]}' if body else str(number),
                                         command=lambda n=number, b=body: self.export_text(f'Reply-{n}', b))
        self.save_menu.add_cascade(label=tr('Einzelne Antwort'), menu=self.answer_menu,
                                   state='normal' if answers else 'disabled')
        rows = [dict(index=i,title=self.drafts[k][0],prompt=self.drafts[k][1])
                for i,k in enumerate(self.active,1)]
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
                tr('Neuer Chat'), tr('Den gemeinsamen Chat und alle aktuellen Entwürfe verwerfen?'), parent=self, language=self.app.language, action=('Neuen Chat beginnen', 'Start new chat')):
            return
        self.include_prompt.set(False)
        self.follow_reply = False
        self.turns.clear()
        self.messages.clear()
        self.drafts.clear()
        self.active.clear()
        self.latest.clear()
        self.request_ids.clear()
        self.request_target = None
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
        self.select_button.configure(state='normal' if self.latest else 'disabled')
        self.clear_button.configure(state='normal' if self.selected else 'disabled')
        for _, button in self.draft_controls.values():
            button.configure(state='disabled' if self.working else 'normal')
        self.update_generate_button()
        self.layout_actions()

    def update_generate_button(self):
        self.generate_button.configure(text=tr('Auswahl generieren ({})',len(self.selected)),
                                       state='normal' if self.selected and not self.working and not self.app.busy else 'disabled')

    def set_selection(self, indices):
        self.selected = indices
        for index, (value, _) in self.draft_controls.items():
            value.set(index in indices)
        self.selection_changed()
        self.save_session()

    def accept(self, index):
        if self.working:
            return
        self.set_selection({index})
        self.use_drafts(False)

    def generate(self):
        self.use_drafts(True)

    def use_drafts(self, generate):
        self.commit_edit()
        if self.working or (generate and self.app.busy):return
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

    def translate_editor(self, original):
        if self.working or not original.strip():
            return
        self.start_worker([], None, EditorTranslation(original))

    def worker_status(self, transfer):
        if isinstance(transfer, EditorTranslation) and not self.app.busy:
            return self.app.status
        return self.status

    def finish_editor_translation(self, original, value):
        # Do not let a late response overwrite newer user input or a cancellation.
        if self.cancel.is_set():
            return tr('Abgebrochen')
        if self.app.prompt.get('1.0','end-1c') != original:
            return tr('Prompt inzwischen bearbeitet. Übersetzung erneut anfordern.')
        if not (isinstance(value, list) and len(value) == 1 and
                isinstance(value[0], str) and value[0].strip()):
            return tr('Übersetzung unvollständig. Bitte erneut versuchen.')
        self.apply_prompts(False, value)
        return tr('Prompt übersetzt.')

    def send(self, *, improve=False):
        if self.working:return
        self.commit_edit()
        instruction = self.entry.get('1.0','end-1c').strip()
        if improve:
            instruction = tr('Prompt verbessern')
        if not instruction:return
        include = improve or self.include_prompt.get()
        positive = self.app.prompt.get('1.0','end-1c') if include else ''
        negative = self.app.negative.get('1.0','end-1c') if include and self.model_key not in DISTILLED else ''
        context = dict(checkpoint=MODELS[self.model_key], positive=positive,
                       negative=negative, instruction=instruction)
        # Include the current series and only explicitly selected older drafts.
        # The model uses local numbers, never offsets into the chat archive.
        ids = [] if improve else self.active
        if improve:
            context['improve'] = True
        elif not self.selected.issubset(ids):
            # An older selection uses its original series and visible numbering.
            ids = next((t['series'] for t in reversed(self.turns)
                        if 'series' in t and self.selected.issubset(t['series'])), None)
            if ids is None:
                ids = self.active + sorted(self.selected.difference(self.active))
        try:
            target=revision_target(instruction,ids) if ids else None
        except ValueError as exc:
            self.status.set(str(exc))
            return
        if self.selected and not improve:
            context['selected_draft_indices'] = [n for n,k in enumerate(ids,1) if k in self.selected]
        numbered=[dict(index=n,title=self.drafts[k][0],prompt=self.drafts[k][1])
                  for n,k in enumerate(ids,1)]
        context['drafts']=[numbered[target-1]] if target else numbered
        self.request_ids = list(ids)
        self.request_target = target
        message={'role':'user','content':json.dumps(context,ensure_ascii=False)}
        messages=[message] if improve else [*self.messages,message]
        self.pending_message=message
        self.pending_drafts=list(self.drafts)
        if self.start_worker(messages,target):
            if not improve:
                self.entry.delete('1.0','end')
            self.record_turn(USER_ROLE,instruction + ('\n' + positive if improve else ''))
            self.follow_reply = True
            self.redraw_chat()
            self.save_session()

    def add_reply(self, value):
        ids = self.request_ids
        valid = range(1,len(ids)+1)
        # Recheck at the point of insertion, including explicitly targeted
        # revisions and drafts edited by hand while the model was running.
        value = normalize_reply(value,valid,self.request_target)
        rows = value['drafts']
        if value['action']=='edit' and any(
                self.drafts[ids[r['index']-1]]!=self.pending_drafts[ids[r['index']-1]] for r in rows):
            value = normalize_reply(value,())
            rows = value['drafts']
        drafts = [(row['title'].strip(),row['prompt'].strip()) for row in rows]
        if any(not prompt for _,prompt in drafts):
            raise ValueError(tr('Unvollständiger Prompt im Entwurf.'))
        body = '\n\n'.join(part for part in (value['message'], self.draft_text(rows)) if part)
        self.messages.extend([{'role':'user','content':json.loads(self.pending_message['content'])['instruction']},
                              {'role':'assistant','content':body}])
        self.record_turn(ASSISTANT_ROLE,body)
        if not rows:
            return
        self.edit_index = self.editor = None
        first = len(self.drafts)
        self.drafts.extend(drafts)
        self.latest = list(range(first,len(self.drafts)))
        items = [[row['index'],idx] for row,idx in zip(rows,self.latest)]
        if value['action']=='edit':
            self.active = list(ids)
            for number,index in items:
                self.active[number-1] = index
        else:
            self.active = list(self.latest)
        self.turns[-1].update(intro=value['message'],items=items,series=list(self.active))
        self.selected = {self.latest[0]}

    def start_worker(self,messages,target,transfer=None):
        device = 'cuda' if self.app.assistant_device=='NVIDIA (CUDA)' else 'cpu'
        key = self.app.assistant_bundle()
        custom = self.app.custom_gguf_path() if self.app.use_custom_gguf else None
        if custom is not None:
            try:
                custom=local_gguf(custom)
            except (OSError,ValueError) as exc:
                self.worker_status(transfer).set(str(exc))
                return False
        system_prompt = ''
        if self.app.use_system_prompt and transfer is None:
            try:
                system_prompt = read_system_prompt(self.app.system_prompt_file())
            except (OSError, ValueError) as exc:
                self.status.set(str(exc))
                return False
        try:
            rows = download_view.component_rows(inspect_files(key))
        except (OSError, ValueError) as exc:
            self.status.set(str(exc))
            return
        editor_translation = isinstance(transfer, EditorTranslation)
        parent = self.app.win if editor_translation else self
        if rows and not download_view.confirm(parent, rows, self.app.language, self.app.assistant_device):
            return
        self.transfer = transfer
        translations = [transfer.original] if editor_translation else transfer[2] if transfer else None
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
                runtime = self.app.assistant_runtime
                model = custom or ROOT / CAT[key][0]['path']
                exe = None if rows else runtime.running_server(model,device)
                if exe is None:
                    exe, standard = prepare_assistant(Store(status,self.cancel), key)
                    model = custom or standard
                gpu = self.app.gpu_for_inference(image=False, event=self.cancel, status=status) if device=='cuda' else nullcontext()
                with exclusive('prompt-assistant-inference', self.cancel), gpu:
                    result=complete(exe,model,messages,self.cancel,status,edit_index=target,
                                    model_key=model_key,runtime=runtime,device=device,system_prompt=system_prompt,
                                    preview=lambda text:self.events.put(('preview',text)),
                                    translations=translations, force_translation=editor_translation)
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
                if kind == 'error' or self.transfer:
                    self.draw_live('')
                self.cancel_button.configure(state='disabled')
                self.new_button.configure(state='normal')
                self.working=False
                self.update_send_state()
                self.selection_changed()
                transfer,self.transfer = self.transfer,None
                if kind=='error':
                    self.worker_status(transfer).set(value)
                    continue
                if transfer and self.request_checkpoint != self.model_key:
                    self.worker_status(transfer).set(tr('Bildmodell gewechselt. Bitte die Auswahl erneut bestätigen.'))
                    continue
                if isinstance(transfer, EditorTranslation):
                    self.worker_status(transfer).set(self.finish_editor_translation(transfer.original, value))
                    continue
                self.commit_edit()
                if transfer:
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
                    self.status.set(draft_count(len(self.drafts)))
                    self.apply_prompts(generate,value)
                    continue
                try:
                    self.add_reply(value)
                except (KeyError,ValueError,TypeError) as exc:
                    self.draw_live('')
                    self.status.set(str(exc))
                    continue
                self.live = ''
                self.redraw_chat()
                if value['drafts']:
                    duration = monotonic() - self.started_at
                    count = len(value['drafts'])
                    self.status.set(f'{draft_count(count)} · {duration:.1f} s')
                else:
                    self.status.set('')
                self.save_session()
        except Empty:pass
        if self.working:
            self.worker_status(self.transfer).set(f'{self.phase} · {int(monotonic()-self.started_at)} s')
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

    def shutdown(self, *, save_session=True):
        if save_session:
            self.save_session()
        elif self.save_timer is not None:
            self.after_cancel(self.save_timer)
            self.save_timer = None
        self.cancel.set()
        self.after_cancel(self.timer)
        self.destroy()
