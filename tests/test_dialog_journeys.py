"""End-to-end interactions recovered from the 1.2 review, on isolated local data."""
import ctypes
import json
from pathlib import Path
import sys
import threading
import time
import tkinter as tk
from tempfile import TemporaryDirectory
from unittest import skipUnless
from unittest.mock import patch

from PIL import Image

from app import App
from builtin_presets import preset_key
from dreamhild_workflows import PROCEDURES
from offline import OfflineTestCase
from tk_helpers import destroy_root


@skipUnless(sys.platform == 'win32','Windows desktop regression scenarios from the 1.2 review')
class DialogJourneys(OfflineTestCase):
    def setUp(self):
        super().setUp()
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        for target in ('app.ROOT', 'prompt_assistant.ROOT'):
            self.enterContext(patch(target,self.folder))
        self.enterContext(patch('language._current','de'))
        self.enterContext(patch('app_dialogs.ActionDialog.wait_window',
                                side_effect=AssertionError('Unexpected modal dialog')))
        self.win = tk.Tk()
        self.addCleanup(destroy_root, self.win)
        self.callbacks = []
        self.win.report_callback_exception = lambda _, ex, tb: self.callbacks.append(ex)
        self.app = App(self.win)
        self.app.change_language('de')
        self.win.update()

    def tearDown(self):
        self.assertEqual(self.callbacks, [])
        super().tearDown()

    def test_translate_first_use_open_and_closed(self):
        check_editor_translation(self.app,self.win)

    def test_group_history_and_missing_base(self):
        check_open_group(self.app,self.win)

    def test_factory_and_same_named_user_files(self):
        self.win.geometry('1280x860+0+0')
        self.win.update()
        check_factory_presets(self.app,self.win,self.folder)

    def test_prompt_focus_after_cancellation_and_embedding_popup(self):
        check_cancel_prompt_focus(self.app,self.win)


