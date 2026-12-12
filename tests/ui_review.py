"""Capture and check the real Windows UI at desktop and compact sizes."""
import json
import ctypes
from ctypes import wintypes
from pathlib import Path
import sys
from unittest.mock import patch
import threading
from tempfile import TemporaryDirectory
import time
import customtkinter as ctk
import tkinter as tk
from PIL import Image, ImageGrab, ImageStat

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import App
from dreamhild_workflows import DISTILLED, METHOD_NAMES, PROCEDURES, SIZES


def snapshot(win, dest):
    # Draw the client area even when the runner's desktop is smaller than the window.
    user, gdi = ctypes.windll.user32, ctypes.windll.gdi32
    handle = wintypes.HANDLE
    def function(dll, name, args, restype):
        call = getattr(dll, name)
        call.argtypes, call.restype = args, restype
        return call
    getdc = function(user, 'GetDC', [handle], handle)
    release = function(user, 'ReleaseDC', [handle,handle], ctypes.c_int)
    create = function(gdi, 'CreateCompatibleDC', [handle], handle)
    bitmap = function(gdi, 'CreateCompatibleBitmap', [handle,ctypes.c_int,ctypes.c_int], handle)
    select = function(gdi, 'SelectObject', [handle,handle], handle)
    paint = function(user, 'PrintWindow', [handle,handle,wintypes.UINT], wintypes.BOOL)
    getbits = function(gdi, 'GetDIBits', [handle,handle,wintypes.UINT,wintypes.UINT,ctypes.c_void_p,ctypes.c_void_p,wintypes.UINT], ctypes.c_int)
    delete = function(gdi, 'DeleteObject', [handle], wintypes.BOOL)
    deletedc = function(gdi, 'DeleteDC', [handle], wintypes.BOOL)
    width,height = win.winfo_width(),win.winfo_height()
    hwnd = win.winfo_id()
    screen = getdc(hwnd)
    dc = create(screen)
    bmp = bitmap(screen,width,height)
    old = select(dc,bmp)
    try:
        paint(hwnd,dc,3)
        select(dc,old)
        import struct
        header = ctypes.create_string_buffer(struct.pack('<IiiHHIIiiII',40,width,-height,1,32,0,0,0,0,0,0))
        data = ctypes.create_string_buffer(width*height*4)
        assert getbits(dc,bmp,0,height,data,header,0) == height
        image = Image.frombytes('RGB',(width,height),data.raw,'raw','BGRX')
        if max(ImageStat.Stat(image).stddev) < 10:
            x,y = win.winfo_rootx(),win.winfo_rooty()
            image = ImageGrab.grab((x,y,x+width,y+height))
        assert max(ImageStat.Stat(image).stddev) >= 10, 'Windows did not draw the window'
        image.save(dest)
    finally:
        select(dc,old)
        delete(bmp)
        deletedc(dc)
        release(hwnd,screen)


def main():
    with (TemporaryDirectory() as temp, patch('app.ROOT', Path(temp)),
          patch('prompt_assistant.ROOT', Path(temp)),
          patch('tkinter.messagebox._show', side_effect=AssertionError('Unexpected modal dialog'))):
        check_interface()