def check_factory_presets(app, win, root):
    from builtin_presets import BUILTIN_PRESETS, BUILTIN_PROMPTS
    from language import tr
    from preset_files import change_file, load_files

    def select(name, *, custom=False):
        key=preset_key(name,custom=custom)
        menu,index=app.profile_menu.choices[key]
        menu.invoke(index)
        win.update()
        assert app.profile.get()==key

    assert app.profile.get()==preset_key('Standard')
    assert not app.presets and not app.prompt_presets
    assert app.state()==BUILTIN_PRESETS['Standard']
    for lang in ('de','en'):
        app.change_language(lang)
        win.update()
        assert app.prompts_menu.entrycget(0,'label') == tr('Prompt verbessern')
        assert app.prompts_menu.entrycget(1,'label') == tr('Prompt übersetzen')
        assert tuple(app.profile_menu.choices)==('Modellvorgabe',*(preset_key(n) for n in BUILTIN_PRESETS))
        for name,state in BUILTIN_PRESETS.items():
            menu,index=app.profile_menu.choices[preset_key(name)]
            assert menu.entrycget(index,'label')==tr(name)
            select(name)
            assert app.state()==state
            if name == 'StereoFine':
                assert not app.upbox.winfo_ismapped()
                assert app.final_box.instate(['!disabled'])
                assert app.final_box.cget('text') == 'SeedVR2 3B INT8'
            assert json.loads((root/'settings.json').read_text(encoding='utf-8'))['preset_selection']==preset_key(name)
        select('Standard')
        for name,pair in BUILTIN_PROMPTS.items():
            app.prompts_menu.invoke(tr(name))
            win.update()
            assert app.state()==dict(BUILTIN_PRESETS['Standard'],**pair)
        assert app.delete_menu.index('end') is None
        assert app.delete_prompt_menu.index('end') is None
        assert not load_files(root/'presets') and not load_files(root/'prompts')
    # Factory names cannot be created or removed through the custom-file actions.
    select('Standard')
    for prompt_only,name in ((False,'Standard'),(True,'Fuchsfrau')):
        with patch('app.messagebox.askstring',return_value=name), patch('app.messagebox.showinfo') as notice:
            app.save_profile(prompt_only)
            notice.assert_called_once()
        app.delete_profile(name,prompt_only)
    assert not load_files(root/'presets') and not load_files(root/'prompts')

    # Copy an edited factory preset and prompt as ordinary user files.
    select('Standard')
    app.seed.set('42')
    app.put_text(app.prompt,'my own prompt')
    win.update()
    assert app.profile.get()=='Eigene Einstellungen'
    with patch('app.messagebox.askstring',return_value='My copy'):
        app.save_profile()
        app.save_profile(True)
    win.update()
    assert app.profile.get()==preset_key('My copy',custom=True)
    own=app.state()
    assert load_files(root/'presets')=={'My copy':own}
    assert load_files(root/'prompts')=={'My copy':{'prompt':'my own prompt','negative':''}}
    select('Standard')
    select('My copy',custom=True)
    assert app.state()==own
    with patch('app.messagebox.askyesno', return_value=True):
        app.delete_menu.invoke('My copy')
        app.delete_prompt_menu.invoke('My copy')
    assert not load_files(root/'presets') and not load_files(root/'prompts')

    # A same-named imported file is neither overwritten nor hidden.
    imported=dict(BUILTIN_PRESETS['Standard'],seed='17',prompt='imported subject')
    custom_prompt={'prompt':'imported fox prompt','negative':'imported negative'}
    change_file(root/'presets','Standard',imported,existing=False)
    change_file(root/'prompts','Fuchsfrau',custom_prompt,existing=False)
    app.presets.update(load_files(root/'presets'))
    app.prompt_presets.update(load_files(root/'prompts'))
    for lang,preset_label in (
        ('de','Standard (eigenes Preset)'),
        ('en','Standard (custom preset)'),
    ):
        app.change_language(lang)
        app.fill_profile_menu()
        select('Standard')
        assert app.state()==BUILTIN_PRESETS['Standard']
        menu,index=app.profile_menu.choices[preset_key('Standard',custom=True)]
        assert menu.entrycget(index,'label')==preset_label
        select('Standard',custom=True)
        assert app.state()==imported
        # German filenames are not translated when they are user-owned.
        actual_prompt_label='Fuchsfrau (eigener Prompt)' if lang=='de' else 'Fuchsfrau'
        app.prompts_menu.invoke(actual_prompt_label)
        assert app.state()==dict(imported,**custom_prompt)
        app.prompts_menu.invoke(tr('Fuchsfrau'))
        assert app.state()==dict(imported,**BUILTIN_PROMPTS['Fuchsfrau'])
        assert load_files(root/'presets')=={'Standard':imported}
        assert load_files(root/'prompts')=={'Fuchsfrau':custom_prompt}
    with patch('app.messagebox.askyesno',return_value=True):
        app.delete_menu.invoke('Standard')
        app.delete_prompt_menu.invoke('Fuchsfrau')
    select('Standard')
    assert not load_files(root/'presets') and not load_files(root/'prompts')



def check_editor_translation(app, win):
    from language import tr
    original_state = app.state()
    original_tab = app.prompt_tab.get()
    source = 'Nebel'
    app.set_prompt_pair(source, 'watermark')
    before = app.state()
    assert app.assistant is None
    mapped = []
    binding = win.bind_all('<Map>', lambda event: mapped.append(event.widget), add='+')
    with (patch.object(app,'assistant_device','CPU'),
          patch('prompt_assistant.inspect_files',return_value={}),
          patch.object(app.assistant_runtime,'running_server',return_value=Path('server')),
          patch('prompt_assistant.complete',return_value=['fog']) as completion,
          patch.object(app,'submit') as submit):
        for state in ('first use', 'open', 'closed again'):
            if state == 'open':
                app.open_assistant()
                win.update()
                assert app.assistant.winfo_viewable()
            if state == 'closed again':
                app.assistant.close()
                win.update()
            app.set_prompt_pair(source, 'watermark')
            mapped.clear()
            app.prompts_menu.invoke(tr('Prompt übersetzen'))
            assistant = app.assistant
            assert assistant.working and app.state() == before
            deadline = time.monotonic() + 8
            while assistant.working and time.monotonic() < deadline:
                win.update()
                time.sleep(.01)
            win.update()
            assert not assistant.working, app.status.get()
            assert assistant not in mapped, state
            assert bool(assistant.winfo_viewable()) == (state == 'open'), state
            assert app.state() == dict(before, prompt='fog')
            assert app.prompt_tab.get() == 'Positiv'
            assert not (assistant.messages or assistant.drafts or assistant.turns)
            assert app.status.get() == tr('Prompt übersetzt.')
        assert completion.call_count == 3
        assert completion.call_args.kwargs['translations'] == [source]
        assert completion.call_args.kwargs['force_translation'] is True
        assert completion.call_args.kwargs['system_prompt'] == ''
        assert completion.call_args.args[2] == []
        submit.assert_not_called()
    win._unbind(('bind', 'all', '<Map>'), binding)
    assistant.shutdown()
    app.assistant = None
    app.restore(original_state)
    app.prompt_tab.set(original_tab)
    app.switch_prompt()



def check_cancel_prompt_focus(app, win):
    from storage import check
    from language import tr
    user=ctypes.windll.user32
    win.lift()
    win.focus_force()  # Activate the test window once, never the individual editors.
    win.update()

    def wait_for(condition, message):
        deadline=time.monotonic()+3
        while time.monotonic()<deadline:
            win.update()
            if condition():
                return
            time.sleep(.02)
        raise AssertionError((message,win.focus_get(),win.grab_current()))

    def click(widget,point=None):
        win.update()
        x,y=point or (widget.winfo_rootx()+widget.winfo_width()//2,
                      widget.winfo_rooty()+widget.winfo_height()//2)
        assert win.winfo_containing(x,y) is widget, (widget,win.winfo_containing(x,y))
        assert user.SetCursorPos(x,y)
        user.mouse_event(0x0002,0,0,0,0)  # left button down
        win.update()
        user.mouse_event(0x0004,0,0,0,0)  # left button up
        # Pump native events rather than invoking a Tk button command.
        until=time.monotonic()+.08
        while time.monotonic()<until:
            win.update()
            time.sleep(.01)

    def click_and_type(field, tab):
        click(app.prompt_tabs[tab])
        wait_for(lambda:app.prompt_tab.get()==tab,tab)
        assert field.winfo_ismapped()
        assert not (app.prompt if field is app.negative else app.negative).winfo_ismapped()
        click(field)
        wait_for(lambda:win.focus_get() is field, f'{tab}: editor focus')
        before=field.get('1.0','end-1c')
        field.tag_remove('sel','1.0','end')
        field.mark_set('insert','end-1c')
        user.keybd_event(0x41,0,0,0)
        user.keybd_event(0x41,0,2,0)
        wait_for(lambda:field.get('1.0','end-1c').lower()==before.lower()+'a', f'{tab}: keyboard input')

    for iteration in range(3):
        gate=threading.Event()
        def work(_store):
            assert gate.wait(30)
            check(app.cancel)
        app.run(work)
        try:
            click_and_type(app.prompt,'Positiv')
            click(app.start)
            wait_for(lambda:app.busy and app.cancel.is_set(),'Cancel button')
            for _ in range(500):
                app.events.put(('node_status',('stale status',50)))
                app.events.put(('preview',(Image.new('RGB',(16,16)),(768,512))))
            click_and_type(app.prompt,'Positiv')
            click_and_type(app.negative,'Negativ')
            assert app.status.get()==tr('Abbruch läuft …')
        finally:
            gate.set()
        wait_for(lambda:not app.busy,'Cancellation completion')
        assert app.status.get()==tr('Gestoppt')
        # The first click after the stop must work; no forced window/field focus.
        click_and_type(app.negative,'Negativ')
        click_and_type(app.prompt,'Positiv')
        click(app.view_title)
        wait_for(lambda:win.focus_get() is win,'Release focus outside prompt')
        click_and_type(app.prompt,'Positiv')
        print(f'Native mouse/keyboard cancellation cycle {iteration+1} passed.')

    # DreamShaper's embedding popup is the other potential source of lost
    # prompt focus. Moving between its rows must not close it, but moving
    # outside must dismiss it without requiring/consuming another click.
    from dreamhild_workflows import MODELS
    app.model.set(MODELS['dream'])
    app.change_model()
    win.geometry(f'{min(1280,win.maxsize()[0])}x{min(860,win.maxsize()[1])}+0+0')
    win.update()
    picker=app.embeddings
    click(picker.button)
    wait_for(lambda:picker.popup is not None,'Open embeddings')
    assert win.grab_current() is None
    popup=picker.popup
    assert popup.winfo_toplevel() is win
    for hint in tuple(picker.item_hints.values()):
        row=hint.control
        user.SetCursorPos(row.winfo_rootx()+row.winfo_width()//2,row.winfo_rooty()+row.winfo_height()//2)
        until=time.monotonic()+.30
        while time.monotonic()<until:
            win.update()
            time.sleep(.01)
        assert picker.popup is popup
    user.SetCursorPos(app.view_title.winfo_rootx()+3,app.view_title.winfo_rooty()+3)
    wait_for(lambda:picker.popup is None,'Embedding mouse-leave dismissal')
    click(picker.button)
    wait_for(lambda:picker.popup is not None,'Reopen embeddings')
    assert win.grab_current() is None
    # Click an unobscured part of the positive editor immediately, before
    # the leave timer could run. The same click must acquire the editor focus.
    field=app.prompt
    points=[(field.winfo_rootx()+x,field.winfo_rooty()+y)
            for x in (8,field.winfo_width()//2,field.winfo_width()-8)
            for y in (8,field.winfo_height()//2,field.winfo_height()-8)]
    point=next(p for p in points if win.winfo_containing(*p) is field)
    click(field,point)
    wait_for(lambda:picker.popup is None and win.focus_get() is field,'First click from embeddings into prompt')
    before=field.get('1.0','end-1c')
    field.tag_remove('sel','1.0','end')
    field.mark_set('insert','end-1c')
    user.keybd_event(0x41,0,0,0)
    user.keybd_event(0x41,0,2,0)
    wait_for(lambda:field.get('1.0','end-1c').lower()==before.lower()+'a','Typing after embedding dismissal')
    click(picker.button)
    wait_for(lambda:picker.popup is not None,'Open embeddings for Escape')
    user.keybd_event(0x1b,0,0,0)
    user.keybd_event(0x1b,0,2,0)
    wait_for(lambda:picker.popup is None,'Embedding Escape dismissal')
    print('Embedding popup native hover dismissal and first-click prompt input passed.')


def check_open_group(app, win):
    from language import tr
    from test_groups import make_base, make_variant
    from dreamhild_workflows import SD15_PIXEL
    with TemporaryDirectory() as tmp:
        base = make_base(Path(tmp))
        hires = make_variant(base,method=SD15_PIXEL,upscaler='ultra')
        final = make_variant(base,method=PROCEDURES[1],upscaler='seedvr7')
        next_base = make_base(Path(tmp),seed=71)
        for path,selected in ((base,0),(final,2),(hires,1)):
            with patch('app.filedialog.askopenfilename',return_value=str(path)):
                app.open_base()
            win.update()
            assert app.base[0]==base and app.history.current()==selected
            assert len(app.results)==3 and app.seed.get()=='11'
            assert app.canvas.left is app.base_image and app.canvas.right is app.variant_image
            assert (app.variant[0] if app.variant else app.base[0])==path
        app.method.set(PROCEDURES[1])
        assert app.scale_variant()
        app.prev_button.invoke()
        assert app.history.current()==0 and app.variant is None
        app.next_button.invoke()
        assert app.history.current()==1 and app.variant[0]==hires
        app.history.current(2)
        app.select_variant()
        assert app.variant[0]==final and app.next_button.instate(['disabled'])
        # In a previous job's results when the next single generation finishes.
        app.busy=True
        app.seed.set('')
        app.seed_button.invoke()
        assert app.seed.get()=='11'
        app.move_result(-1)
        assert not app.follow_latest
        app.canvas.set_zoom(True)
        recipe=dict(app.base[1],seed=71,variation=1,variation_count=1)
        app.accept_base((next_base,recipe,1),app.base_image)
        assert len(app.results)==1 and app.history.current()==0 and app.base[0]==next_base
        assert app.variant is None and app.canvas.actual
        app.busy=False
        app.job_source=None
        app.refresh()
        assert app.prev_button.instate(['disabled']) and app.next_button.instate(['disabled'])
        assert app.history.instate(['disabled'])
        base.unlink()
        for language in ('de','en'):
            app.change_language(language)
            with patch('app.filedialog.askopenfilename',return_value=str(final)), \
                    patch.object(app,'import_values',side_effect=AssertionError('Variant imported as settings')):
                app.open_base()
            win.update()
            assert app.single_upscale() and app.base[0]==final
            assert app.history.current()==0 and len(app.results)==1
            assert app.canvas.left is app.base_image and app.variant is None
            assert app.apply.instate(['disabled']) and app.seed_button.instate(['disabled'])
            assert app.start.cget('text')==tr('Skalieren')