def check_interface():
    win = tk.Tk()
    app = App(win)
    app.change_language('de')
    folder = Path('work/ui')
    folder.mkdir(parents=True,exist_ok=True)
    max_w,max_h=win.maxsize()
    for width,height,name in [(min(1280,max_w),min(860,max_h),'Dreamhild-Startgroesse'),(980,670,'Dreamhild'),(860,555,'Dreamhild-kompakt')]:
        win.geometry(f'{width}x{height}+0+0')
        win.update()
        assert (win.winfo_width(),win.winfo_height()) == (width,height)
        assert not win.cget('menu')
        assert app.start.winfo_ismapped() and not app.scaling.winfo_ismapped() and not app.navigation.winfo_ismapped()
        for widget in (app.start, app.methodbox, app.progress, app.profilebox):
            x = widget.winfo_rootx()-win.winfo_rootx()
            y = widget.winfo_rooty()-win.winfo_rooty()
            assert 0 <= x < x+widget.winfo_width() <= width and 0 <= y < y+widget.winfo_height() <= height, (widget,x,y,width,height)
        ratios = ('~3:2','~2:3','~5:4','~4:5','1:1','~16:9','~9:16','2.40:1','1:2.40')
        for index, ((w,h),ratio) in enumerate(zip(SIZES,ratios,strict=True)):
            pixels = f'{w} × {h}'
            app.restore({'size':pixels})
            expected = f'{pixels} ({ratio})'
            assert app.formatbox.get() == expected
            assert app.formatbox.current() == index
            app.formatbox.current((index+1) % len(SIZES))
            app.formatbox.event_generate('<<ComboboxSelected>>')
            win.update()
            nw,nh = SIZES[(index+1) % len(SIZES)]
            assert app.state()['size'] == f'{nw} × {nh}'
            x, _, width_px, _ = app.formatbox.bbox(len(app.formatbox.get())-1)
            assert width_px > 0 and x+width_px <= app.formatbox.winfo_width()-12
        snapshot(win,folder/(name+'.png'))
    def descendants(root):
        for item in root.winfo_children():
            yield item
            yield from descendants(item)
    from tkinter import font, ttk
    style=ttk.Style(win)
    def as_font(spec):
        return font.Font(win,font=spec).actual()
    def by_text(text):
        return next(w for w in descendants(win) if w.winfo_class()=='Label' and w.cget('text')==text)
    for language, size_label, count_label, target_label in [
        ('en', 'Base size', 'Variations per image', 'Target size'),
        ('de', 'Grundgröße', 'Varianten pro Bild', 'Zielgröße'),
    ]:
        app.change_language(language)
        app.method.set(PROCEDURES[1])
        win.update()
        assert app.prompt.winfo_ismapped() and app.prompt.winfo_height() >= app.prompt.winfo_reqheight()
        for title, field in [(size_label, app.formatbox), (count_label, app.countbox),
                             ('Upscaler', app.upbox), (target_label, app.height_box)]:
            caption = by_text(title)
            assert caption.winfo_rootx() + caption.winfo_width() <= field.winfo_rootx()
            assert abs((caption.winfo_rooty() + caption.winfo_height()/2)
                       - (field.winfo_rooty() + field.winfo_height()/2)) <= 2
            assert field.winfo_rootx() == app.formatbox.winfo_rootx()
        x, y = app.upbox.winfo_rootx() + 4, app.upbox.winfo_rooty() + 4
        with patch.object(app.upbox, 'winfo_pointerxy', return_value=(x,y)):
            app.up_hints.hide()
            app.up_hints.schedule(app.up.get())
            deadline = time.monotonic() + 3
            while app.up_hints.window is None and time.monotonic() < deadline:
                win.update()
                time.sleep(.02)
            popup = app.up_hints.window
            assert popup is not None
            win.update()
            assert abs(popup.winfo_rootx() - x - 12) <= 2
            assert abs(popup.winfo_rooty() - y - 18) <= 2
        app.up_hints.hide()
        snapshot(win,folder/('Dreamhild-Layout-'+language+'.png'))
    app.method.set(PROCEDURES[0])
    win.update()
    assert (as_font(by_text('Dreamhild').cget('font'))['size'],as_font(by_text('Dreamhild').cget('font'))['weight'])==(18,'bold')
    assert as_font(app.prompt.cget('font'))==as_font(('Segoe UI',10))
    assert as_font(by_text('Ausgabeordner').cget('font'))==as_font(('Segoe UI',10,'bold'))
    assert as_font(by_text('Seed').cget('font'))==as_font('TkDefaultFont')
    for button_style in ('Input.TButton','Input.Primary.TButton'):
        assert tuple(int(str(v)) for v in win.tk.splitlist(style.lookup(button_style,'padding')))==(5,2)
    assert not any(w.winfo_class() == 'TCheckbutton' for w in descendants(win))
    assert not hasattr(app,'open_output')
    from app import ROOT
    from dreamhild_workflows import MODELS
    from storage import write_json
    shared=ROOT/'chat.json'
    write_json(shared,dict(turns=[],messages=[],drafts=[],entry='zuletzt'))
    app.open_assistant();win.update()
    assert app.assistant.winfo_exists() and not win.grab_current()
    assistant = app.assistant
    assert assistant.entry.get('1.0','end-1c') == 'zuletzt'
    assert assistant.session_path == shared
    assistant.entry.delete('1.0','end')
    assistant.entry.focus_force()
    assistant.entry.insert('1.0','Hallo')
    assistant.entry.event_generate('<Shift-Return>')
    win.update()
    assert assistant.entry.get('1.0','end-1c')=='Hallo\n'
    with patch.object(assistant,'send') as send:
        assistant.entry.event_generate('<Control-Return>')
        win.update()
        send.assert_not_called()
        assistant.entry.event_generate('<Return>')
        win.update()
        send.assert_called_once()
    assistant.entry.delete('1.0','end')
    # Select a local file, switch back to the default and recall the same file.
    from storage import CAT
    local_model=ROOT/'my model.gguf'
    local_model.write_bytes(b'GGUF'+(3).to_bytes(4,'little')+(1).to_bytes(8,'little')*2)
    assistant.build_model_menu()
    with patch('prompt_assistant.filedialog.askopenfilename',return_value=str(local_model)):
        assistant.model_menu.invoke('end')
    assert app.use_custom_gguf and app.gguf_path=='my model.gguf', (app.use_custom_gguf, app.gguf_path, ROOT)
    assert assistant.model_label.get()==local_model.name
    assert all(not spec['path'].endswith('.gguf') for spec in CAT[app.assistant_bundle()])
    assistant.record_turn('Anfrage','Vorherige Nachricht')
    assistant.build_model_menu()
    assistant.model_menu.invoke(0)
    assert not app.use_custom_gguf and app.custom_gguf_path()==local_model
    assistant.model_menu.invoke(1)
    assert app.assistant_model == 'gemma' and 'gemma' in app.assistant_bundle()
    assert CAT[app.assistant_bundle()][0]['path'].endswith('q4_0-it.gguf')
    assistant.model_menu.invoke(2)
    assert app.use_custom_gguf and assistant.turns[-1]['body']=='Vorherige Nachricht'
    local_model.unlink()
    assert not assistant.start_worker([],None) and local_model.name in assistant.status.get()
    assistant.choose_model('qwen')
    with patch('prompt_assistant.messagebox.askyesno',return_value=True):
        assistant.new_chat()
    assert app.gguf_path=='my model.gguf' and not app.use_custom_gguf
    original = app.state()
    assistant.entry.insert('1.0', 'Sonnenaufgang am Meer')
    app.change_language('en')
    win.update()
    assert assistant.entry.get('1.0', 'end-1c') == 'Sonnenaufgang am Meer'
    assert app.state() == original and app.methodbox.get() == 'Base'
    assert any(w.winfo_class() == 'TLabel' and w.cget('text') == 'Message' for w in descendants(assistant))
    assert app.profile_menu.entrycget(0,'label') == 'Model defaults'
    assert assistant.title().startswith('Prompt assistant')
    snapshot(assistant,folder/'Dreamhild-Prompt-Assistant-English.png')
    app.methodbox.current(1)
    app.methodbox.event_generate('<<ComboboxSelected>>')
    win.update()
    assert app.method.get() == PROCEDURES[1]
    app.change_language('de')
    app.restore(original)
    assistant.entry.delete('1.0', 'end')
    win.update()
    instruction = 'Zehn fotografische Motive für eine nächtliche Zugfahrt.'
    assistant.pending_message = {'content': json.dumps({'instruction':instruction})}
    assistant.pending_drafts = []
    assistant.record_turn('Anfrage', instruction)
    assistant.close()
    motifs = [
        ('Bahnsteig im Regen','A late train waits at a rain-soaked platform. One yellow carriage window reflects in the wet rails.'),
        ('Die Schaffnerin','A conductor checks the time beneath the station clock. A red signal glows through the fog behind her.'),
        ('Im Schlafwagen','A blue curtain stirs above a narrow sleeping berth, lit by a passing station lamp.'),
        ('Signalbrücke','A lattice of signals silhouettes against the last pale light beyond the tracks.'),
        ('Abteil für zwei','Two empty seats face one another. A paper ticket rests beside a cold cup of coffee.'),
        ('Stellwerk','An amber desk lamp lights a switch diagram in a small signal box.'),
        ('Tunnel','The train enters a tunnel. For a moment the dark glass reflects only the passengers.'),
        ('Kanalbrücke','A night train crosses a canal, its windows forming a broken golden line on the water.'),
        ('Grenzbahnhof','A lone cyclist waits behind a striped crossing gate on a quiet border road.'),
        ('Vor Tagesanbruch','A silver carriage pulls into a coastal station as pale light touches the sea.'),
    ]
    rows = [dict(index=i,title=t,prompt=p) for i,(t,p) in enumerate(motifs,1)]
    assistant.events.put(('reply',dict(action='replace', message='Zehn Motive entlang der Strecke.', drafts=rows)))
    win.after(90, win.quit)
    win.mainloop()
    app.open_assistant()
    assert app.assistant is assistant and len(assistant.drafts) == 10
    win.update()
    assistant.chat.yview_moveto(0)
    win.update()
    snapshot(assistant, folder/'Dreamhild-Prompt-Assistent.png')
    menu = assistant.chat.children['textmenu']
    assistant.chat.tag_add('sel','1.0','1.7')
    with patch.object(menu, 'tk_popup') as posted:
        assistant.chat.event_generate('<Button-3>', x=3, y=3)
        posted.assert_called_once()
        assert tuple(menu.entrycget(i,'state') for i in range(3)) == ('disabled','normal','disabled')
        menu.invoke(1)
        assert win.clipboard_get() == 'Anfrage'
    # A new assistant window reconstructs the session from disk after shutdown.
    assistant.shutdown()
    app.assistant = None
    app.restore(dict(model=MODELS['z'],prompt='Shared scene'))
    app.open_assistant()
    assistant = app.assistant
    assert assistant.title().endswith(MODELS['z'])
    assistant.entry.insert('1.0','Neue Perspektive')
    with patch.object(assistant, 'start_worker', return_value=False) as worker:
        assistant.send()
        history = worker.call_args.args[0]
        assert history[:-1] == assistant.messages
        task = json.loads(history[-1]['content'])
        assert task['checkpoint'] == MODELS['z'] and task['positive'] == ''
        assistant.include_box.toggle()
        assistant.send()
        task = json.loads(worker.call_args.args[0][-1]['content'])
        assert task['positive'] == 'Shared scene'
        assistant.include_box.toggle()
        assert task['negative'] == '' and len(task['drafts']) == 10
        assistant.entry.delete('1.0','end')
        win.update()
        assert assistant.send_button.instate(['disabled'])
        worker.reset_mock()
        assistant.send()
        worker.assert_not_called()
        assistant.entry.insert('1.0','Neue Perspektive')
    app.model.set(MODELS['ponyrealism'])
    app.change_model()
    app.open_assistant()
    assert assistant is app.assistant and assistant.title().endswith(MODELS['ponyrealism'])
    assert assistant.entry.get('1.0','end-1c') == 'Neue Perspektive'
    assistant.entry.delete('1.0','end')
    app.restore(original)
    assert len(assistant.drafts) == 10 and instruction in assistant.transcript()
    assert assistant.messages[1]['content'].endswith(rows[-1]['prompt'])
    assert not any(isinstance(w,tk.Listbox) for w in descendants(assistant))
    assert len(assistant.chat.window_names()) == 10
    assert assistant.chat.cget('fg') == '#c6a95e'
    assert assistant.chat.get('1.0','end').count(rows[0]['prompt']) == 1
    # Scroll on a button embedded in the transcript. Both wheel targets must
    # move the same viewport, while streaming preserves an earlier reading position.
    assistant.chat.yview_moveto(0)
    win.update()
    child = assistant.inline[0].winfo_children()[1]
    child.event_generate('<MouseWheel>', delta=-120)
    win.update()
    assert assistant.chat.yview()[0] > 0
    child.event_generate('<MouseWheel>', delta=120)
    win.update()
    assert assistant.chat.yview()[0] == 0
    assistant.draw_live('Ein Anfang')
    assistant.draw_live('Ein Anfang und seine Fortsetzung')
    assert assistant.chat.get('live_start','end-1c').count('Ein Anfang') == 1
    assert assistant.chat.yview()[0] == 0
    assistant.pending_message = {'content': json.dumps({'instruction':'Was geschieht an der Brücke?'})}
    assistant.pending_drafts = list(assistant.drafts)
    assistant.events.put(('reply',dict(action='answer', message='Ein Zug überquert den Kanal.',drafts=[])))
    win.after(90,win.quit)
    win.mainloop()
    assert assistant.chat.yview()[0] == 0
    assert assistant.turns[-1]['body'] == 'Ein Zug überquert den Kanal.'
    assistant.inline[0].winfo_children()[1].invoke()
    assistant.editor.insert('end',' Edited.')
    assistant.build_save_menu()
    txt = folder.parent/'assistant-test.txt'
    with patch('prompt_assistant.filedialog.asksaveasfilename', return_value=str(txt)):
        assistant.save_menu.invoke(0)
        assert instruction in txt.read_text(encoding='utf-8') and rows[-1]['prompt'] in txt.read_text(encoding='utf-8')
        assistant.answer_menu.invoke(0)
        answer = txt.read_text(encoding='utf-8')
        assert instruction not in answer and all(row['prompt'] in answer for row in rows) and 'Edited.' not in answer
        assistant.save_menu.invoke(2)
        assert 'Edited.' in txt.read_text(encoding='utf-8')
    assistant.edit_draft(None)
    assistant.select_button.invoke()
    assert len(assistant.selected) == 10
    def use_prompt(index):
        row = assistant.inline[index]
        next(w for w in row.winfo_children() if w.cget('text') == 'Prompt übernehmen').invoke()
    use_prompt(3)
    assert app.prompt.get('1.0','end-1c') == motifs[3][1]
    assert assistant.selected == {3}
    assert [i for i,(v,_) in assistant.draft_controls.items() if v.get()] == [3]
    with patch.object(app,'submit') as submit:
        assistant.generate_button.invoke()
        assert submit.call_args.kwargs['prompts'] == [motifs[3][1]]
    use_prompt(0)
    assert app.prompt.get('1.0','end-1c').endswith(' Edited.')
    assistant.select_button.invoke()
    assert len(assistant.selected)==10
    with patch.object(app,'submit') as submit:
        assistant.generate_button.invoke()
        assert len(submit.call_args.kwargs['prompts'])==10
    app.restore(original)
    with patch('prompt_assistant.messagebox.askyesno', return_value=True):
        assistant.new_chat()
        assert not assistant.turns and not assistant.drafts and not assistant.messages
    assistant.shutdown()
    app.assistant = None
    app.open_assistant()
    assistant = app.assistant
    assert not assistant.entry.get('1.0','end-1c') and not assistant.turns
    assert set(ROOT.rglob('chat*.json')) == {shared}
    assert not (ROOT/'chats').exists()
    assert not (ROOT/'chat.tmp').exists()
    saved = json.loads(shared.read_text(encoding='utf-8'))
    assert not any(saved[name] for name in ('turns','messages','drafts','entry'))
    assistant.close()
    app.downloads()
    dialog = next(c for c in win.winfo_children() if isinstance(c,tk.Toplevel) and c is not app.assistant)
    from app import LABELS
    assert len([w for w in descendants(dialog) if isinstance(w,ctk.CTkCheckBox)]) == len(LABELS)-1
    labels = {str(w.cget('text')) for w in descendants(dialog) if w.winfo_class() == 'TButton'}
    assert labels == {'Alle auswählen', 'Auswahl leeren', 'Vorab laden', 'Abbrechen'}, labels
    tag_box=next(w for w in descendants(dialog) if isinstance(w,ctk.CTkCheckBox))
    assert tag_box.cget('fg_color') == '#9c7c38' and tag_box.cget('checkmark_color') == '#f2f2f2'
    win.update()
    deadline=time.monotonic()+8
    while len(dialog.plans)<len(LABELS) and time.monotonic()<deadline:
        win.update();time.sleep(.02)
    assert len(dialog.plans)==len(LABELS),dialog.errors
    assert 'runtime' not in dialog.values
    from preload_models import IMAGE_GROUPS, amount
    from dreamhild_workflows import MODELS as catalog
    assert [w.cget('text') for w in dialog.images.winfo_children() if isinstance(w,tk.Label)] == [
        'Bildmodelle','SDXL','SD 1.5','Z-Image','FLUX']
    assert [w.cget('text') for w in descendants(dialog.images) if isinstance(w,ctk.CTkCheckBox)] == [
        catalog[key] for _,keys in IMAGE_GROUPS for key in keys]
    assert dialog.submit.winfo_rooty()+dialog.submit.winfo_height()-dialog.winfo_rooty() <= dialog.winfo_height()
    dialog.select_all(False)
    for k in ('z','zanime'):
        dialog.values[k].set(True)
        dialog.changed(k)
    shared={p:n for key in ('runtime','z','zanime') for p,n in dialog.plans[key].items()}
    assert len(shared)<sum(len(dialog.plans[key]) for key in ('runtime','z','zanime'))
    assert amount(sum(shared.values())) in dialog.total.get()
    dialog.select_all(True)
    assert dialog.submit.instate(['!disabled']) and 'GB' in dialog.total.get()
    dialog.select_all(False)
    assert dialog.submit.instate(['disabled'])
    dialog.values['dream'].set(True);dialog.changed('dream')
    win.update()
    snapshot(dialog,folder/'Dreamhild-Modelldownload.png')
    assert not app.canvas.find_all()
    from tkinter import ttk
    assert ttk.Style(win).lookup('TSpinbox','fieldbackground')=='#181818'
    dialog.destroy()
    from controls_help import GuidePanels
    from language import tr
    app.help()
    for code in ('de', 'en'):
        app.change_language(code)
        win.update()
        guide = app.controls_help
        panels = next(w for w in guide.winfo_children() if isinstance(w,GuidePanels))
        assert panels.columns == 2 and not panels.scrollbar.winfo_ismapped()
        assert not win.bind('<Control-o>')
        opener = next(w for w in descendants(win) if w.winfo_class() == 'TButton'
                      and w.cget('text') == tr('Grundbild öffnen …'))
        assert opener.winfo_ismapped()
        with patch('app.filedialog.askopenfilename', return_value='') as choose:
            opener.invoke()
            choose.assert_called_once()
        for heading in ('Vorschau','Navigation','Prompt-Assistent'):
            assert any(label.cget('text') == tr(heading) for label,key in panels.labels if key == heading)
        snapshot(guide,folder/('Dreamhild-Bedienhilfe-'+code+'.png'))
        guide.geometry('460x350')
        win.update()
        assert panels.columns == 1
        assert panels.scrollbar.winfo_ismapped() == (panels.body.winfo_reqheight() > panels.canvas.winfo_height())
        panels.canvas.yview_moveto(1)
        win.update()
        assert panels.canvas.yview()[1] >= .99
        if code == 'de':
            snapshot(guide,folder/'Dreamhild-Bedienhilfe-kompakt.png')
    app.help()
    assert not app.controls_help.winfo_exists()
    app.change_language('de')
    def finish_job():
        deadline=time.monotonic()+3
        while app.busy and time.monotonic()<deadline:
            win.update()
            time.sleep(.01)
        assert not app.busy
    # Exercise the normal chat and image entry points without a physical GPU.
    # Hold the image's model preparation, then release it during a CUDA reply.
    from contextlib import ExitStack
    from storage import Cancelled
    preparing, downloaded, chatting, replied, rendering = (threading.Event() for _ in range(5))
    def prepare_image(*_):
        preparing.set()
        assert downloaded.wait(10)
        return {}
    def chat_reply(*args, **kwargs):
        assert kwargs['device'] == 'cuda'
        chatting.set()
        assert replied.wait(10)
        return dict(action='answer', message='Fertig.', drafts=[])
    def begin_render(*_):
        rendering.set()
        raise Cancelled()
    def pump_until(predicate):
        deadline = time.monotonic() + 8
        while not predicate() and time.monotonic() < deadline:
            win.update()
            time.sleep(.01)
        assert predicate()
    with ExitStack() as patches:
        patches.enter_context(patch.object(app,'assistant_device','NVIDIA (CUDA)'))
        patches.enter_context(patch.object(app,'prepare',side_effect=prepare_image))
        patches.enter_context(patch.object(app.engine,'start',side_effect=begin_render))
        patches.enter_context(patch('app.messagebox.askyesno', return_value=True))
        patches.enter_context(patch('prompt_assistant.available_path',return_value=Path('cached')))
        patches.enter_context(patch('prompt_assistant.prepare_assistant',return_value=(Path('server'),Path('model'))))
        patches.enter_context(patch('prompt_assistant.complete',side_effect=chat_reply))
        try:
            app.put_text(app.prompt,'A train at the platform.')
            app.submit(False)
            pump_until(preparing.is_set)
            app.open_assistant()
            assistant=app.assistant
            assistant.entry.insert('1.0','Hallo')
            assistant.send()
            pump_until(chatting.is_set)
            downloaded.set()
            pump_until(lambda: 'Warte auf die Antwort' in app.status.get())
            assert not rendering.is_set()
            replied.set()
            pump_until(lambda: rendering.is_set() and not app.busy and not assistant.working)
        finally:
            downloaded.set()
            replied.set()
        assistant.close()
    with patch.object(app,'play_ready_sound') as sound:
        gate=threading.Event()
        app.run(lambda _:gate.wait(2),play_sound=True)
        app.events.put(('node_status',('Bild wird generiert · Schritt 3 von 8',37.5)))
        win.wait_variable(app.status)
        assert app.status.get()=='Bild wird generiert · Schritt 3 von 8' and app.progress.value==37.5
        app.events.put(('node_status',('Bild zusammensetzen',None)))
        win.wait_variable(app.status)
        assert app.status.get()=='Bild zusammensetzen' and app.progress.value is None
        for name,field in [('Positiv',app.prompt),('Negativ',app.negative)]:
            app.prompt_tabs[name].invoke()
            win.update()
            field.focus_force()
            win.update()
            field.insert('end',' nächster Auftrag')
            assert field.get('1.0','end-1c').endswith('nächster Auftrag')
            assert win.focus_get() is field
            app.view_title.event_generate('<ButtonPress-1>',x=2,y=2)
            win.update()
            assert win.focus_get() is win
        gate.set()
        finish_job()
        sound.assert_called_once()
        app.run(lambda _:None)
        finish_job()
        app.run(lambda store: (app.cancel.set(), __import__('storage').check(app.cancel)), play_sound=True)
        finish_job()
        sound.assert_called_once()
    app.restore({'model':app.modelbox['values'][1], 'prompt':'old camera', 'negative':''})
    app.prompt_tab.set('Negativ')
    app.switch_prompt()
    assert app.state()['negative']==''
    with patch('example_gallery.load_preview',return_value=None):
        dialog=app.examples()
    def widgets(root):
        for child in root.winfo_children():
            yield child
            yield from widgets(child)
    next(w for w in widgets(dialog) if w.winfo_class()=='TButton' and w.cget('text')=='Prompt übernehmen').invoke()
    assert app.state()['negative'] and app.prompt_tab.get()=='Positiv'
    assert not hasattr(app,'effective_prompts')
    from dreamhild_workflows import methods_for, sizes_for
    from dreamhild_workflows import LATENT
    for method,expected in [(LATENT,'1824 × 1248'),(PROCEDURES[2],'Zielgröße')]:
        app.restore(dict(model=MODELS['jug'],size='1216 × 832',method=method,height='2160 px Höhe'))
        win.update()
        app.methodbox.event_generate('<Enter>')
        deadline=time.monotonic()+3
        while not app.methodbox.winfo_children() and time.monotonic()<deadline:
            win.update();time.sleep(.02)
        popup,=app.methodbox.winfo_children()
        tip,=popup.winfo_children()
        assert expected in tip.cget('text') and '3157 × 2160 px' in tip.cget('text')
        app.methodbox.event_generate('<Leave>')
        win.update()
        assert not app.methodbox.winfo_children()
    for key,label in MODELS.items():
        app.model.set(label)
        app.change_model()
        win.update()
        if key == 'z':
            assert app.state()['size'] == '1920 × 1080'
        assert tuple(app.methodbox['values'])==tuple(METHOD_NAMES[m] for m in methods_for(key))
        assert len(app.formatbox['values'])==len(sizes_for(key))
        for method in app.method_choices.values:
            assert app.method_hint(method), (key, method)
        for choice in app.height_choices.values:
            assert 'px' in app.height_hint(choice), (key, choice)
        from dreamhild_workflows import CLASSIC, SD15_LATENT, SD15_PIXEL, SD15, UPSCALERS
        if key in SD15:
            app.profile.set('Modellvorgabe')
            app.apply_profile()
            win.update()
            assert app.method.get()==PROCEDURES[0] and app.method.get() in app.method_choices.values
            default_size='512 × 768' if key=='cyber' else '768 × 512'
            assert app.format.get()==default_size and app.up.get()==UPSCALERS['ultra']
            assert CLASSIC in app.method_choices.values
            app.restore(dict(model=label,method=CLASSIC,size='768 × 512'))
            assert app.method.get() == CLASSIC
            first = dict(dream='NMKD 8×',photon='RealESRGAN 4×',rev='Remacri 4×',rv='UltraSharp 4×',cyber='NickelbackFS 4×')[key]
            assert app.methodbox['values'][-1] == 'Hires Fix · Ultimate'
            assert first in app.method_hint(CLASSIC) and label.split(' · ')[0] in app.method_hint(CLASSIC)
            assert 'Ultimate SD Upscale (Siax)' in app.method_hint(CLASSIC)
            assert f'{first} → Siax → UltraSharp' in app.summary.get()
            for method in (SD15_LATENT,SD15_PIXEL):
                app.method.set(method)
                app.refresh()
                win.update()
                assert app.scaling.winfo_ismapped() and app.up.get()==UPSCALERS['ultra']
            app.method.set(CLASSIC);app.height.set('1080 px Höhe');app.up.set('VOSR 2.0');win.update()
            assert app.output_height()==2160 and not app.scaling.winfo_ismapped()
            assert not app.upbox.winfo_ismapped() and tuple(app.methodbox['values'])==tuple(METHOD_NAMES[m] for m in methods_for(key))
            assert app.model_defaults()['size']==default_size
            for size,ratio,width in [('768 × 432','16:9',3840),('432 × 768','9:16',1215)]:
                app.restore(dict(model=label,size=size,method=CLASSIC))
                win.update()
                assert app.formatbox.get()==f'{size} ({ratio})' and f'{width} × 2160' in app.summary.get()
                if key=='dream' and ratio=='16:9':
                    win.geometry('980x670+0+0')
                    win.update()
                    snapshot(win,folder/'Dreamhild-Ultimate-Hires.png')
        assert app.prompt_tabs['Negativ'].winfo_ismapped()==(key not in DISTILLED)
        if key in SD15 or key=='jug':
            app.profile_menu.invoke(0)
            win.update()
            assert app.state()==app.model_defaults()
            app.method.set(SD15_PIXEL if key in SD15 else PROCEDURES[1])
            app.height.set('1080 px Höhe')
            menu,index=app.up_menu.choices[UPSCALERS['remacri']]
            menu.invoke(index)
            win.update()
            assert app.up.get()==UPSCALERS['remacri'] and app.profile.get()=='Eigene Einstellungen'
            app.method.set(CLASSIC if key in SD15 else PROCEDURES[0])
            app.persist()
            win.update()
            assert not app.scaling.winfo_ismapped()
            app.profile_menu.invoke(0)
            win.update()
            assert app.state()==app.model_defaults() and app.profile.get()=='Modellvorgabe'
            assert app.up.get()==UPSCALERS['ultra'] and app.height.get()=='2160 px Höhe'
            saved = json.loads((ROOT/'settings.json').read_text(encoding='utf-8'))
            assert saved['last']==app.model_defaults()
            assert saved['presets']==app.presets and saved['output']==str(app.output)
        if key in ('dream','rev'):
            from example_gallery import GALLERY
            state = app.state()
            with patch('example_gallery.load_preview',return_value=Image.new('RGB',(480,640),'gold')):
                dialog = app.examples()
                win.update()
                body = dialog.winfo_children()[0]
                gallery=next(w for w in widgets(body) if w.winfo_name()=='gallery')
                slots=[gallery.grid_slaves(row=0,column=i)[0].winfo_children()[0] for i in range(3)]
                deadline=time.monotonic()+3
                while time.monotonic()<deadline and not all(s.cget('image') for s in slots):
                    time.sleep(.02)
                    win.update()
                assert all(s.cget('image') for s in slots)
                slots[0].event_generate('<Button-1>')
                win.update()
                row=GALLERY[key][0]
                assert dialog.winfo_exists() and app.state()==state
                text=next(w for w in widgets(gallery.grid_slaves(row=2,column=0)[0]) if isinstance(w,tk.Text))
                assert row['positive'] in text.get('1.0','end') and row['negative'] in text.get('1.0','end')
                if key=='rev':
                    snapshot(dialog,folder/'Dreamhild-Beispielprompts.png')
                gallery.grid_slaves(row=3,column=0)[0].invoke()
                win.update()
                assert not dialog.winfo_exists()
                assert app.state()==dict(state,prompt=row['positive'],negative=row['negative'])
                app.restore(state)
                win.update()
                assert app.state()==state
    app.seed.set('321')
    app.put_text(app.prompt,'')
    app.put_text(app.negative,'')
    with patch('app.messagebox.showinfo') as notice:
        app.save_profile(True)
        notice.assert_called_once()
    app.put_text(app.prompt,'a red kite above the sea')
    with patch('app.simpledialog.askstring',return_value='Test'):
        app.save_profile()
        app.save_profile(True)
    win.update()
    assert app.profile.get()=='Test'
    app.seed.set('99')
    app.put_text(app.prompt,'temporary')
    app.prompts_menu.invoke(0)
    win.update()
    assert app.seed.get()=='99' and app.state()['prompt']==app.presets['Test']['prompt']
    app.profile_menu.invoke(1)
    win.update()
    assert app.seed.get()=='321' and app.profile.get()=='Test'
    with patch('app.messagebox.askyesno',return_value=True):
        app.delete_prompt_menu.invoke(0)
        app.delete_menu.invoke(0)
    assert 'Test' not in app.presets and 'Test' not in app.prompt_presets
    dialog=app.import_values(dict(seed=0,positive='a red scarf',negative='blur',size=(768,512),
                                  checkpoint='rev_1.2.2.safetensors'),Path('ComfyUI.png'),seed_only=False)
    win.update()
    snapshot(dialog,folder/'Dreamhild-PNG.png')
    next(w for w in widgets(dialog) if w.winfo_class()=='TButton' and w.cget('text')=='Übernehmen').invoke()
    win.update()
    assert app.seed.get()=='0' and app.model.get()==MODELS['rev'] and app.state()['prompt']=='a red scarf'
    app.model.set(MODELS['ponyrealism'])
    app.change_model()
    app.put_text(app.prompt,'')
    app.put_text(app.negative,'a temporary exclusion')
    app.seed.set('42')
    win.update()
    assert app.profile.get() == 'Eigene Einstellungen'
    app.profile_menu.invoke(0)
    win.update()
    assert app.state() == app.model_defaults() and app.profile.get() == 'Modellvorgabe'
    app.model.set(MODELS['pony'])
    app.change_model()
    app.profile.set('Modellvorgabe')
    app.apply_profile()
    from prompting import POSITIVE, NEGATIVE
    assert app.state()['prompt']==POSITIVE['pony'] and app.state()['negative']==NEGATIVE['pony']
    app.put_text(app.prompt,'(score_8_up:0.7), sea cliffs')
    app.put_text(app.negative,'')
    saved=app.state()
    app.model.set(MODELS['real']);app.change_model()
    assert 'score_' not in app.state()['prompt']
    app.model.set(MODELS['pony']);app.change_model()
    assert app.state()['prompt']==saved['prompt'] and app.state()['negative']==''
    # Exercise the normal submit path, holding the worker until both editors have changed.
    from contextlib import ExitStack
    from types import SimpleNamespace
    entered=threading.Event()
    release=threading.Event()
    rendered=[]
    fixture_path=folder.parent/'prompt-pair.png'
    Image.new('RGB',(1216,832)).save(fixture_path)
    def prepare(*args):
        entered.set()
        assert release.wait(5)
        return {'checkpoint':Path('fixture.safetensors')}
    def render(graph,recipe,*args):
        rendered.append((graph['3']['inputs']['text'],graph['4']['inputs']['text'],recipe['positive'],recipe['negative']))
        return fixture_path,0.1
    with ExitStack() as stack:
        for obj,attr,fn in [(app,'prepare',prepare),(app.engine,'start',lambda *args:None),
                            (app.engine,'render',render),(app,'persist',lambda:None),(app,'play_ready_sound',lambda:None)]:
            stack.enter_context(patch.object(obj,attr,fn))
        stack.enter_context(patch('app.messagebox.askyesno',return_value=True))
        app.seed.set('18446744073709551615');app.count.set('3')
        app.submit(False)
        assert app.busy and entered.wait(2)
        for field, tab, text in [(app.prompt,'Positiv','next positive'),(app.negative,'Negativ','next negative')]:
            app.prompt_tab.set(tab)
            app.switch_prompt()
            app.put_text(field,text)
            field.focus_force()
            win.update()
            menu = field.children['textmenu']
            with patch.object(menu, 'tk_popup') as posted:
                field.event_generate('<Button-3>', x=3, y=3)
                posted.assert_called_once()
                assert menu.entrycget(0,'state') == 'disabled'
                menu.invoke(3)
                field.event_generate('<Shift-F10>')
                assert posted.call_count == 2 and menu.entrycget(0,'state') == 'normal'
                menu.invoke(1)
                assert win.clipboard_get() == text
                menu.invoke(0)
                assert field.get('1.0','end-1c') == ''
                menu.invoke(2)
                assert field.get('1.0','end-1c') == text
        release.set()
        finish_job()
        assert rendered==[(saved['prompt'],'',saved['prompt'],'')]*3
        assert [base[1]['seed'] for base,_ in app.results]==[2**64-1,0,1]
        assert app.last_seed==1 and not app.busy
        assert app.state()['prompt']=='next positive' and app.state()['negative']=='next negative'
    app.restore(saved)
    assert app.state()==saved
    app.restore({'model':MODELS['semi11']})
    # Show the same base with two selectable processing results.
    recipe = dict(width=1216,height=832,seed=12,model='semi11')
    fixture = Image.new('RGB',(1216,832),'steelblue')
    app.accept_base((Path('base.png'),recipe,2.1),fixture)
    app.methodbox.current(2); app.method.set(PROCEDURES[2])
    win.update()
    assert app.scaling.winfo_ismapped() and app.apply.winfo_ismapped() and app.output_height()==2160
    app.accept_variant((Path('variant.png'),dict(recipe,method=PROCEDURES[2],upscaler='ultra'),3.1),fixture)
    app.refresh()
    assert app.history.current()==1 and str(app.history['state'])=='readonly'
    win.update()
    assert app.canvas.coords('handle')
    layer = app.canvas.photo
    photo_name = str(layer)
    app.canvas.nudge(0.1)
    win.update()
    assert str(app.canvas.photo)==photo_name and app.canvas.divider==0.6
    from types import SimpleNamespace
    center=SimpleNamespace(x=100,y=100,delta=120)
    app.canvas.wheel(center);win.update()
    assert app.canvas.zoom>1
    app.canvas.pan_start(center)
    app.canvas.pan_move(SimpleNamespace(x=116,y=106))
    win.update()
    app.fit_view();win.update()
    assert app.canvas.zoom==1 and not app.canvas.actual
    app.history.current(0)
    app.select_variant()
    assert app.variant is None and app.canvas.left is fixture
    app.methodbox.current(0); app.method.set(PROCEDURES[0])
    win.update()
    assert not app.apply.winfo_ismapped() and app.output_height()==0
    # Pure Upscale uses the displayed Hires result, not a resampled base.
    app.restore(dict(model=MODELS['dream'],method=PROCEDURES[1],size='768 × 512',height='2160 px Höhe'))
    base_recipe=dict(model='dream',width=768,height=512,seed=12,subject='sky',positive='sky',negative='')
    app.accept_base((Path('base.png'),base_recipe,1),Image.new('RGB',(768,512)))
    hires=folder/'hires-test.png'
    hires_image=Image.new('RGB',(1536,1024),'green')
    hires_image.save(hires)
    try:
        app.accept_variant((hires,dict(base_recipe,method=SD15_PIXEL,upscaler='ultra'),1),hires_image)
        win.update()
        assert app.scale_variant() and '3240 × 2160' in app.apply.cget('text')
        app.height.set('1080 px Höhe')
        assert app.scale_variant()
        app.method.set(SD15_LATENT)
        assert not app.scale_variant()
        app.method.set(PROCEDURES[1])
        app.up.set(UPSCALERS['ultra'])
        with TemporaryDirectory() as temp, ExitStack() as stack:
            stack.enter_context(patch('app.runtime_ready',return_value=True))
            stack.enter_context(patch('app.available_path',return_value=True))
            stack.enter_context(patch.object(app,'prepare',return_value={'ultra':Path('ultra.pth')}))
            stack.enter_context(patch.object(app.engine,'start'))
            stack.enter_context(patch.object(app.engine,'input',Path(temp)))
            render=stack.enter_context(patch.object(app.engine,'render',return_value=(Path('result.png'),1)))
            stack.enter_context(patch.object(app,'run',side_effect=lambda fn,**kw:fn(SimpleNamespace(status=lambda msg:None))))
            app.submit(True)
            graph,metadata=render.call_args.args[:2]
            assert metadata['source']==hires.name and (metadata['width'],metadata['height'])==hires_image.size
            assert graph['20']['inputs']['model_name']=='ultra.pth'
            assert all(v['class_type']!='KSampler' for v in graph.values())
    finally:
        hires.unlink(missing_ok=True)
    win.destroy()

if __name__ == '__main__':
    main()
