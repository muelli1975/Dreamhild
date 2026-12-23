"""Capture and check the real Windows UI at desktop and compact sizes."""
import gc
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
from builtin_presets import preset_key
import upscale_sizes
from dreamhild_workflows import SIGNATURE, ULTIMATE, BASE_METHODS, DISTILLED, LATENT_TWO_PASS, METHOD_NAMES, PROCEDURES, SIZES, method_groups


def window_icon(window):
    user = ctypes.windll.user32
    hwnd = int(str(window.tk.call('wm', 'frame', window)), 0)
    query = user.SendMessageW
    query.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    query.restype = ctypes.c_ssize_t
    get_class = user.GetClassLongPtrW
    get_class.argtypes = [wintypes.HWND, ctypes.c_int]
    get_class.restype = ctypes.c_size_t
    import struct
    icon = query(hwnd, 0x7f, 1, 0) or get_class(hwnd, -14)
    assert icon, window
    # Tk may load the same ICO into separate native handles for each window.
    gdi = ctypes.windll.gdi32
    handle = wintypes.HANDLE
    def function(dll, name, args, restype):
        f = getattr(dll, name)
        f.argtypes, f.restype = args, restype
        return f
    create_dc = function(gdi, 'CreateCompatibleDC', [handle], handle)
    create_bmp = function(gdi, 'CreateDIBSection', [handle,ctypes.c_void_p,wintypes.UINT,
                          ctypes.POINTER(ctypes.c_void_p),handle,wintypes.DWORD], handle)
    select = function(gdi, 'SelectObject', [handle,handle], handle)
    draw = function(user, 'DrawIconEx', [handle,ctypes.c_int,ctypes.c_int,handle,ctypes.c_int,
                    ctypes.c_int,wintypes.UINT,handle,wintypes.UINT], wintypes.BOOL)
    dc = create_dc(None)
    header = ctypes.create_string_buffer(struct.pack('<IiiHHIIiiII',40,32,-32,1,32,0,0,0,0,0,0))
    data = ctypes.c_void_p()
    bitmap = create_bmp(dc, header, 0, ctypes.byref(data), None, 0)
    assert dc and bitmap and data.value
    old = select(dc, bitmap)
    try:
        ctypes.memset(data, 0, 32*32*4)
        assert draw(dc,0,0,icon,32,32,0,None,3)
        gdi.GdiFlush()
        pixels = ctypes.string_at(data, 32*32*4)
        assert any(pixels)
        return pixels
    finally:
        select(dc, old)
        function(gdi, 'DeleteObject', [handle], wintypes.BOOL)(bitmap)
        function(gdi, 'DeleteDC', [handle], wintypes.BOOL)(dc)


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


def check_menu_text(box, name):
    # A stretched button with a positive width can still truncate the label.
    # Compare against an unconstrained button using the active Windows theme.
    from tkinter import ttk
    assert box.cget('text') == name
    assert int(str(box.cget('width')) or 0) <= 0, (name, box.cget('width'))
    probe = ttk.Menubutton(box.master, text=name, style=box.cget('style'))
    try:
        assert box.winfo_width() >= probe.winfo_reqwidth(), (name, box.winfo_width(), probe.winfo_reqwidth())
    finally:
        probe.destroy()


def check_method_menu(app, win, sizes, folder):
    from dreamhild_workflows import MODELS, LCM_PIXEL, LCM_METHODS, target_size
    from language import tr
    from theme import GOLD
    from dreamhild_workflows import LATENT, TURBO, WORK_SIZE, SD15_LATENT, hires_size
    original = app.state()
    original_lang = app.language
    original_geometry = win.geometry()
    for lang in ('de', 'en'):
        app.change_language(lang)
        for width, height, name in (sizes[0],sizes[-1]):
            win.geometry(f'{width}x{height}+0+0')
            win.update()
            opener, importer = app.open_image_button, app.png_settings_button
            assert importer.cget('text') == tr('Einstellungen aus PNG …')
            assert opener.winfo_rootx() + opener.winfo_width() <= importer.winfo_rootx()
            assert opener.winfo_rooty() == importer.winfo_rooty()
            assert importer.winfo_rootx() + importer.winfo_width() <= win.winfo_rootx() + win.winfo_width()
            assert importer.winfo_width() == importer.winfo_reqwidth()
            with patch('app.filedialog.askopenfilename',return_value='') as choose:
                importer.invoke()
                assert choose.call_args.kwargs['title'] == tr('Einstellungen aus PNG …')
            for key, label in MODELS.items():
                app.restore(dict(model=label,method=PROCEDURES[0]))
                win.update()
                menu = app.method_menu
                available = key not in DISTILLED
                assert bool(app.detail_check.winfo_ismapped()) == available
                assert bool(app.feet_check.winfo_ismapped()) == available
                if available:
                    assert app.detail_check.cget('text') == tr('Gesichter und Hände verfeinern')
                    assert not app.detail.get()
                    app.detail_check.toggle()
                    assert app.state()['detail'] is True
                    app.detail_check.toggle()
                    assert 'detail' not in app.state()
                    assert app.feet_check.cget('text') == tr('Füße verfeinern')
                    app.feet_check.toggle()
                    assert app.state()['feet'] and 'detail' not in app.state()
                    assert tr('Base speichert das Grundbild und eine verfeinerte Variante in gleicher Größe.') in app.detail_tooltip('feet')
                    app.feet_check.toggle()
                    assert 'feet' not in app.state()
                assert str(menu.cget('disabledforeground')) == GOLD
                index = 0
                for heading, choices in method_groups(key):
                    if heading is not None:
                        assert menu.type(index) == 'command'
                        assert menu.entrycget(index,'state') == 'disabled'
                        assert menu.entrycget(index,'label') == tr(heading)
                        index += 1
                    for method in choices:
                        assert menu.type(index) == 'radiobutton'
                        assert menu.entrycget(index,'label') == tr(METHOD_NAMES[method])
                        assert menu.entrycget(index,'value') == method
                        menu.invoke(index)
                        win.update_idletasks()
                        assert app.method.get() == method and app.state()['method'] == method
                        assert bool(app.prompt_tabs['Negativ'].winfo_ismapped()) == (available and method not in LCM_METHODS)
                        app.height.set('2160 px Höhe')
                        base_size = tuple(map(int,app.format.get().split(' × ')))
                        output = base_size if method in BASE_METHODS else target_size(*base_size,2160)
                        assert app.summary.get() == tr('Ausgabe  {} × {} px',*output), (key,method,lang)
                        if method in (LATENT,LATENT_TWO_PASS,TURBO):
                            assert app.final_label.cget('text') == tr('Ausgabe-Upscaler')
                            app.up.set('4× UltraSharp')
                            app.final_up.set('4× ClearRealityV1')
                            selected = app.final_up.get()
                            app.height.set(WORK_SIZE)
                            assert app.final_box.instate(['disabled']) and app.final_box.cget('text') == tr('Direkt speichern')
                            app.height.set('2160 px Höhe')
                            working_height = hires_size(method,*base_size)[1]
                            if working_height < 2160:
                                assert app.final_box.instate(['!disabled']) and app.final_box.cget('text') == selected
                                assert selected in app.method_hint(method)
                            assert app.final_up.get() == selected
                        check_menu_text(app.methodbox,tr(METHOD_NAMES[method]))
                        if method not in BASE_METHODS:
                            assert tuple(app.size_menu.choices)[:len(upscale_sizes.CHOICES)] == upscale_sizes.CHOICES
                            app.height.set(upscale_sizes.QHD)
                            assert app.output_height() == 1440
                            app.height.set(upscale_sizes.UHD_8K)
                            assert app.output_height() == 4320
                            app.height.set(upscale_sizes.UHD)
                        if method in (ULTIMATE, SIGNATURE):
                            assert bool(app.upbox.winfo_ismapped()) == (method == ULTIMATE)
                            app.height.set(WORK_SIZE)
                            assert app.final_box.instate(['disabled'])
                            assert app.final_box.cget('text') == tr('Direkt speichern')
                            app.height.set(upscale_sizes.UHD_8K)
                            assert app.final_box.instate(['!disabled'])
                            if method == ULTIMATE:
                                assert app.up_label.cget('text') == tr('Hires-Upscaler')
                                previous = app.up.get()
                                option, idx = app.up_menu.choices['SeedVR2 3B INT8']
                                option.invoke(idx)
                                assert app.upbox.cget('text') == 'SeedVR2 3B INT8'
                                assert app.up.get() in app.method_hint(ULTIMATE)
                                app.up.set(previous)
                            else:
                                assert 'Siax' in app.method_hint(SIGNATURE)
                            app.height.set(upscale_sizes.UHD)
                        if method == PROCEDURES[2]:
                            assert app.up_label.cget('text') == tr('Hires-Upscaler')
                            assert app.final_label.cget('text') == tr('Ausgabe-Upscaler')
                            for choice, expected in ((upscale_sizes.QHD,'Lanczos'),
                                                     (upscale_sizes.UHD,tr('Direkt speichern')),
                                                     (upscale_sizes.UHD_8K,app.final_up.get())):
                                app.height.set(choice)
                                assert app.upbox.instate(['!disabled'])
                                assert app.final_box.instate(['!disabled' if choice == upscale_sizes.UHD_8K else 'disabled'])
                                assert app.final_box.cget('text') == expected
                            app.height.set(upscale_sizes.UHD)
                        index += 1
                assert menu.index('end') == index-1
                if key in ('dream','jug','z'):
                    # Let Windows process paint events after rapid programmatic model
                    # changes; popup rows are checked above without posting a blocking menu.
                    win.update()
                    time.sleep(.15)
                    win.update()
                    snapshot(win,folder/f'Dreamhild-method-{key}-{lang}-{width}.png')
            app.restore(dict(model=MODELS['dream'],method=PROCEDURES[0]))
            app.defaults_button.invoke()
            win.update()
            from tkinter import ttk
            from theme import DISABLED, GOLD_LIGHT
            reset = app.defaults_button
            style = ttk.Style(win)
            def reset_color():
                return style.lookup(reset.cget('style'), 'foreground', reset.state())
            assert reset.instate(['disabled']) and reset_color() == DISABLED
            app.put_text(app.negative,'a retained negative prompt')
            for method in LCM_METHODS:
                app.prompt_tabs['Negativ'].invoke()
                app.method.set(method)
                win.update()
                assert app.prompt_tab.get() == 'Positiv' and app.prompt.winfo_ismapped()
                assert not app.prompt_tabs['Negativ'].winfo_ismapped() and not app.negative.winfo_ismapped()
                assert reset.instate(['!disabled']) and reset_color() == GOLD_LIGHT
                app.method.set(PROCEDURES[0])
                win.update()
                app.prompt_tabs['Negativ'].invoke()
                assert app.negative.get('1.0','end-1c') == 'a retained negative prompt'
            reset.invoke()
            win.update()
            assert reset.instate(['disabled']) and reset_color() == DISABLED
            app.restore(dict(model=MODELS['dream'],method=LCM_PIXEL))
            win.update()
            assert not app.prompt_tabs['Negativ'].winfo_ismapped()
            app.restore(dict(model=MODELS['z']))
            assert app.method.get() == PROCEDURES[0]
            assert tuple(app.method_menu.choices) == PROCEDURES[:2]
    app.restore(dict(model=MODELS['jug'],size='1216 × 832',method=LATENT,height='1080 px Höhe'))
    assert app.final_box.instate(['disabled']) and app.final_box.cget('text') == 'Lanczos'
    # Only the smaller source needs an output upscaler at the same target height.
    app.restore(dict(model=MODELS['dream'],size='512 × 768',method=SD15_LATENT,height='1080 px Höhe'))
    assert app.final_box.instate(['disabled'])
    with patch.object(app,'base',(None,dict(model='dream'),0)), patch.object(app,'base_image',Image.new('RGB',(768,512))):
        app.refresh()
        assert app.final_box.instate(['!disabled']) and app.final_box.cget('text') == app.final_up.get()
    app.change_language(original_lang)
    app.restore(original)
    win.geometry(original_geometry)
    win.update()


def main():
    with (TemporaryDirectory() as temp, patch('app.ROOT', Path(temp)),
          patch('prompt_assistant.ROOT', Path(temp)),
          patch('app_dialogs.ActionDialog.wait_window', side_effect=AssertionError('Unexpected modal dialog'))):
        if '--method-menu-only' in sys.argv or '--preset-menu-only' in sys.argv:
            win = tk.Tk()
            app = App(win)
            win.update()
            max_w,max_h = win.maxsize()
            min_w,_ = win.minsize()
            sizes=[(min(1280,max_w),min(860,max_h),'normal'),(min_w,555,'kompakt')]
            folder=Path('work/ui')
            folder.mkdir(parents=True,exist_ok=True)
            if '--preset-menu-only' in sys.argv:
                check_factory_presets(app,win,sizes,folder,Path(temp))
                check_cancel_prompt_focus(app,win)
                check_editor_translation(app,win)
            else:
                check_method_menu(app,win,sizes,folder)
                original = app.state()
                menu, index = app.profile_menu.choices[preset_key('StereoFine')]
                menu.invoke(index)
                win.update()
                assert app.profile.get() == preset_key('StereoFine')
                assert not app.upbox.winfo_ismapped()
                assert app.final_box.instate(['!disabled']) and app.final_box.cget('text') == 'SeedVR2 3B INT8'
                app.restore(original)
                win.update()
                from language import tr
                source = Path(temp)/'single.webp'
                Image.new('RGB',(480,320),'green').save(source)
                with patch('app.filedialog.askopenfilename',return_value=str(source)):
                    app.open_base()
                app.height.set(upscale_sizes.SHORT)
                for edge, label in ((240,'Lanczos'),(320,tr('Direkt speichern')),(720,app.final_up.get())):
                    app.side_pixels.set(str(edge))
                    win.update()
                    assert app.start.instate(['!disabled']) and app.upbox.cget('text')==label
                    assert app.upbox.instate(['!disabled' if edge>320 else 'disabled'])
                app.height.set(upscale_sizes.DOUBLE)
                win.update()
                assert app.single_upscale() and app.base[0] == source
                with patch('app.messagebox.showinfo') as show_info:
                    app.info_button.invoke()
                    assert show_info.call_args.args[0] == tr('Bildinformationen')
                    assert 'single.webp' in show_info.call_args.args[1] and '480 × 320' in show_info.call_args.args[1]
                assert app.start.cget('text') == tr('Skalieren')
                assert app.upscale_size() == (960,640)
                with patch.object(app,'submit') as submit:
                    app.start.invoke()
                    submit.assert_called_once_with(True)
            from language import tr
            from builtin_presets import BUILTIN_PRESETS
            from app import DEFAULT_COMPUTE
            from dreamhild_workflows import MODELS, UPSCALERS
            from PIL.PngImagePlugin import PngInfo
            from tkinter import ttk
            def accept(dialog):
                def apply_in(parent):
                    for child in parent.winfo_children():
                        if isinstance(child,ttk.Button) and child.cget('text')==tr('Übernehmen'):
                            child.invoke()
                            return True
                        if apply_in(child):
                            return True
                    return False
                assert apply_in(dialog)
            app.up.set(UPSCALERS['clear'])
            accept(app.import_values(dict(source_image='original.png',upscale_file='4x-UltraSharp.pth',output_height=2160),Path(temp)/'upscale.png'))
            assert app.method.get()==PROCEDURES[1] and app.height.get()==upscale_sizes.UHD and app.final_up.get()==UPSCALERS['ultra'] and app.up.get()==UPSCALERS['clear']
            source = Path(temp)/'forge.png'
            info = PngInfo()
            info.add_text('parameters','test forest\nNegative prompt: watermark\nSteps: 10, Seed: 2389646220, Model: photon_v1, Model hash: ec41bd2a82, Size: 768x512')
            Image.new('RGB',(768,512)).save(source,pnginfo=info)
            with patch('app.filedialog.askopenfilename',return_value=str(source)):
                dialog = app.import_png_settings()
            checks = {box.cget('text'): box for box in dialog.winfo_children()[0].winfo_children()
                      if isinstance(box,ctk.CTkCheckBox)}
            assert set(checks) == {MODELS['photon'],tr('Grundgröße')+' · 768 × 512',
                                   'Seed · 2389646220',tr('Positiv'),tr('Negativ')}
            assert all(box.get() for box in checks.values())
            checks[tr('Negativ')].toggle()
            app.put_text(app.negative,'keep this')
            accept(dialog)
            assert app.model.get()==MODELS['photon'] and app.seed.get()=='2389646220'
            assert app.state()['prompt']=='test forest' and app.state()['negative']=='keep this'
            assert app.format.get()=='768 × 512'
            app.seed.set('8123')
            app.settings['processing_by_compute'] = {'CPU': {'method': ULTIMATE}, 'gpu': {'method': SIGNATURE}}
            assert app.persist()
            settings = Path(temp) / 'settings.json'
            session = Path(temp) / 'chat.json'
            session.write_text('{"turns":[],"messages":[],"drafts":[],"entry":"previous chat"}', encoding='utf-8')
            saved_session = session.read_bytes()
            completed = []
            def dismiss(dialog, window=None):
                assert window is None or window is dialog
                cancel = dialog.initial_focus
                reset = cancel.master.children['accept']
                assert (dialog.title(), cancel.cget('text'), reset.cget('text')) == labels
                if action == 'close':
                    dialog.tk.call(dialog.protocol('WM_DELETE_WINDOW'))
                elif action == 'escape':
                    reset.focus_force()
                    dialog.update()
                    reset.event_generate('<Escape>')
                elif action == 'enter':
                    cancel.focus_force()
                    dialog.update()
                    cancel.event_generate('<Return>')
                else:
                    (reset if action == 'reset' else cancel).invoke()
                assert not dialog.winfo_exists()
                completed.append((language, action))

            for language, labels in [('de', ('Alle Einstellungen zurücksetzen?', 'Abbrechen', 'Alles zurücksetzen')),
                                     ('en', ('Reset all settings?', 'Cancel', 'Reset all'))]:
                app.change_language(language)
                saved = settings.read_bytes()
                for action in ('cancel', 'escape', 'close', 'enter'):
                    with patch('app_dialogs.ActionDialog.wait_window', dismiss):
                        app.profile_menu.invoke('end')
                    assert completed[-1:] == [(language, action)]
                    assert settings.read_bytes() == saved and app.seed.get() == '8123'
                    assert session.read_bytes() == saved_session
            action = 'reset'
            with patch('app_dialogs.ActionDialog.wait_window', dismiss):
                app.profile_menu.invoke('end')
            assert app.restart_requested and not settings.exists() and not session.exists()
            win = tk.Tk()
            fresh = App(win)
            assert fresh.state() == BUILTIN_PRESETS['Standard']
            assert fresh.active_compute == DEFAULT_COMPUTE and fresh.look_controls.look().strength == 100
            assert 'processing_by_compute' not in fresh.settings
            fresh.close()
        else:
            check_interface()


def check_factory_presets(app, win, sizes, folder, root):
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
        for width,height,layout in sizes:
            win.geometry(f'{width}x{height}+0+0')
            win.update()
            check_menu_text(app.profilebox, 'Presets')
            check_menu_text(app.prompts_button, 'Prompt')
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
            snapshot(win,folder/f'Dreamhild-presets-{lang}-{layout}.png')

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
    print('Factory and custom presets and prompts passed in both languages and sizes.')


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
    print('Explicit prompt translation menu, source isolation and application passed.')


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


def check_interface():
    from titlebar import set_program_icon
    win = tk.Tk()
    set_program_icon(win)
    app = App(win)
    app.change_language('de')
    folder = Path('work/ui')
    folder.mkdir(parents=True,exist_ok=True)
    win.update()
    max_w,max_h=win.maxsize()
    min_w,min_h=win.minsize()
    assert min_w >= min(950,win.winfo_screenwidth()-40)
    assert min_h == min(480,win.winfo_screenheight()-95)
    sizes = [(min(1280,max_w),min(860,max_h),'Dreamhild-Startgroesse'),
             (max(min_w,980),670,'Dreamhild'),(min_w,555,'Dreamhild-kompakt')]
    def panel_geometry():
        widgets=(app.canvas, app.navigation, app.detail_line, app.look_controls.frame)
        assert all(w.winfo_ismapped() for w in widgets)
        return tuple((w.winfo_x(),w.winfo_y(),w.winfo_width(),w.winfo_height()) for w in widgets)
    empty_geometry={}
    win.update_idletasks()
    variant_button_size = app.apply.winfo_width(), app.apply.winfo_height()
    from tkinter import ttk
    reference = ttk.Button(app.navigation, style=app.apply.cget('style'), width=-1)
    from language import tr
    for lang in ('de', 'en'):
        app.change_language(lang)
        for label in ('Variante berechnen · {} × {}', 'Variante verkleinern · {} × {}', 'Variante vergrößern · {} × {}'):
            caption = tr(label, 16384, 1000)
            reference.configure(text=caption)
            app.apply.configure(text=caption)
            win.update_idletasks()
            assert (app.apply.winfo_width(), app.apply.winfo_height()) == variant_button_size
            assert reference.winfo_reqwidth() <= app.apply.winfo_width()
    reference.destroy()
    app.change_language('de')
    for width,height,name in sizes:
        win.geometry(f'{width}x{height}+0+0')
        win.update()
        assert (win.winfo_width(),win.winfo_height()) == (width,height)
        assert not win.cget('menu')
        assert app.start.winfo_ismapped() and not app.scaling.winfo_ismapped()
        assert app.start.cget('text')=='Start'
        assert app.prev_button.winfo_rootx() < app.next_button.winfo_rootx()
        assert app.apply.winfo_rootx() == app.next_button.winfo_rootx() + app.next_button.winfo_width() + 4
        assert app.apply.winfo_rooty() == app.next_button.winfo_rooty()
        assert app.apply.winfo_rootx() + app.apply.winfo_width() <= app.navigation.winfo_rootx() + app.navigation.winfo_width()
        empty_geometry[width,height]=panel_geometry()
        assert not app.history.get() and not app.caption.get()
        look=app.look_controls
        for widget in (app.prev_button,app.next_button,app.history,app.info_button,app.zoom_button,app.fit_button,
                       app.apply,look.choose,look.save_button):
            assert widget.winfo_ismapped() and widget.instate(['disabled']),widget
        for widget in (look.check,look.keep_check,look.slider):
            assert widget.winfo_ismapped() and widget.cget('state')=='disabled',widget
        for widget in (app.start, app.methodbox, app.progress, app.profilebox,app.defaults_button,app.preload_button):
            x = widget.winfo_rootx()-win.winfo_rootx()
            y = widget.winfo_rooty()-win.winfo_rooty()
            assert 0 <= x < x+widget.winfo_width() <= width and 0 <= y < y+widget.winfo_height() <= height, (widget,x,y,width,height)
        ratios = ('~3:2','~2:3','1:1','~5:4','~4:5','~16:9','~9:16','2.40:1','1:2.40')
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
        ('en', 'Base size', 'Variations per image', 'Output size'),
        ('de', 'Grundgröße', 'Varianten pro Bild', 'Zielgröße'),
    ]:
        app.change_language(language)
        app.method.set(PROCEDURES[1])
        win.update()
        assert app.prompt.winfo_ismapped() and app.prompt.winfo_height() >= app.prompt.winfo_reqheight()
        assert app.defaults_button.cget('text')==('Auf Modellvorgabe zurücksetzen' if language=='de' else 'Reset to model defaults')
        for action in (app.preload_button,app.defaults_button):
            assert action.winfo_width()>=action.winfo_reqwidth()
        assert app.defaults_button.winfo_rootx()+app.defaults_button.winfo_width()<app.preload_button.winfo_rootx()
        for title, field in [(size_label, app.formatbox), (count_label, app.countbox),
                             ('Upscaler', app.upbox), (target_label, app.size_button)]:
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
            assert abs(popup.winfo_rootx() - (x+14)) <= 2
            assert abs(popup.winfo_rooty() - y - 18) <= 2
        app.up_hints.hide()
        # A selection close to the right and bottom edges opens its hint on the left.
        with (patch.object(app.methodbox,'winfo_rootx',return_value=800),
              patch.object(app.methodbox,'winfo_pointerxy',return_value=(805,699)),
              patch('model_hints.pointer_work_area',return_value=(0,0,860,700))):
            app.method_hints.hide()
            app.method_hints.key=app.method.get()
            app.method_hints.show()
            win.update()
            popup=app.method_hints.window
            assert abs(popup.winfo_rootx()+popup.winfo_width()-791)<=2
            assert abs(popup.winfo_rooty()+popup.winfo_height()-681)<=2
            app.method_hints.hide()
        snapshot(win,folder/('Dreamhild-Layout-'+language+'.png'))
        app.method.set(LATENT_TWO_PASS)
        for width,height,name in (sizes[0],sizes[-1]):
            win.geometry(f'{width}x{height}+0+0')
            win.update()
            check_menu_text(app.methodbox, 'Hires Fix · Latent 2-Pass')
            assert ('länger' if language=='de' else 'longer') in app.method_hint(LATENT_TWO_PASS)
            snapshot(win,folder/(name+'-2-Pass-'+language+'.png'))
    check_method_menu(app, win, sizes, folder)
    app.method.set(PROCEDURES[0])
    win.update()
    assert (as_font(by_text('Dreamhild').cget('font'))['size'],as_font(by_text('Dreamhild').cget('font'))['weight'])==(18,'bold')
    assert app.prompts_button.grid_info()['column'] == 0
    assert app.prompts_button.cget('style') == 'Prompt.Input.TMenubutton'
    header_buttons = (app.compute_button, app.profilebox, app.language_button)
    for button in header_buttons:
        assert str(button.cget('style')) == 'Header.TMenubutton'
        check_menu_text(button, button.cget('text'))
    assert tuple(int(str(x)) for x in win.tk.splitlist(style.lookup('Header.TMenubutton','padding'))) == (9,5)
    for left, right in zip(header_buttons, header_buttons[1:]):
        assert right.winfo_x() - left.winfo_x() - left.winfo_width() == 4
    assert int(style.lookup('Prompt.Input.TMenubutton','width')) == 0
    assert as_font(style.lookup('Input.TMenubutton','font'))['weight'] == 'normal'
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
    assert window_icon(win) and window_icon(assistant) == window_icon(win)
    assert assistant.entry.get('1.0','end-1c') == 'zuletzt'
    assert assistant.session_path == shared
    assistant.entry.delete('1.0','end')
    win.update()
    assert assistant.message_label.cget('text') == 'Nachricht'
    assert as_font(assistant.message_label.cget('font')) == as_font(('Segoe UI',10,'bold'))
    for option in ('font', 'background', 'foreground', 'insertbackground', 'selectbackground',
                   'selectforeground', 'highlightbackground', 'highlightcolor', 'highlightthickness',
                   'padx', 'pady', 'wrap', 'relief', 'undo', 'cursor'):
        assert str(assistant.entry.cget(option)) == str(app.prompt.cget(option)) == str(app.negative.cget(option)), option
    assistant.entry.focus_force()
    win.update()
    assert win.focus_get() is assistant.entry
    menu = assistant.entry.children['textmenu']
    with patch.object(menu, 'tk_popup') as popup:
        assistant.entry.event_generate('<Button-3>', x=3, y=3)
        assistant.entry.event_generate('<Shift-F10>')
        win.update()
        assert popup.call_count == 2
    assistant.message_label.event_generate('<ButtonPress-1>', x=2, y=2)
    win.update()
    assert win.focus_get() is assistant
    assert int(assistant.entry.cget('height'))==5
    for size in ('480x420', '820x680'):
        assistant.geometry(size)
        win.update()
        for field, bar in ((assistant.chat, assistant.chat_scroll), (assistant.entry, assistant.entry_scroll)):
            field.event_generate('<ButtonPress-1>', x=3, y=3)
            field.event_generate('<ButtonRelease-1>', x=3, y=3)
            win.update()
            assert win.focus_get() is field
            assert str(field.cget('highlightcolor')) == str(app.prompt.cget('highlightcolor'))
            assert field.cget('highlightbackground') != field.cget('highlightcolor')
            assert bar.winfo_ismapped()
            assert field.winfo_rootx() + field.winfo_width() == bar.winfo_rootx()
            assert bar.winfo_rootx() + bar.winfo_width() == field.master.winfo_rootx() + field.master.winfo_width()
            assert (bar.winfo_rooty(), bar.winfo_height()) == (field.winfo_rooty(), field.winfo_height())
        assert assistant.chat.winfo_rootx() == assistant.entry.winfo_rootx()
        assert assistant.chat_scroll.winfo_rootx() == assistant.entry_scroll.winfo_rootx()
        snapshot(assistant, folder / f'Dreamhild-assistant-fields-{size}.png')
    assert str(assistant.chat.cget('state')) == 'disabled'
    initial_width = assistant.entry.winfo_width()
    initial_height=assistant.entry.winfo_height()
    assert initial_height==assistant.entry.winfo_reqheight()
    assistant.entry.insert('1.0','\n'.join(['Zeile']*5))
    win.update()
    assert assistant.entry_scroll.winfo_ismapped()
    poem='\n'.join(f'Vers {n}' for n in range(1,41))
    win.clipboard_clear()
    win.clipboard_append(poem)
    assistant.entry.delete('1.0','end')
    assistant.entry.event_generate('<<Paste>>')
    win.update()
    assert assistant.entry.get('1.0','end-1c')==poem
    assert assistant.entry.winfo_width() == initial_width
    assert assistant.entry_scroll.winfo_ismapped() and assistant.entry.winfo_height()==initial_height
    assistant.entry.yview_moveto(0)
    assistant.entry.event_generate('<MouseWheel>',delta=-120)
    win.update()
    assert assistant.entry.yview()[0]>0
    chat_height=assistant.chat.winfo_height()
    assistant.geometry('820x780')
    win.update()
    assert assistant.entry.winfo_height()==initial_height
    assert assistant.chat.winfo_height()>chat_height
    assistant.geometry('820x680')
    win.update()
    assert assistant.entry.winfo_height()==initial_height
    assistant.entry.delete('1.0','end')
    win.update()
    assert assistant.entry_scroll.winfo_ismapped()
    assistant.entry.focus_force()
    win.update()
    assert win.focus_get() is assistant.entry
    # Win32 maps both Enter keys to VK_RETURN. Only X11 generates a
    # separate KP_Enter keysym. Test each key Tk actually dispatches.
    keys = ('Return',) if win.tk.call('tk','windowingsystem') == 'win32' else ('Return','KP_Enter')
    with patch.object(assistant,'send') as send:
        for key in keys:
            assistant.entry.delete('1.0','end')
            assistant.entry.event_generate(f'<{key}>')
            assistant.entry.insert('1.0','Hallo')
            assistant.entry.event_generate(f'<Shift-{key}>')
            win.update()
            assert assistant.entry.get('1.0','end-1c')=='Hallo\n', (key,'Shift',assistant.entry.get('1.0','end-1c'))
            assistant.entry.event_generate(f'<Control-{key}>')
            win.update()
            send.assert_not_called()
            assert assistant.entry.get('1.0','end-1c')=='Hallo\n'
            assistant.entry.event_generate(f'<{key}>')
            win.update()
            send.assert_called_once()
            assert assistant.entry.get('1.0','end-1c')=='Hallo\n'
            send.reset_mock()
    assistant.entry.delete('1.0','end')
    # Select a local file, switch back to the default and recall the same file.
    from storage import CAT
    project = ROOT / 'Szenenbeschreibung für die nächste Bildserie.txt'
    project.write_text('Use copper engravings.', encoding='utf-8-sig')
    assistant.build_system_menu()
    with patch('prompt_assistant.filedialog.askopenfilename', return_value=str(project)):
        assistant.system_menu.invoke('end')
    assert app.use_system_prompt and app.system_prompt_file() == project
    assert assistant.system_label.get() == project.name
    saved = json.loads((ROOT/'settings.json').read_text(encoding='utf-8'))
    assert saved['assistant_system_prompt'] == project.name and saved['use_system_prompt']
    for size in ('480x420', '820x680'):
        assistant.geometry(size)
        win.update()
        assert assistant.system_button.winfo_y() >= assistant.model_button.winfo_y() + assistant.model_button.winfo_height()
        assert assistant.system_button.winfo_x() == assistant.model_button.winfo_x()
        assert assistant.system_button.winfo_width() >= assistant.system_button.winfo_reqwidth()
        assert assistant.entry.winfo_height() == initial_height
        assert assistant.chat.winfo_height() > 1
    assistant.build_system_menu()
    assistant.system_menu.invoke(0)
    assert not app.use_system_prompt and app.system_prompt_file() == project
    assistant.system_menu.invoke(1)
    assert app.use_system_prompt
    project.rename(project.with_suffix('.bak'))
    assert not assistant.start_worker([],None) and project.name in assistant.status.get()
    project.with_suffix('.bak').rename(project)
    with patch.object(app, 'persist', return_value=False):
        assistant.system_menu.invoke('Eigenen Systemprompt aus der Liste entfernen')
    assert app.use_system_prompt and app.system_prompt_file() == project
    app.change_language('en')
    assistant.build_system_menu()
    assistant.system_menu.invoke('Remove custom system prompt from list')
    assert assistant.system_label.get() == 'Dreamhild default' and project.is_file()
    assert not app.use_system_prompt and app.system_prompt_file() is None
    app.change_language('de')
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
    assert json.loads((ROOT/'settings.json').read_text(encoding='utf-8'))['assistant_model']=='gemma'
    assistant.model_menu.invoke(2)
    assert app.use_custom_gguf and assistant.turns[-1]['body']=='Vorherige Nachricht'
    remove='Eigene GGUF aus der Liste entfernen'
    with patch.object(app.assistant_runtime,'stop') as stop:
        with patch.object(assistant,'working',True):
            assistant.model_menu.invoke(remove)
        assert app.use_custom_gguf and app.custom_gguf_path()==local_model
        with patch.object(app,'persist',return_value=False):
            assistant.model_menu.invoke(remove)
        assert app.use_custom_gguf and app.custom_gguf_path()==local_model
        stop.assert_not_called()
        assistant.model_menu.invoke(remove)
        stop.assert_called_once_with()
    assert app.assistant_model=='qwen' and app.custom_gguf_path() is None
    assert assistant.model_label.get()=='Qwen3.5-4B · Standard'
    assert local_model.is_file() and assistant.turns[-1]['body']=='Vorherige Nachricht'
    saved=json.loads((ROOT/'settings.json').read_text(encoding='utf-8'))
    assert saved['assistant_gguf']=='' and saved['assistant_model']=='qwen'
    assistant.build_model_menu()
    assert assistant.model_menu.index('end')==3
    assistant.choose_model('custom',local_model)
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
    assert app.state() == original and app.methodbox.cget('text') == 'Base'
    assert assistant.message_label.cget('text') == 'Message'
    assistant.choose_model('gemma')
    assistant.build_model_menu()
    with patch.object(app.assistant_runtime,'stop') as stop:
        assistant.model_menu.invoke('Remove custom GGUF from list')
        stop.assert_not_called()
    assert not app.gguf_path and app.assistant_model=='gemma'
    assert assistant.model_label.get()=='Gemma 4 E4B'
    assert assistant.entry.get('1.0','end-1c')=='Sonnenaufgang am Meer'
    assistant.choose_model('qwen')
    assert app.profile_menu.entrycget(0,'label') == 'Model defaults'
    assert assistant.title().startswith('Prompt Assistant · ')
    snapshot(assistant,folder/'Dreamhild-Prompt-Assistant-English.png')
    menu, index = app.method_menu.choices[PROCEDURES[1]]
    menu.invoke(index)
    win.update()
    assert app.method.get() == PROCEDURES[1]
    app.change_language('de')
    app.restore(original)
    assistant.entry.delete('1.0', 'end')
    win.update()
    instruction = 'Zehn fotografische Motive für eine nächtliche Zugfahrt.'
    assistant.entry.insert('1.0',instruction)
    with patch.object(assistant, 'start_worker', return_value=True):
        assistant.send()
    geometry = assistant.geometry()
    assistant.geometry('480x420')
    win.update()
    def check_bottom():
        win.update()
        assert assistant.chat.yview()[1] == 1.0, assistant.chat.yview()
        assert assistant.chat.dlineinfo('end-1c') is not None
    def stream(text):
        assistant.events.put(('preview',text))
        win.after(110,win.quit)
        win.mainloop()
        assert assistant.live == text
    line = 'Ein langer Nachtzug fährt durch das Tal und verschwindet im Morgennebel. '
    for length in (4, 17, 25):
        stream(line * length)
        check_bottom()
    assistant.chat.event_generate('<MouseWheel>',delta=120)
    win.update()
    assert assistant.chat.yview()[1] < 1
    reading = assistant.chat.index('@0,0')
    stream(line * 40)
    assert assistant.chat.index('@0,0') == reading
    assistant.scroll_chat('moveto', 1.0)
    stream(line * 48)
    check_bottom()
    assistant.geometry(geometry)
    check_bottom()
    stream(line * 55)
    check_bottom()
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
    check_bottom()
    assistant.chat.yview_moveto(0)
    win.update()
    snapshot(assistant, folder/'Dreamhild-Prompt-Assistenz.png')
    menu = assistant.chat.children['textmenu']
    assistant.chat.tag_add('sel','1.0','1.end')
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
    win.update()
    assert assistant.entry.winfo_height()==initial_height
    for code, title, user in [('de','Prompt-Assistenz','Anfrage'), ('en','Prompt Assistant','Request'),
                              ('de','Prompt-Assistenz','Anfrage')]:
        app.change_language(code)
        win.update()
        assert assistant.title() == title + ' · ' + MODELS['z']
        assert assistant.clear_button.cget('text') == ('Auswahl aufheben' if code == 'de' else 'Clear selection')
        assert assistant.status.get() == ('10 Entwürfe' if code == 'de' else '10 drafts')
        assert any(w.winfo_class() == 'TButton' and w.cget('text') == title + ' …' for w in descendants(win))
        header = f'{user}\n{instruction}\n\nDreamhild\n'
        assert assistant.chat.get('1.0','end-1c').startswith(header)
        assert assistant.transcript().startswith(header)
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
    app.model.set(MODELS['pony'])
    app.change_model()
    app.open_assistant()
    assert assistant is app.assistant and assistant.title().endswith(MODELS['pony'])
    assert assistant.entry.get('1.0','end-1c') == 'Neue Perspektive'
    assert app.state()['prompt']=='Shared scene'
    tagged = '(score_8_up:0.7), score_9\nBREAK\nShared scene  '
    app.set_prompt_pair(tagged,'own negative')
    with patch.object(assistant, 'start_worker', return_value=False) as worker:
        for include in (False, True):
            assistant.include_prompt.set(include)
            assistant.send()
            task = json.loads(worker.call_args.args[0][-1]['content'])
            assert task['positive'] == (tagged if include else '')
            assert task['negative'] == ('own negative' if include else '')
        assistant.include_prompt.set(False)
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
    standard = win.tk.call('ttk::cursor','standard')
    def check_draft_cursors():
        row = assistant.inline[0]
        assert str(row.cget('cursor')) == standard
        buttons = [w for w in row.winfo_children() if isinstance(w,ttk.Button)]
        assert len(buttons)==2 and all(str(w.cget('cursor')) in ('',standard) for w in buttons)
        assert str(assistant.entry.cget('cursor')) not in ('',standard)
        if assistant.editor is not None:
            assert assistant.editor.cget('cursor') == assistant.entry.cget('cursor')
    check_draft_cursors()
    child = assistant.inline[0].winfo_children()[1]
    child.event_generate('<MouseWheel>', delta=-120)
    win.update()
    assert assistant.chat.yview()[0] > 0
    child.event_generate('<MouseWheel>', delta=120)
    win.update()
    assert assistant.chat.yview()[0] == 0
    assistant.draw_live('Ein Anfang')
    assistant.draw_live('Ein Anfang und seine Fortsetzung')
    assert assistant.chat.get('live_start','end-1c') == 'Dreamhild\nEin Anfang und seine Fortsetzung'
    assert assistant.chat.yview()[0] == 0
    assistant.pending_message = {'content': json.dumps({'instruction':'Was geschieht an der Brücke?'})}
    assistant.pending_drafts = list(assistant.drafts)
    assistant.events.put(('reply',dict(action='answer', message='Ein Zug überquert den Kanal.',drafts=[])))
    win.after(90,win.quit)
    win.mainloop()
    assert assistant.chat.yview()[0] == 0
    assert assistant.turns[-1]['body'] == 'Ein Zug überquert den Kanal.'
    assistant.inline[0].winfo_children()[1].invoke()
    check_draft_cursors()
    assistant.editor.insert('end',' Edited.')
    assistant.build_save_menu()
    txt = folder.parent/'assistant-test.txt'
    with patch('prompt_assistant.filedialog.asksaveasfilename', return_value=str(txt)):
        assistant.save_menu.invoke(0)
        exported = txt.read_text(encoding='utf-8')
        assert exported.startswith(f'Anfrage\n{instruction}\n\nDreamhild\n') and rows[-1]['prompt'] in exported
        assistant.answer_menu.invoke(0)
        answer = txt.read_text(encoding='utf-8')
        assert instruction not in answer and all(row['prompt'] in answer for row in rows) and 'Edited.' not in answer
        assistant.save_menu.invoke(2)
        assert 'Edited.' in txt.read_text(encoding='utf-8')
    assistant.edit_draft(None)
    check_draft_cursors()
    assistant.select_button.invoke()
    assert len(assistant.selected) == 10
    def use_prompt(index):
        row = assistant.inline[index]
        next(w for w in row.winfo_children() if w.cget('text') == 'Prompt übernehmen').invoke()
    use_prompt(3)
    assert app.prompt.get('1.0','end-1c') == motifs[3][1]
    assert assistant.selected == {3}
    assert json.loads(shared.read_text(encoding='utf-8'))['selected']==[3]
    assert [i for i,(v,_) in assistant.draft_controls.items() if v.get()] == [3]
    with patch.object(app,'submit') as submit:
        assistant.generate_button.invoke()
        assert submit.call_args.kwargs['prompts'] == [motifs[3][1]]
    with patch.object(app,'submit') as submit:
        app.busy=True
        assistant.update_generate_button()
        use_prompt(0)
        assert app.prompt.get('1.0','end-1c').endswith(" Edited.")
        assert assistant.generate_button.instate(['disabled'])
        assistant.generate_button.invoke()
        assistant.generate()
        submit.assert_not_called()
        app.busy=False
        assistant.update_generate_button()
        assert assistant.generate_button.instate(['!disabled'])
    assistant.select_button.invoke()
    assert len(assistant.selected)==10
    with patch.object(app,'submit') as submit:
        assistant.generate_button.invoke()
        assert len(submit.call_args.kwargs['prompts'])==10
    # Identical local numbers and titles from different replies remain independent.
    def reply(instruction,action,items):
        assistant.entry.delete('1.0','end')
        assistant.entry.insert('1.0',instruction)
        with patch.object(assistant,'start_worker',return_value=True) as worker:
            assistant.send()
        request=json.loads(worker.call_args.args[0][-1]['content'])
        assistant.events.put(('reply',dict(action=action,message='OK',drafts=items)))
        win.after(110,win.quit)
        win.mainloop()
        win.update()
        return request
    original_first=assistant.drafts[0][1]
    new_prompt='A blue railway carriage in snow.'
    replacement='A silver carriage in a forest.'
    reply('Eine neue Variante','replace',[dict(rows[0],prompt=new_prompt)])
    assert len(assistant.drafts)==11 and assistant.selected=={10} and assistant.active==[10]
    assert len(assistant.draft_controls)==11
    assistant.draft_controls[0][1].master.winfo_children()[0].toggle()
    assert assistant.selected=={0,10} and assistant.generate_button.cget('text')=='Auswahl generieren (2)'
    with patch.object(app,'submit') as submit:
        assistant.generate_button.invoke()
        assert submit.call_args.kwargs['prompts']==[original_first,new_prompt]
    request=reply('Was siehst du?','answer',[])
    assert assistant.selected=={0,10} and assistant.latest==[10]
    assert len(request['drafts'])==2
    assistant.clear_button.invoke()
    assert not assistant.selected and assistant.generate_button.instate(['disabled'])
    assert assistant.generate_button.cget('text')=='Auswahl generieren (0)'
    assistant.select_button.invoke()
    assert assistant.selected=={10}
    request=reply('Überarbeite Entwurf 1','edit',[dict(rows[0],prompt=replacement)])
    assert request['drafts'][0]['prompt']==new_prompt
    assert assistant.selected=={11} and assistant.active==[11]
    assert assistant.drafts[10][1]==new_prompt and assistant.drafts[11][1]==replacement
    long_title='Eine lange Fahrt durch die ganze Nacht bis zum ersten Morgenlicht'
    reply('Zwei neue Varianten','replace',[dict(rows[0],title=long_title),rows[1]])
    assert assistant.selected=={12} and assistant.latest==[12,13]
    assistant.select_button.invoke()
    assert assistant.selected=={12,13}
    assistant.geometry('480x420')
    win.update()
    assert assistant.entry.winfo_height()==initial_height
    assert assistant.chat.winfo_height()>1
    assert assistant.new_button.winfo_rooty()+assistant.new_button.winfo_height()<=assistant.winfo_rooty()+assistant.winfo_height()
    assert assistant.draft_controls[12][1].master.winfo_reqwidth()<=assistant.chat.winfo_width()-24
    for button in (assistant.select_button,assistant.clear_button,assistant.generate_button):
        assert button.winfo_ismapped() and button.winfo_x()+button.winfo_width()<=assistant.draft_actions.winfo_width()
    assistant.geometry('820x680')
    win.update()
    assert assistant.entry.winfo_height()==initial_height
    assistant.edit_draft(10)
    assistant.editor.insert('end',' Frost.')
    assistant.edit_draft(None)
    assert assistant.drafts[10][1]==new_prompt+' Frost.' and assistant.drafts[11][1]==replacement
    assistant.draft_controls[10][1].invoke()
    assert app.prompt.get('1.0','end-1c')==new_prompt+' Frost.'
    assistant.draft_controls[11][1].master.winfo_children()[0].toggle()
    app.change_language('en')
    win.update()
    assert assistant.select_button.cget('text')=='Select latest'
    assert assistant.generate_button.cget('text')=='Generate selected (2)'
    app.change_language('de')
    assistant.shutdown()
    app.assistant=None
    app.open_assistant()
    assistant=app.assistant
    win.update()
    assert assistant.selected=={10,11} and len(assistant.draft_controls)==14
    assert assistant.drafts[10][1]==new_prompt+' Frost.' and assistant.drafts[11][1]==replacement
    assistant.select_button.invoke()
    assert assistant.selected=={12,13}
    # Reproduce an out-of-range model edit, then continue the same chat.
    before=list(assistant.drafts)
    reply('Weitere Varianten','edit',[dict(rows[0],index=3),dict(rows[1],index=7)])
    assert assistant.drafts[:14]==before and assistant.latest==[14,15]
    assert assistant.drafts[14:]==motifs[:2] and assistant.selected=={14}
    assert assistant.turns[-1]['items']==[[1,14],[2,15]]
    assert '1. Bahnsteig im Regen' in assistant.turns[-1]['body']
    assistant.set_selection({6})
    request=reply('Überarbeite Entwurf 7','edit',[dict(rows[6],index=99,prompt=replacement)])
    assert request['drafts']==[rows[6]]
    assert assistant.active==[0,1,2,3,4,5,16,7,8,9] and assistant.latest==[16]
    assert assistant.drafts[6]==motifs[6] and assistant.drafts[16][1]==replacement
    assert assistant.turns[-1]['items']==[[7,16]]
    assistant.shutdown()
    app.assistant=None
    app.open_assistant()
    assistant=app.assistant
    win.update()
    assert assistant.selected=={16} and len(assistant.draft_controls)==17
    assert assistant.drafts[14:16]==motifs[:2]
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
    # This test pumps Tk with update() instead of mainloop(). Finalize any
    # discarded Tk variables on this thread before the file scan starts.
    gc.collect()
    from preload_models import BUNDLED_UPSCALERS, OPTIONAL_UPSCALERS, NOTES, IMAGE_GROUPS, EXTRAS, ASSISTANTS, LABELS, amount, inspect_files
    from storage import CAT
    from hashlib import sha256
    assistants=[app.assistant_bundle(k) for k in ('qwen','gemma')]
    expected_keys=[k for _,keys in IMAGE_GROUPS for k in keys]+[*BUNDLED_UPSCALERS,*OPTIONAL_UPSCALERS,*EXTRAS,*assistants]
    # Exercise the actual background size check without downloading the package on the UI runner.
    with TemporaryDirectory() as test_root, patch('storage.ROOT',Path(test_root)), patch.dict(CAT):
        for key in BUNDLED_UPSCALERS:
            specs=[]
            for spec in CAT[key]:
                path=Path(test_root)/spec['path']
                path.parent.mkdir(parents=True,exist_ok=True)
                data=path.name.encode()
                path.write_bytes(data)
                specs.append(dict(spec,size=len(data),sha256=sha256(data).hexdigest()))
            CAT[key]=specs
        # A fast scan can hide a resize between the first frame and the last result.
        release=threading.Event()
        def delayed_scan(key,cancel):
            release.wait(8)
            return inspect_files(key,cancel)
        with patch('preload_models.inspect_files',delayed_scan):
            app.downloads()
            dialog=app.preloader.dialog
            win.update()
            def geometry():
                return dialog.winfo_width(),dialog.winfo_height(),dialog.upscalers.winfo_width()
            initial=geometry()
            assert dialog.winfo_ismapped() and not dialog.shared_runtime.get()
            release.set()
            deadline=time.monotonic()+8
            while dialog.timer is not None and time.monotonic()<deadline:
                win.update();time.sleep(.02)
            win.update()
            assert geometry()==initial,(initial,geometry())
    assert list(dialog.values)==expected_keys
    assert len([w for w in descendants(dialog) if isinstance(w,ctk.CTkCheckBox)]) == len(expected_keys)
    labels = {str(w.cget('text')) for w in descendants(dialog) if w.winfo_class() == 'TButton'}
    assert labels == {'Alle auswählen', 'Auswahl leeren', 'Vorab laden', 'Abbrechen'}, labels
    tag_box=next(w for w in descendants(dialog) if isinstance(w,ctk.CTkCheckBox))
    assert tag_box.cget('fg_color') == '#9c7c38' and tag_box.cget('checkmark_color') == '#f2f2f2'
    assert set(dialog.plans)=={'runtime',*expected_keys},dialog.errors
    assert all(dialog.values[k].get() for k in BUNDLED_UPSCALERS)
    dialog.select_all(False)
    for k in BUNDLED_UPSCALERS:
        assert dialog.bundled_controls[k].cget('state') == 'disabled' and dialog.values[k].get()
    from language import tr
    for key in expected_keys:
        assert dialog.notes[key].cget('text') == tr(NOTES[key.removesuffix('_cuda')]), key
    assert dialog.images.winfo_y()==dialog.upscalers.winfo_y()
    assert dialog.upscalers.winfo_x()-dialog.images.winfo_x()-dialog.images.winfo_width()==8
    assert not dialog.runtime.get() and not dialog.selected_keys() and dialog.submit.instate(['disabled'])
    assert dialog.images.winfo_height()==dialog.upscalers.winfo_height()
    assert dialog.winfo_reqheight()<=dialog.winfo_height()
    assert dialog.winfo_reqwidth()<=dialog.winfo_width()
    dialog.values[assistants[0]].set(True)
    dialog.changed(assistants[0])
    assert dialog.selected_keys()==(assistants[0],) and not dialog.runtime.get()
    assert 'runtime' not in dialog.values
    dialog.select_all(False)
    for k in assistants:
        dialog.values[k].set(True)
        dialog.changed(k)
        assert dialog.notes[k].cget('text')==NOTES.get(k.removesuffix('_cuda'),'Modellhinweise')
    assert amount(sum(s['size'] for s in CAT[assistants[0]][1:])) in dialog.shared_runtime.get()
    unique={p:n for key in assistants for p,n in dialog.plans[key].items()}
    import download_view as view
    assert view.format_size(sum(unique.values()), 'de') in dialog.download_list.total.cget('text')
    assert not dialog.runtime.get()
    from dreamhild_workflows import MODELS as catalog
    first, second = dialog.model_columns
    assert first.winfo_rootx() < second.winfo_rootx() < dialog.upscalers.winfo_rootx()
    assert [w.cget('text') for w in first.winfo_children() if w.winfo_class() in ('TLabel','Label')] == [
        'SDXL', 'Illustrious', 'Pony', 'SD 1.5']
    assert [w.cget('text') for w in second.winfo_children() if w.winfo_class() in ('TLabel','Label') and not w.cget('textvariable')] == [
        'Z-Image', 'FLUX', 'Qwen-Image', 'Anima', 'Zusatzmodelle', 'Prompt-Assistenz']
    model_names = [w.cget('text') for w in descendants(dialog.images) if isinstance(w, ctk.CTkCheckBox)]
    expected_names = [catalog[key] for _, keys in IMAGE_GROUPS for key in keys]
    assert model_names == expected_names + [LABELS[k] for k in (*EXTRAS,*ASSISTANTS)]
    assert dialog.submit.winfo_rooty()+dialog.submit.winfo_height()-dialog.winfo_rooty() <= dialog.winfo_height()
    dialog.select_all(False)
    for k in ('z','zanime'):
        dialog.values[k].set(True)
        dialog.changed(k)
    shared={p:n for key in ('runtime','z','zanime') for p,n in dialog.plans[key].items()}
    assert len(shared)<sum(len(dialog.plans[key]) for key in ('runtime','z','zanime'))
    assert view.format_size(sum(shared.values()), 'de') in dialog.download_list.total.cget('text')
    dialog.select_all(True)
    win.update_idletasks()
    assert geometry()==initial
    assert dialog.submit.instate(['!disabled']) and 'GB' in dialog.download_list.total.cget('text')
    dialog.select_all(False)
    assert dialog.submit.instate(['disabled'])
    for key in (*BUNDLED_UPSCALERS,'dream'):
        dialog.values[key].set(True)
        dialog.changed(key)
    assert dialog.selected_keys()==('dream',)
    win.update()
    snapshot(dialog,folder/'Dreamhild-Modelldownload.png')
    assert not app.canvas.find_all()
    from tkinter import ttk
    assert ttk.Style(win).lookup('TSpinbox','fieldbackground')=='#181818'
    dialog.destroy()
    # Cover the longer German CUDA status even on CPU-only runners.
    with patch.object(app,'assistant_device','NVIDIA (CUDA)'), patch('preload_models.inspect_files',return_value={}):
        app.downloads()
        dialog=app.preloader.dialog
        win.update_idletasks()
        initial=geometry()
        for status in ('Vorhanden','605.8 MB'):
            dialog.shared_runtime.set(dialog.runtime_text(status))
            win.update_idletasks()
            assert geometry()==initial,(initial,geometry())
            assert dialog.winfo_reqwidth()<=initial[0]
        dialog.destroy()
    # The footer must also fit a short desktop after reserving the taskbar.
    for desktop_width, desktop_height in ((900,480), (1280,680), (1024,728), (1280,1040)):
        with patch('preload_models.pointer_work_area',return_value=(0,0,desktop_width,desktop_height)), patch('preload_models.inspect_files',return_value={}):
            app.downloads()
            dialog=app.preloader.dialog
            win.update()
            assert dialog.winfo_height()<=desktop_height-64,(desktop_height,dialog.winfo_height())
            assert dialog.winfo_rooty()+dialog.winfo_height()<=desktop_height
            assert dialog.submit.winfo_ismapped()
            footer_y=dialog.submit.winfo_rooty()
            assert dialog.winfo_width() <= desktop_width
            for note in dialog.notes.values():
                control = note.master.winfo_children()[0]
                if note.winfo_y() >= control.winfo_y()+control.winfo_height():
                    assert note.winfo_x() > control.winfo_x()
                else:
                    assert control.winfo_x()+control.winfo_width() <= note.winfo_x()
                assert note.winfo_width() >= note.winfo_reqwidth()
            if desktop_height >= 728:
                assert dialog.list_canvas.xview() == (0.0, 1.0), (desktop_width, dialog.list_canvas.xview())
            if desktop_height >= 1000:
                assert dialog.list_canvas.yview() == (0.0, 1.0), (desktop_height, dialog.list_canvas.yview())
            elif dialog.list_canvas.yview()[1] < 1:
                # The fixed transfer list takes space. Every model must stay reachable
                # while the amount and consent controls remain in the same position.
                dialog.list_canvas.yview_moveto(1)
                win.update()
                assert dialog.list_canvas.yview()[1] >= .999
                assert dialog.submit.winfo_rooty() == footer_y
                dialog.list_canvas.yview_moveto(0)
            if desktop_height==480:
                assert dialog.list_canvas.yview()[1]<1
                dialog.event_generate('<MouseWheel>',delta=-120)
                win.update()
                assert dialog.list_canvas.yview()[0]>0
                dialog.list_canvas.yview_moveto(1)
                win.update()
                assert dialog.list_canvas.yview()[1]>=.999
                assert dialog.submit.winfo_rooty()==footer_y
                snapshot(dialog,folder/'Dreamhild-Preload-small.png')
            dialog.destroy()
    from controls_help import GUIDE_COLUMNS, GuidePanels
    from language import tr
    app.help()
    for code in ('de', 'en'):
        app.change_language(code)
        win.update()
        assert app.prev_button.cget('text') == tr('Zurück')
        assert app.next_button.cget('text') == tr('Weiter')
        guide = app.controls_help
        panels = next(w for w in guide.winfo_children() if isinstance(w,GuidePanels))
        assert panels.columns == 2
        assert panels.scrollbar.winfo_ismapped() == (panels.body.winfo_reqheight() > panels.canvas.winfo_height())
        if guide.winfo_screenheight()>=1000:
            assert not panels.scrollbar.winfo_ismapped()
        assert not win.bind('<Control-o>')
        opener = next(w for w in descendants(win) if w.winfo_class() == 'TButton'
                      and w.cget('text') == tr('Bild öffnen …'))
        assert opener.winfo_ismapped()
        with patch('app.filedialog.askopenfilename', return_value='') as choose:
            opener.invoke()
            choose.assert_called_once()
        assert [[heading for heading, _ in column] for column in GUIDE_COLUMNS] == [
            ['Ansicht und Ergebnisse'], ['LUT', 'Modell und Prompts', 'Prompt-Assistenz']]
        for column, panel in zip(GUIDE_COLUMNS, panels.panels, strict=True):
            expected = []
            for heading, rows in column:
                expected.append(heading)
                expected.extend(text for pair in rows for text in pair)
            actual = [label.cget('text') for label, _ in panels.labels if label.master is panel]
            assert actual == [tr(text) for text in expected], (code, actual)
        snapshot(guide,folder/('Dreamhild-Bedienhilfe-'+code+'.png'))
        guide.geometry('460x350')
        win.update()
        assert panels.columns == 1
        assert panels.scrollbar.winfo_ismapped() == (panels.body.winfo_reqheight() > panels.canvas.winfo_height())
        panels.canvas.yview_moveto(1)
        win.update()
        assert panels.canvas.yview()[1] >= .99
        for shortcut, description in panels.rows:
            assert shortcut.winfo_rootx()+shortcut.winfo_width() <= description.winfo_rootx()
            assert description.winfo_rootx()+description.winfo_width() <= panels.canvas.winfo_rootx()+panels.canvas.winfo_width()
        snapshot(guide,folder/f'Dreamhild-Bedienhilfe-kompakt-{code}.png')
    app.help()
    assert not app.controls_help.winfo_exists()
    app.change_language('de')
    def finish_job():
        deadline=time.monotonic()+3
        # Run the same Tk dispatcher as the application while the worker exits.
        # update() alone cannot dispatch other threads' Tk finalizers on Windows.
        def poll_job():
            if not app.busy or time.monotonic() >= deadline:
                win.quit()
            else:
                win.after(10, poll_job)
        win.after(0, poll_job)
        win.mainloop()
        assert not app.busy, app.status.get()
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
    def begin_render(*_, ultimate=False):
        rendering.set()
        raise Cancelled()
    def pump_until(predicate):
        deadline = time.monotonic() + 8
        while not predicate() and time.monotonic() < deadline:
            win.update()
            time.sleep(.01)
        assert predicate()
    # A running CPU model remains available while the GPU is reserved for images.
    with ExitStack() as patches:
        patches.enter_context(patch.object(app,'assistant_device','CPU'))
        patches.enter_context(patch('prompt_assistant.inspect_files',return_value={}))
        prepared=patches.enter_context(patch('prompt_assistant.prepare_assistant'))
        live=patches.enter_context(patch.object(app.assistant_runtime,'running_server',return_value=Path('server')))
        completion=patches.enter_context(patch('prompt_assistant.complete',
                    return_value=dict(action='answer',message='OK',drafts=[])))
        app.open_assistant()
        with app.gpu_for_inference(image=True,event=threading.Event(),status=lambda text:None):
            app.assistant.entry.insert('1.0','Hallo')
            app.assistant.send()
            pump_until(lambda:not app.assistant.working)
        live.assert_called_once_with(ROOT/CAT[app.assistant_bundle()][0]['path'],'cpu')
        prepared.assert_not_called()
        completion.assert_called_once()
        assert completion.call_args.kwargs['device']=='cpu'
        app.assistant.close()
    with ExitStack() as patches:
        patches.enter_context(patch.object(app,'assistant_device','NVIDIA (CUDA)'))
        patches.enter_context(patch.object(app,'prepare',side_effect=prepare_image))
        patches.enter_context(patch.object(app.engine,'start',side_effect=begin_render))
        patches.enter_context(patch('download_view.confirm', return_value=True))
        patches.enter_context(patch('prompt_assistant.inspect_files',return_value={}))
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
    # Collect closed chat windows on the UI thread before starting another job.
    gc.collect()
    with patch.object(app,'play_ready_sound') as sound:
        gate=threading.Event()
        seed_entry = next(w for w in app.editors if w.winfo_class()=='TEntry')
        app.run(lambda _:gate.wait(2),play_sound=True)
        assert all(field.instate(['!disabled']) for field in (seed_entry,app.countbox))
        assert str(seed_entry.cget('cursor'))==win.tk.call('ttk::cursor','text')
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
        assert str(seed_entry.cget('cursor')) == win.tk.call('ttk::cursor','text')
        sound.assert_called_once()
        app.run(lambda _:None)
        finish_job()
        app.run(lambda store: (app.cancel.set(), __import__('storage').check(app.cancel)), play_sound=True)
        finish_job()
        sound.assert_called_once()
    assert list(app.model_menu.choices)==[MODELS[k] for _,keys in IMAGE_GROUPS for k in keys]
    glasses_models = {key for group,keys in IMAGE_GROUPS if group in ('SDXL','Illustrious','Pony') for key in keys}
    assert glasses_models == {'real','jug','alb','art','night','cyberxl','dreamxl',
                              'illsemi','ill','perfect','pony','ponysemi','ponyultra'}
    # The model's own default wins over the previous automatic size.
    previous_state, previous_explicit = app.state(), app.size_explicit
    app.restore(dict(model=MODELS['jug'], size='1216 × 832', method=PROCEDURES[0]))
    def select_checkpoint(key):
        menu, index = app.model_menu.choices[MODELS[key]]
        menu.invoke(index)
        win.update()
    select_checkpoint('z')
    assert app.format.get() == '1536 × 1024' and not app.size_explicit
    select_checkpoint('jug')
    assert app.format.get() == '1216 × 832' and not app.size_explicit
    app.formatbox.current(0)
    app.formatbox.event_generate('<<ComboboxSelected>>')
    win.update()
    assert app.size_explicit
    select_checkpoint('z')
    assert app.format.get() == '1216 × 832' and app.size_explicit
    select_checkpoint('qwen2512')
    assert app.format.get() == '1584 × 1056' and not app.size_explicit
    app.restore(previous_state, size_explicit=previous_explicit)
    win.update()
    # No rewriting: preserve even a blank editor, manual weights and whitespace.
    for text in ('', '  (score_8_up:0.7), score_9\nBREAK\nSea cliffs  \n', 'A lighthouse'):
        app.put_text(app.prompt,text)
        negative=('  (embedding:BadDream:0.7), blur\n' * 40 + '  ') if text else ''
        app.put_text(app.negative,negative)
        app.negative.mark_set('insert','1.0')
        app.prompt.mark_set('insert','1.0')
        for key,label in MODELS.items():
            menu,index=app.model_menu.choices[label]
            menu.invoke(index)
            win.update()
            assert app.model.get()==label and app.prompt_model==key
            from dreamhild_workflows import sizes_for
            from app import size_label
            assert tuple(app.formatbox.cget('values'))==tuple(size_label(w,h) for w,h in sizes_for(key)), key
            check_menu_text(app.modelbox, label)
            assert bool(app.glasses_row.winfo_ismapped()) == (key in glasses_models), key
            assert app.state()['prompt']==text and app.state()['negative']==negative, key
            assert app.negative.index('insert')=='1.0'
            assert app.prompt.index('insert')=='1.0'
    app.restore({'model':MODELS['pony'], 'prompt':'old camera', 'negative':''})
    app.prompt_tab.set('Negativ')
    app.switch_prompt()
    assert app.state()['negative']==''
    app.set_prompt_pair('a clock', 'blur')
    assert app.state()['negative'] and app.prompt_tab.get()=='Positiv'
    assert not hasattr(app,'effective_prompts')
    from dreamhild_workflows import methods_for, sizes_for
    from dreamhild_workflows import LATENT
    for method,expected in [(LATENT,'1824 × 1248'),(LATENT_TWO_PASS,'2432 × 1664'),(PROCEDURES[2],'direkt speichern')]:
        app.restore(dict(model=MODELS['jug'],size='1216 × 832',method=method,height='2160 px Höhe'))
        win.update()
        app.methodbox.event_generate('<Enter>')
        deadline=time.monotonic()+3
        while app.method_hints.window is None and time.monotonic()<deadline:
            win.update();time.sleep(.02)
        popup=app.method_hints.window
        assert popup is not None
        tip,=popup.winfo_children()
        assert expected in tip.cget('text') and '3157 × 2160 px' in tip.cget('text')
        assert app.up.get() in tip.cget('text')
        app.methodbox.event_generate('<Leave>')
        win.update()
        assert app.method_hints.window is None
    from dreamhild_workflows import WORK_SIZE, TURBO, SD15_LATENT, SD15_PIXEL
    for model,method,size,expected in [('dream',SD15_LATENT,'512 × 768',1536),
            ('dream',SD15_PIXEL,'512 × 768',1536),('jug',LATENT,'1216 × 832',1248),
            ('illsemi',LATENT_TWO_PASS,'1216 × 832',1664),('jug',TURBO,'1216 × 832',1248)]:
        app.restore(dict(model=MODELS[model],size=size,method=method,height=WORK_SIZE))
        win.update()
        assert tuple(app.size_menu.choices)==(*upscale_sizes.CHOICES,WORK_SIZE)
        assert app.output_height()==expected
        assert app.size_button.cget('text')==('Hires · 1024 × 1536' if model=='dream' else
                                       'Hires · 2432 × 1664' if method==LATENT_TWO_PASS else 'Hires · 1824 × 1248')
        assert 'direkt speichern' in app.method_hint(method)
        output_box=app.final_box
        assert output_box.winfo_ismapped() and output_box.instate(['disabled'])
        if method==SD15_PIXEL:
            assert app.upbox.instate(['!disabled'])
        app.height.set('2160 px Höhe')
        assert output_box.instate(['!disabled'])
    from dreamhild_workflows import SIGNATURE, SD15, UPSCALERS, Z_MODELS
    original = app.state()
    from dreamhild_workflows import LCM_BASE, LCM_LATENT, LCM_PIXEL
    app.restore(dict(model=MODELS['dream'],method=LCM_PIXEL,size='768 × 512',height='2160 px Höhe'))
    for lang in ('de','en'):
        app.change_language(lang)
        for width,height,name in (sizes[0],sizes[-1]):
            win.geometry(f'{width}x{height}+0+0')
            for method in (LCM_BASE,LCM_LATENT,LCM_PIXEL):
                app.method.set(method); win.update()
                check_menu_text(app.methodbox, METHOD_NAMES[method])
            snapshot(win,folder/(name+'-LCM-'+lang+'.png'))
    app.change_language('de')
    app.restore(dict(model=MODELS['dream'],method=SD15_PIXEL,size='768 × 512',height='2160 px Höhe'))
    for menu,key in [(app.up_menu,'remacri'),(app.final_menu,'seedvr')]:
        option,index=menu.choices[UPSCALERS[key]]
        option.invoke(index)
    win.update()
    assert app.up.get()==UPSCALERS['remacri'] and app.final_up.get()==UPSCALERS['seedvr']
    assert all(UPSCALERS[key] in app.method_hint(SD15_PIXEL) for key in ('remacri','seedvr'))
    app.method.set(SD15_LATENT)
    win.update()
    assert not app.upbox.winfo_ismapped() and app.final_box.cget('text')==UPSCALERS['seedvr']
    assert UPSCALERS['seedvr'] in app.method_hint(SD15_LATENT)
    app.method.set(SD15_PIXEL)
    saved_pair=app.state()
    with patch.dict(app.presets,{'Two stages':saved_pair}):
        app.reset_model()
        assert app.final_up.get()==app.up.get()==UPSCALERS['ultra']
        app.fill_profile_menu()
        app.profile_menu.invoke('Two stages')
        win.update()
        assert app.state()==saved_pair and app.profile.get()==preset_key('Two stages',custom=True)
    app.fill_profile_menu()
    for lang,width,height in [('en',max(min_w,980),670),('de',min(1280,max_w),min(860,max_h)),('de',min_w,555)]:
        app.change_language(lang)
        win.geometry(f'{width}x{height}+0+0')
        win.update()
        scroll=app.scaling.master.master
        scroll.yview_moveto(1)
        win.update()
        assert app.up_label.cget('text')==tr('Hires-Upscaler')
        assert app.final_label.cget('text')==tr('Ausgabe-Upscaler')
        assert app.final_box.instate(['!disabled']) and app.final_box.cget('text')==UPSCALERS['seedvr']
        def scale_geometry():
            return [(w.winfo_rootx(),w.winfo_rooty(),w.winfo_width()) for w in
                    (app.upbox,app.final_box,app.size_button)]
        geo=scale_geometry()
        assert len({x for x,y,w in geo})==1 and len({w for x,y,w in geo})==1
        assert scroll.winfo_rooty() <= geo[0][1] < geo[1][1] < geo[2][1]
        assert geo[2][1]+app.size_button.winfo_height()<=scroll.winfo_rooty()+scroll.winfo_height()+1
        snapshot(win,folder/f'Dreamhild-SD15-{lang}-{width}.png')
        from model_hints import DESCRIPTIONS
        for box, menu, hints in ((app.upbox,app.up_menu,app.up_hints),
                                 (app.final_box,app.final_menu,app.final_hints)):
            original_name = box.cget('text')
            from upscalers import GROUPS
            assert list(menu.choices)==['Lanczos']+[UPSCALERS[k] for _, keys in GROUPS for k in keys]
            for name in UPSCALERS.values():
                item, index = menu.choices[name]
                assert item.entrycget(index, 'label') == name
                assert item.entrycget(index, 'value') == name
                item.invoke(index)
                win.update_idletasks()
                check_menu_text(box, name)
                assert hints.selected() == name and scale_geometry() == geo
            item, index = menu.choices[original_name]
            item.invoke(index)
        with patch.object(app.upbox, 'winfo_pointerxy', return_value=(32,60)):
            app.up.set(UPSCALERS['animeplus'])
            app.final_up.set(UPSCALERS['multi'])
            win.update()
            snapshot(win,folder/f'Dreamhild-Upscaler-{lang}-{width}.png')
            hints = app.up_hints
            hints.hide()
            for key in ('nmkd8','kandinsky'):
                app.up.set(UPSCALERS[key])
                hints.key = hints.selected()
                assert hints.key == UPSCALERS[key]
                hints.show()
                win.update_idletasks()
                text = hints.window.winfo_children()[0].cget('text')
                assert text == DESCRIPTIONS[hints.key][int(lang == 'en')]
                if key=='kandinsky':
                    assert ('Haarsträhnen' if lang=='de' else 'strands of hair') in text
                    assert not any(term in text for term in ('NVIDIA','BF16','Kreativität','creativity'))
                hints.hide()
            app.up.set(UPSCALERS['remacri'])
            app.final_up.set(UPSCALERS['seedvr'])
            win.update()
        app.height.set(WORK_SIZE)
        win.update()
        assert app.final_box.instate(['disabled']) and app.final_box.cget('text')==tr('Direkt speichern')
        assert geo==scale_geometry()
        app.height.set('2160 px Höhe')
        win.update()
        assert app.final_up.get()==UPSCALERS['seedvr'] and geo==scale_geometry()
    app.restore(original)
    win.update()
    for up in ('vosr','ultra'):
        app.up.set(UPSCALERS[up])
        app.final_up.set(UPSCALERS[up])
        for method in (PROCEDURES[1],PROCEDURES[2],LATENT,LATENT_TWO_PASS,TURBO):
            assert UPSCALERS[up] in app.method_hint(method)
    app.format.set('832 × 1216')
    app.height.set('1080 px Höhe')
    assert 'Lanczos' in app.method_hint(PROCEDURES[1])
    assert 'Lanczos' in app.method_hint(PROCEDURES[2]) and app.up.get() in app.method_hint(PROCEDURES[2])
    for method in (LATENT,LATENT_TWO_PASS,TURBO):
        assert 'Lanczos' in app.method_hint(method) and app.up.get() not in app.method_hint(method)
    # Switching between equally structured procedures must leave the entire form still.
    import upscale_sizes as scale_sizes
    previous_geometry=win.geometry()
    app.restore(dict(model=MODELS['jug'],size='1216 × 832',method=PROCEDURES[2],
                     height=scale_sizes.UHD,up=UPSCALERS['ultra']))
    for lang in ('en','de'):
        app.change_language(lang)
        for width,height in ((min_w,555),(1280,860)):
            win.geometry(f'{width}x{height}+0+0')
            win.update()
            scroll.yview_moveto(1)
            win.update()
            destination=app.scaling.master.grid_slaves(row=9)[0]
            references={}
            previous_two_upscalers = None
            for index,(method,choice) in enumerate((
                    (PROCEDURES[2],scale_sizes.UHD),(PROCEDURES[1],scale_sizes.UHD),
                    (PROCEDURES[1],scale_sizes.LONG),(PROCEDURES[1],scale_sizes.SHORT),
                    (LATENT_TWO_PASS,WORK_SIZE),(LATENT,scale_sizes.UHD),
                    (PROCEDURES[1],scale_sizes.DOUBLE),(PROCEDURES[2],scale_sizes.UHD))):
                app.method.set(method)
                win.update()
                menu,slot=app.size_menu.choices[choice]
                menu.invoke(slot)
                win.update()
                two_upscalers = method == PROCEDURES[2]
                if two_upscalers != previous_two_upscalers:
                    # Removing a row clamps the canvas offset at the bottom.
                    # Compare the same structure at the same scroll position.
                    scroll.yview_moveto(1)
                    win.update_idletasks()
                previous_two_upscalers = two_upscalers
                assert app.height.get()==choice and app.size_button.cget('text')==app.height_label(choice)
                assert app.size_button.winfo_height()==app.methodbox.winfo_height()==app.formatbox.winfo_height(), (
                    lang, choice, app.size_button.winfo_height(), app.methodbox.winfo_height(), app.formatbox.winfo_height())
                assert app.size_button.winfo_width()>=app.size_button.winfo_reqwidth()
                assert app.side_entry.winfo_ismapped()==(choice in scale_sizes.CUSTOM)
                if choice in scale_sizes.CUSTOM:
                    assert app.side_entry.winfo_height()==app.size_button.winfo_height()
                layout=[(w.winfo_rootx(),w.winfo_rooty(),w.winfo_height()) for w in
                        (app.methodbox,app.upbox if app.upbox.winfo_ismapped() else app.final_box,app.height_label_widget,app.size_button,destination)]
                reference = references.setdefault(two_upscalers, layout)
                assert layout==reference,(lang,width,method,choice,reference,layout)
                if index in (0,1,3,4):
                    snapshot(win,folder/f'Dreamhild-target-{lang}-{width}-{index}.png')
    win.geometry(previous_geometry)
    app.restore(dict(model=MODELS['z'],size='1920 × 1088',method=PROCEDURES[1],height='2160 px Höhe',up=UPSCALERS['vosr']))
    win.update()
    assert tuple(app.method_menu.choices) == PROCEDURES[:2]
    assert app.method_menu.index('end') == 1
    assert WORK_SIZE not in app.size_menu.choices
    assert app.upbox.instate(['!disabled']) and app.upbox.cget('text')=='VOSR 2.0'
    assert app.up_menu.choices['VOSR 2.0']
    snapshot(win,folder/'Dreamhild-VOSR.png')
    assert tuple(app.size_menu.choices)==scale_sizes.CHOICES
    assert app.size_menu.entrycget(2,'state')=='normal'
    for lang in ('en','de'):
        app.change_language(lang)
        for choice in (scale_sizes.DOUBLE,scale_sizes.QUADRUPLE,scale_sizes.UHD_8K,scale_sizes.LONG,scale_sizes.SHORT):
            app.size_menu.invoke(app.size_menu.choices[choice][1])
            win.update()
            assert app.size_button.cget('text')==tr(choice)
            assert app.side_entry.winfo_ismapped()==(choice in scale_sizes.CUSTOM)
            assert app.size_button.winfo_width()>=app.size_button.winfo_reqwidth()
            assert 'px' in app.height_hint(choice)
        # The confirmation names only missing components, even for a multi-file upscaler.
        app.size_menu.invoke(app.size_menu.choices[scale_sizes.DOUBLE][1])
        with patch('app.runtime_ready', return_value=True), patch(
                'app.available_path', side_effect=lambda spec: spec not in CAT['vosr']), patch(
                'download_view.confirm', return_value=False) as confirm, patch.object(app, 'run') as run:
            app.submit(False, prompts=['A moonlit path'])
            confirm.assert_called_once()
            parent, rows, language = confirm.call_args.args
            assert parent is win and language == lang
            assert rows == [(Path(spec['path']).name, spec['size']) for spec in CAT['vosr']]
            run.assert_not_called()
        app.size_menu.invoke(app.size_menu.choices[scale_sizes.SHORT][1])
        win.update()
        app.side_pixels.set('720')
        assert app.start.instate(['!disabled']) and app.upbox.cget('text')=='Lanczos'
        app.side_pixels.set('0')
        assert app.start.instate(['disabled']) and app.start.cget('text')=='Start'
        # A variant or another valid operation can still use the same cancel button.
        app.run(lambda store: (app.cancel.wait(3), __import__('storage').check(app.cancel)))
        assert app.start.cget('text')==tr('Abbrechen') and app.start.instate(['!disabled'])
        app.start.invoke()
        assert app.cancel.is_set() and app.soft_stop.instate(['disabled'])
        finish_job()
        assert app.start.cget('text')=='Start' and app.start.instate(['disabled'])
        app.side_pixels.set('')
        assert app.start.instate(['disabled'])
        app.side_pixels.set('2401')
        assert app.height_hint(scale_sizes.SHORT).startswith('Start · ')
        assert not app.start.instate(['disabled']) and '4237 × 2401' in app.summary.get()
        win.update()
        snapshot(win,folder/f'Dreamhild-size-{lang}.png')
    saved_size=app.state()
    app.method.set(PROCEDURES[0])
    app.restore(saved_size)
    assert app.state()==saved_size and '2401'==app.side_pixels.get()
    app.height.set(scale_sizes.UHD)
    for source,size,destination,expected in (
            ('real','1216 × 832','flux','1536 × 1024'),
            ('z','1248 × 832','flux','1248 × 832'),
            ('zanime','1024 × 1536','flux','1024 × 1536'),
            ('real','1024 × 1024','flux','1024 × 1024'),
            ('dream','640 × 512','cyber','640 × 512'),
            ('z','1088 × 1920','zanime','1088 × 1920'),
            ('zanime','1024 × 1536','z','1024 × 1536'),
            ('real','896 × 1152','zanime','896 × 1152'),
            ('real','1216 × 832','cyber','768 × 512'),
            ('dream','512 × 768','zanime','1536 × 1024')):
        app.restore(dict(model=MODELS[source],size=size))
        menu,index=app.model_menu.choices[MODELS[destination]]
        menu.invoke(index)
        win.update()
        assert app.format.get()==expected,(source,destination,app.format.get())
    from prompt_snippets import CATALOG
    snippet_state = app.state()
    snippet_language = app.language
    for code, key, family, polarity in (('de', 'cyber', 'SD 1.5', 'Negativ'),
                                         ('en', 'flux', 'Allgemein', 'Positiv'),
                                         ('de', 'real', 'Pony', 'Positiv'),
                                         ('en', 'real', 'Anima', 'Positiv')):
        app.change_language(code)
        app.restore(dict(model=MODELS[key], prompt='a lake', negative='rain'))
        app.prompt_tab.set(polarity)
        app.switch_prompt()
        field = app.negative if polarity == 'Negativ' else app.prompt
        other = app.prompt if field is app.negative else app.negative
        other_text = other.get('1.0','end-1c')
        old = field.get('1.0','end-1c')
        field.mark_set('insert','end-1c')
        def submenu(menu, label):
            return win.nametowidget(menu.entrycget(label, 'menu'))
        snippets = submenu(app.prompts_menu, tr('Textbausteine'))
        assert [snippets.entrycget(i, 'label') for i in range(snippets.index('end') + 1)] == [tr(group) for group in CATALOG]
        for group, fields in CATALOG.items():
            menu = submenu(snippets, tr(group))
            assert menu.type(0) != 'separator'
            labels = [menu.entrycget(i, 'label') for i in range(menu.index('end') + 1)
                      if menu.type(i) != 'separator']
            expected = []
            assert str(menu.cget('disabledforeground')) == str(app.model_menu.cget('disabledforeground'))
            for section, entries in fields.items():
                heading = tr(section)
                if section == 'Bildmedium':
                    assert menu.type(heading) == 'cascade'
                    assert menu.entrycget(heading, 'state') == 'normal'
                    media = submenu(menu, heading)
                    assert [media.entrycget(i, 'label') for i in range(media.index('end') + 1)] == [item.text for item in entries]
                    expected.append(heading)
                    continue
                assert menu.entrycget(heading, 'state') == 'disabled'
                assert menu.entrycget(heading, 'bitmap') or menu.entrycget(heading, 'image')
                expected.append(heading)
                expected.extend(tr(item.label) if item.label else item.text for item in entries)
            assert labels == expected
        items = CATALOG[family][polarity]
        index = -1 if polarity == 'Negativ' else 0
        item = items[index]
        submenu(snippets, tr(family)).invoke(tr(item.label) if item.label else item.text)
        win.update()
        assert items[index].text in field.get('1.0','end-1c') and other.get('1.0','end-1c') == other_text
        field.edit_undo()
        assert field.get('1.0','end-1c') == old
        from fooocus_styles import StyleDialog
        previous_scaling = float(win.tk.call('tk', 'scaling'))
        if key == 'real':
            win.tk.call('tk', 'scaling', 2.0)  # 144 DPI / 150% on Windows
        app.prompts_menu.invoke(tr('Fooocus-Stile …'))
        dialog, = (w for w in win.winfo_children() if isinstance(w, StyleDialog))
        assert window_icon(dialog) == window_icon(win)
        assert dialog.cancel_button.cget('text') == tr('Abbrechen')
        assert dialog.apply_button.cget('text') == tr('Stil übernehmen')
        assert dialog.names.size() == 277
        win.update()
        names_font = font.Font(root=win, font=dialog.names.cget('font'))
        widest = max(range(dialog.names.size()),
                     key=lambda i: names_font.measure(dialog.names.get(i)))
        initial = dialog.winfo_width(), dialog.winfo_height()
        for size in (initial, dialog.minsize()):
            dialog.geometry(f'{size[0]}x{size[1]}')
            win.update()
            dialog.names.see(widest)
            win.update_idletasks()
            x, _, width, _ = dialog.names.bbox(widest)
            assert x + width < dialog.names.winfo_width(), (dialog.names.get(widest), size)
            assert dialog.names.xview() == (0.0, 1.0)
            for column_heading in dialog.names.master.grid_slaves(column=2):
                if isinstance(column_heading, tk.Label):
                    assert column_heading.winfo_width() >= column_heading.winfo_reqwidth()
            assert dialog.cancel_button.winfo_rooty() == dialog.apply_button.winfo_rooty()
            assert dialog.cancel_button.winfo_rootx() + dialog.cancel_button.winfo_width() <= dialog.apply_button.winfo_rootx()
            for action_button in (dialog.cancel_button, dialog.apply_button):
                assert action_button.winfo_width() >= action_button.winfo_reqwidth()
            assert dialog.apply_button.winfo_rootx() + dialog.apply_button.winfo_width() <= dialog.winfo_rootx() + size[0]
        if key == 'cyber':
            dialog.names.selection_clear(0, 'end')
            dialog.names.selection_set(widest)
            dialog.show_selected()
            dialog.geometry(f'{initial[0]}x{initial[1]}')
            win.update()
            snapshot(dialog, folder/'Dreamhild-Fooocus-Stile.png')
        dialog.query.set('no-such-style')
        assert dialog.apply_button.instate(['disabled'])
        dialog.query.set('Fooocus Enhance')
        assert dialog.previews[1].get('1.0', 'end-1c')
        assert dialog.apply_button.instate(['disabled']) == (key in DISTILLED)
        dialog.query.set('SAI analog film')
        assert dialog.names.size() == 1
        positive, negative = [field.get('1.0', 'end-1c') for field in dialog.previews]
        assert '{prompt}' in positive and negative
        dialog.apply_button.invoke()
        if key == 'real':
            win.tk.call('tk', 'scaling', previous_scaling)
        assert app.state()['prompt'] == positive.replace('{prompt}', 'a lake')
        assert app.state()['negative'] == ('rain' if key in DISTILLED else 'rain, ' + negative)
    for code in ('de', 'en'):
        app.change_language(code)
        for key in MODELS:
            app.restore(dict(model=MODELS[key], prompt='a forest at dusk', negative='rain'))
            app.prompt_tab.set('Positiv' if key in DISTILLED else 'Negativ')
            app.switch_prompt()
            app.prompt.mark_set('insert', '1.8')
            negative = app.negative.get('1.0', 'end-1c')
            media = submenu(submenu(submenu(app.prompts_menu, tr('Textbausteine')), tr('Allgemein')), tr('Bildmedium'))
            entry = CATALOG['Allgemein']['Bildmedium'][list(MODELS).index(key) % 12]
            media.invoke(entry.text)
            win.update()
            assert app.prompt_tab.get() == 'Positiv', (code, key)
            assert app.prompt.get('1.0','end-1c') == entry.text + ' a forest at dusk', (code, key)
            assert app.negative.get('1.0','end-1c') == negative, (code, key)
            app.prompt.edit_undo()
            assert app.prompt.get('1.0','end-1c') == 'a forest at dusk', (code, key)
    app.change_language(snippet_language)
    app.restore(snippet_state)
    from prompting import EXAMPLES
    before_examples=app.state()
    for lang in ('en','de'):
        app.change_language(lang)
        from theme import DISABLED, GOLD, TEXT
        for menu in (app.prompts_menu,app.examples_menu,app.profile_menu,app.delete_prompt_menu):
            assert str(menu.cget('disabledforeground'))==DISABLED
            assert str(menu.cget('activeforeground'))==TEXT
        for menu in (app.model_menu,app.up_menu,app.final_menu):
            assert str(menu.cget('disabledforeground'))==GOLD
        assert app.prompts_menu.type(tr('Beispiele'))=='cascade'
        for key,label in MODELS.items():
            previous=app.state()
            menu,index=app.model_menu.choices[label]
            menu.invoke(index)
            assert all(app.state()[k]==previous[k] for k in ('prompt','negative'))
            assert app.prompts_menu.entrycget(app.reset_prompt_index,'label')==tr('Prompt zurücksetzen' if key in DISTILLED else 'Beide Prompts zurücksetzen')
            app.seed.set('4711')
            app.count.set('3')
            app.method.set(PROCEDURES[1])
            app.up.set(UPSCALERS['remacri'])
            app.height.set('1080 px Höhe')
            win.update()
            assert app.examples_menu.index('end')==(len(EXAMPLES[key])-1 if EXAMPLES[key] else None)
            assert app.prompts_menu.entrycget(tr('Beispiele'),'state')==('normal' if EXAMPLES[key] else 'disabled')
            for i,item in enumerate(EXAMPLES[key]):
                assert app.examples_menu.entrycget(i,'label')==item['title'][lang]
                app.put_text(app.prompt,'previous subject')
                if key not in DISTILLED:
                    app.put_text(app.negative,'previous exclusion')
                    app.prompt_tabs['Negativ'].invoke()
                # Distilled checkpoints may retain source negatives as provenance only.
                # They must not overwrite the inactive editor when applying an example.
                negative = app.state()['negative']
                if key not in DISTILLED:
                    negative = item.get('negative', negative)
                expected=dict(app.state(),prompt=item['prompt'],negative=negative)
                app.examples_menu.invoke(i)
                win.update()
                assert app.state()==expected and app.prompt_tab.get()=='Positiv',(lang,key,i)
                assert json.loads((ROOT/'settings.json').read_text(encoding='utf-8'))['last']==expected
    app.restore(before_examples)
    win.update()
    for missing in ('model','up','final_up'):
        unavailable=dict(before_examples,prompt='wrong model')
        unavailable[missing]='Unknown'
        with patch.dict(app.presets,{'Unavailable':unavailable}):
            app.fill_profile_menu()
            app.profile_menu.invoke('Unavailable')
            win.update()
            assert app.state()==before_examples and app.profile.get()!=preset_key('Unavailable',custom=True)
            assert app.status.get() == tr('Preset nicht geladen. Modell, Verfahren oder Upscaler nicht verfügbar.')
    app.fill_profile_menu()
    for key,label in MODELS.items():
        app.model.set(label)
        app.change_model()
        win.update()
        app.profile_menu.invoke(0)
        win.update()
        default_size='{} × {}'.format(*sizes_for(key)[0])
        assert app.format.get()==default_size and app.profile.get()=='Modellvorgabe',key
        assert tuple(app.method_menu.choices)==tuple(m for _,group in method_groups(key) for m in group)
        assert len(app.formatbox['values'])==len(sizes_for(key))
        for method in app.method_menu.choices:
            assert app.method_hint(method), (key, method)
        for choice in app.size_menu.choices:
            assert 'px' in app.height_hint(choice), (key, choice)
        if key in SD15:
            assert app.method.get()==PROCEDURES[0] and app.method.get() in app.method_menu.choices
            assert app.up.get()==UPSCALERS['ultra']
            assert SIGNATURE in app.method_menu.choices
            app.restore(dict(model=label,method=SIGNATURE,size='768 × 512'))
            assert app.method.get() == SIGNATURE
            first = dict(dream='NMKD 8×',photon='RealESRGAN 4×',rev='Remacri 4×',cyber='NickelbackFS 4×')[key]
            assert method_groups(key)[0][1][-1] == SIGNATURE
            menu,index = app.method_menu.choices[SIGNATURE]
            assert menu.entrycget(index,'label') == 'Hires Fix · Signature'
            assert first in app.method_hint(SIGNATURE) and label.split(' · ')[0] in app.method_hint(SIGNATURE)
            assert 'Kacheldurchgang mit Siax' in app.method_hint(SIGNATURE)
            assert app.summary.get() == tr('Ausgabe  {} × {} px',3240,2160)
            assert 'UltraSharp' in app.method_hint(SIGNATURE)
            from dreamhild_workflows import LCM_BASE, LCM_LATENT, LCM_PIXEL
            for method in (SD15_LATENT,SD15_PIXEL,LCM_LATENT,LCM_PIXEL):
                app.method.set(method)
                app.refresh()
                win.update()
                assert app.scaling.winfo_ismapped() and app.up.get()==UPSCALERS['ultra']
                assert bool(app.upbox.winfo_ismapped()) == (method in (SD15_PIXEL,LCM_PIXEL))
                assert app.final_box.winfo_ismapped()
            app.method.set(LCM_BASE);win.update()
            assert not app.scaling.winfo_ismapped() and app.output_height()==0
            app.method.set(SIGNATURE);app.height.set('1080 px Höhe');app.up.set('VOSR 2.0');win.update()
            assert app.output_height()==1080 and app.scaling.winfo_ismapped()
            assert app.final_box.winfo_ismapped()
            assert app.size_button.winfo_ismapped()
            app.height.set('2160 px Höhe')
            assert not app.upbox.winfo_ismapped() and tuple(app.method_menu.choices)==tuple(m for _,group in method_groups(key) for m in group)
            assert app.model_defaults()['size']==default_size
            for size,ratio,width in [('768 × 432','16:9',3840),('432 × 768','9:16',1215)]:
                app.restore(dict(model=label,size=size,method=SIGNATURE))
                win.update()
                assert app.formatbox.get()==f'{size} ({ratio})' and f'{width} × 2160' in app.summary.get()
                assert app.final_box.instate(['disabled'])==(ratio=='9:16')
                if ratio=='9:16':
                    assert app.final_box.cget('text')=='Lanczos' and 'Lanczos' in app.method_hint(SIGNATURE)
                if key=='dream' and ratio=='16:9':
                    win.geometry('980x670+0+0')
                    win.update()
                    app.scaling.master.master.yview_moveto(1)
                    win.update()
                    snapshot(win,folder/'Dreamhild-Signature-Hires.png')
        assert app.prompt_tabs['Negativ'].winfo_ismapped()==(key not in DISTILLED)
        if key in SD15 or key=='jug':
            app.profile_menu.invoke(0)
            win.update()
            assert app.state()==app.model_defaults()
            app.method.set(SD15_PIXEL if key in SD15 else PROCEDURES[1])
            app.height.set('1080 px Höhe')
            win.update()
            menu,index=app.up_menu.choices[UPSCALERS['remacri']]
            menu.invoke(index)
            win.update()
            selected = app.up if key in SD15 else app.final_up
            assert selected.get() == UPSCALERS['remacri'], (key, app.method.get(), selected.get())
            assert app.profile.get() == 'Eigene Einstellungen'
            app.method.set(SIGNATURE if key in SD15 else PROCEDURES[0])
            app.persist()
            win.update()
            assert bool(app.scaling.winfo_ismapped())==(key in SD15)
            app.profile_menu.invoke(0)
            win.update()
            assert app.state()==app.model_defaults() and app.profile.get()=='Modellvorgabe'
            assert app.up.get()==UPSCALERS['ultra'] and app.height.get()=='2160 px Höhe'
            saved = json.loads((ROOT/'settings.json').read_text(encoding='utf-8'))
            assert saved['last']==app.model_defaults()
            assert 'presets' not in saved and 'prompt_presets' not in saved and saved['output']==str(app.output)
        from prompting import POSITIVE, NEGATIVE
        state = app.state()
        app.put_text(app.prompt,'sea cliffs')
        if key not in DISTILLED:
            app.put_text(app.negative,'watermark')
            app.prompt_tabs['Negativ'].invoke()
        active=app.prompt_tab.get()
        app.update_prompt_menu()
        reset='Prompt zurücksetzen' if key in DISTILLED else 'Beide Prompts zurücksetzen'
        assert app.prompts_menu.entrycget(reset,'state')=='normal'
        app.prompts_menu.invoke(reset)
        win.update()
        assert app.state()==dict(state,prompt=POSITIVE[key],negative=NEGATIVE[key]),key
        assert app.prompt_tab.get()==active
        app.update_prompt_menu()
        assert app.prompts_menu.entrycget(reset,'state')=='disabled'
        app.seed.set('4711')
        app.count.set('3')
        app.put_text(app.prompt,'temporary subject')
        if key not in DISTILLED:app.put_text(app.negative,'temporary exclusion')
        app.method.set(PROCEDURES[1])
        app.up.set(UPSCALERS['vosr'])
        app.height.set('1080 px Höhe')
        win.update()
        assert app.defaults_button.instate(['!disabled'])
        app.defaults_button.invoke()
        win.update()
        assert app.state()==app.model_defaults() and app.defaults_button.instate(['disabled']),key
        assert app.prompt_tab.get()==active and app.profile.get()=='Modellvorgabe'
        assert json.loads((ROOT/'settings.json').read_text(encoding='utf-8'))['last']==app.state()
        app.restore(state)
        win.update()
        assert app.prompts_button.cget('text')=='Prompt'
        assert app.prompts_menu.entrycget(0,'label')=='Prompt verbessern'
        assert app.prompts_menu.entrycget(1,'label')=='Prompt übersetzen'
        assert app.state()==state
    app.change_language('en')
    win.update()
    assert app.prompts_button.cget('text')=='Prompt'
    assert app.prompts_menu.entrycget(app.reset_prompt_index,'label')==('Reset prompt' if app.prompt_model in DISTILLED else 'Reset both prompts')
    assert app.prompts_menu.entrycget(0,'label')=='Improve prompt'
    assert app.prompts_menu.entrycget(1,'label')=='Translate prompt'
    app.change_language('de')
    win.update()
    app.seed.set('321')
    app.put_text(app.prompt,'')
    app.put_text(app.negative,'')
    with patch('app.messagebox.showinfo') as notice:
        app.save_profile(True)
        notice.assert_called_once()
    app.put_text(app.prompt,'a red kite above the sea')
    with patch('app.messagebox.askstring',return_value='Test'):
        app.save_profile()
        app.save_profile(True)
    win.update()
    assert app.profile.get()==preset_key('Test',custom=True)
    app.seed.set('99')
    app.put_text(app.prompt,'temporary')
    app.prompts_menu.invoke('Test')
    win.update()
    assert app.seed.get()=='99' and app.state()['prompt']==app.presets['Test']['prompt']
    app.profile_menu.invoke('Test')
    win.update()
    assert app.seed.get()=='321' and app.profile.get()==preset_key('Test',custom=True)
    with patch('app.messagebox.askyesno',return_value=True):
        app.delete_prompt_menu.invoke(0)
        app.delete_menu.invoke(0)
    assert 'Test' not in app.presets and 'Test' not in app.prompt_presets
    dialog=app.import_values(dict(seed=0,positive='a red scarf',negative='blur',size=(768,512),
                                  checkpoint='revAnimated_V2_Rebirth_fp16_VAE.safetensors'),Path('ComfyUI.png'))
    win.update()
    snapshot(dialog,folder/'Dreamhild-PNG.png')
    next(w for w in descendants(dialog) if w.winfo_class()=='TButton' and w.cget('text')=='Übernehmen').invoke()
    win.update()
    assert app.seed.get()=='0' and app.model.get()==MODELS['rev'] and app.state()['prompt']=='a red scarf'
    app.model.set(MODELS['pony'])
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
    assert app.state()['prompt']==saved['prompt']
    app.put_text(app.negative,'custom exclusions')
    app.put_text(app.prompt,POSITIVE['illsemi']+', new subject')
    app.model.set(MODELS['pony']);app.change_model()
    assert app.state()['prompt']==POSITIVE['illsemi']+', new subject'
    assert app.state()['negative']=='custom exclusions'
    app.model.set(MODELS['real']);app.change_model()
    assert app.state()['negative']=='custom exclusions'
    app.restore(saved)
    app.model.set(MODELS['illsemi']);app.change_model()
    win.update()
    assert not app.glasses.get()
    before = app.state()
    app.glasses_check.toggle()
    win.update()
    assert app.state()==dict(before,glasses=True)
    enabled = app.state()
    for lang in ('en','de'):
        app.change_language(lang)
        for width,height in ((min_w,555),(1280,860)):
            win.geometry(f'{width}x{height}+0+0')
            win.update()
            box,button = app.glasses_check,app.embeddings.button
            assert box.winfo_ismapped() and box.winfo_width()>=box.winfo_reqwidth()
            assert box.cget('text')==('3D-Brille' if lang=='de' else '3D glasses')
            for dimension in ('checkbox_width', 'checkbox_height'):
                assert box.cget(dimension) == app.look_controls.check.cget(dimension)
            assert box.winfo_rootx()>=button.winfo_rootx()+button.winfo_width()
            assert abs(box.winfo_rooty()+box.winfo_height()/2-button.winfo_rooty()-button.winfo_height()/2)<4
            assert button.winfo_width()>=button.winfo_reqwidth()
            if height==555:
                snapshot(win,folder/f'Dreamhild-3D-{lang}.png')
                box.toggle()
                win.update()
                assert not app.glasses.get()
                snapshot(win,folder/f'Dreamhild-3D-off-{lang}.png')
                box.toggle()
                win.update()
                assert app.glasses.get()
    app.defaults_button.invoke()
    win.update()
    assert not app.glasses.get()
    app.restore(enabled)
    win.update()
    assert app.glasses.get()
    app.model.set(MODELS['dream']);app.change_model()
    win.update()
    assert not app.glasses.get() and not app.glasses_row.winfo_ismapped()
    app.prompt_defaults()
    win.update()
    assert app.state()['prompt']=='' and app.state()['negative']==NEGATIVE['dream']
    app.put_text(app.prompt,'sea cliffs')
    app.prompt_tabs['Positiv'].invoke()
    app.embeddings.open()
    win.update()
    picker=app.embeddings
    assert picker.popup and picker.variables['BadDream'].get()
    assert not picker.variables['UnrealisticDream'].get()
    assert set(picker.item_hints)==set(picker.variables)
    for name,hint in picker.item_hints.items():
        assert hint.describe(name)
    picker.item_hints['UnrealisticDream'].schedule('UnrealisticDream')
    assert '1 von 2' in picker.button.cget('text')
    picker.variables['UnrealisticDream'].set(True)
    picker.change('UnrealisticDream')
    win.update()
    assert app.state()['negative']=='embedding:BadDream, (embedding:UnrealisticDream:1.2)'
    assert '2 von 2' in picker.button.cget('text')
    assert picker.item_hints['UnrealisticDream'].timer is None
    picker.variables['BadDream'].set(False)
    picker.change('BadDream')
    win.update()
    assert picker.popup and app.state()['negative']=='(embedding:UnrealisticDream:1.2)'
    assert app.prompt_tab.get()=='Positiv' and app.prompt.winfo_ismapped()
    assert app.state()['prompt']=='sea cliffs' and '1 von 2' in picker.button.cget('text')
    picker.close()
    app.prompt_tabs['Negativ'].invoke()
    picker.open()
    for checked in (True,False):
        picker.variables['BadDream'].set(checked)
        picker.change('BadDream')
        win.update()
        assert picker.popup and app.prompt_tab.get()=='Negativ' and app.negative.winfo_ismapped()
        assert ('embedding:BadDream' in app.state()['negative'])==checked
    picker.close()
    app.prompt_tabs['Positiv'].invoke()
    with patch('app.messagebox.askstring',return_value='Both'):
        app.save_profile(True)
    assert app.prompt_presets['Both']==dict(prompt='sea cliffs',negative='(embedding:UnrealisticDream:1.2)')
    app.model.set(MODELS['flux']);app.change_model()
    assert app.embeddings.button.instate(['disabled'])
    with patch('app.messagebox.askstring',return_value='One'):
        app.save_profile(True)
    assert app.prompt_presets['One']==dict(prompt='sea cliffs')
    app.model.set(MODELS['dream']);app.change_model()
    app.put_text(app.negative,'handwritten')
    app.prompts_menu.invoke('One')
    assert app.state()['negative']=='handwritten'
    app.prompts_menu.invoke('Both')
    assert app.state()['negative']==app.prompt_presets['Both']['negative']
    app.restore(saved)
    app.open_assistant()
    assistant=app.assistant
    assistant.entry.insert('end','Pending text')
    pending=assistant.entry.get('1.0','end-1c')
    with patch.object(assistant,'start_worker',return_value=True) as worker:
        app.improve_prompt()
        messages,target=worker.call_args.args
        assert target is None and len(messages)==1
        context=json.loads(messages[0]['content'])
        assert context['improve'] and not context['drafts'] and context['positive']==saved['prompt']
        assert assistant.entry.get('1.0','end-1c')==pending and app.state()==saved
    assistant.close()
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
        assert not recipe.get('glasses') and recipe['variation_count']==3
        rendered.append((graph['3']['inputs']['text'],graph['4']['inputs']['text'],recipe['positive'],recipe['negative']))
        return fixture_path,0.1
    with ExitStack() as stack:
        for obj,attr,fn in [(app,'prepare',prepare),(app.engine,'start',lambda *args, ultimate=False:None),
                            (app.engine,'render',render),(app,'persist',lambda:None),(app,'play_ready_sound',lambda:None)]:
            stack.enter_context(patch.object(obj,attr,fn))
        stack.enter_context(patch('download_view.confirm',return_value=True))
        app.seed.set('18446744073709551615');app.count.set('3')
        app.submit(False)
        assert app.busy and entered.wait(2)
        assert all(w.instate(['disabled']) for w in (app.modelbox,app.methodbox,app.formatbox,
                   app.size_button,app.upbox,app.profilebox,app.language_button,app.apply))
        assert all(w.instate(['!disabled']) for w in (seed_entry,app.countbox,app.clear_seed))
        assert app.glasses_check.cget('state')=='normal' and not app.glasses.get()
        app.clear_seed.invoke()
        assert not app.seed.get()
        seed_entry.insert(0,'73')
        app.countbox.delete(0,'end')
        app.countbox.insert(0,'1')
        app.glasses_check.toggle()
        assert app.glasses.get() and app.variant_count==1 and app.seed.get()=='73'
        assert app.soft_stop.cget('text')==tr('Nach Variante stoppen')
        assert app.preload_button.instate(['!disabled']) and app.soft_stop.instate(['!disabled'])
        assert app.prompts_button.instate(['!disabled'])
        app.examples_menu.invoke(0)
        assert app.state()['prompt'] != saved['prompt']
        app.prompt_defaults()
        assert app.defaults_button.instate(['disabled'])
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
        assert app.start.cget('text')=='Start' and app.start.instate(['!disabled'])
        assert app.state()['glasses'] and app.state()['variants']==1 and app.state()['seed']=='73'
        assert app.soft_stop.cget('text')==tr('Nach Bild stoppen')
        assert rendered==[(saved['prompt'],'',saved['prompt'],'')]*3
        assert [base[1]['seed'] for base,_ in app.results]==[2**64-1,0,1]
        assert app.last_seed==1 and not app.busy
        assert app.state()['prompt']=='next positive' and app.state()['negative']=='next negative'
    app.restore(saved)
    assert app.state()==saved
    app.restore({'model':MODELS['illsemi'], 'method':PROCEDURES[0], 'size':'1216 × 832'})
    # Show the same base with two selectable processing results.
    recipe = dict(width=1216,height=832,seed=12,model='illsemi')
    fixture = Image.new('RGB',(1216,832),'steelblue')
    app.accept_base((Path('base.png'),recipe,2.1),fixture)
    win.update()
    def check_navigation(previous, following):
        assert app.prev_button.instate(['!disabled' if previous else 'disabled'])
        assert app.next_button.instate(['!disabled' if following else 'disabled'])
    check_navigation(False,False)
    def preview_geometry():
        return app.canvas.winfo_width(),app.canvas.winfo_height(),app.canvas.view
    # Measure all 50 localized LUT labels at the actual Windows minimum.
    from looks import catalog
    from language import lut_label
    look = app.look_controls
    initial_key, initial_language = look.key.get(), app.language
    with patch.object(app.canvas, 'preview_look'):
        for code in ('de', 'en'):
            app.change_language(code)
            win.update()
            win.geometry('760x480+0+0')
            win.update()
            assert win.winfo_width() == win.minsize()[0]
            assert look.choose.winfo_width() >= look.picker.winfo_reqwidth()
            assert look.choose.winfo_rooty() <= look.slider.winfo_rooty() < look.choose.winfo_rooty() + look.choose.winfo_height()
            bounds = (look.choose.winfo_width(), look.save_button.grid_info()['row'])
            look.check.toggle()
            for key, entry in catalog().items():
                menu, index = look.menu.choices[key]
                assert menu.entrycget(index, 'label') == lut_label(entry)
                menu.invoke(index)
                win.update_idletasks()
                check_menu_text(look.choose, lut_label(entry))
                assert (look.choose.winfo_width(), look.save_button.grid_info()['row']) == bounds
            picker_font = font.Font(root=win, font=style.lookup(look.choose.cget('style'), 'font'))
            look.select(max(catalog(), key=lambda key:picker_font.measure(lut_label(catalog()[key]))))
            win.update()
            snapshot(win,folder/f'Dreamhild-LUT-min-{code}.png')
            look.check.toggle()
        look.select(initial_key)
        app.change_language(initial_language)
        win.update()
    for width,height,_name in sizes:
        win.geometry(f'{min(max_w,width)}x{min(max_h,height)}+0+0')
        win.update()
        size=(win.winfo_width(),win.winfo_height())
        assert panel_geometry()==empty_geometry[size],(size,empty_geometry[size],panel_geometry())
        original=preview_geometry()
        look=app.look_controls
        assert look.frame.winfo_ismapped() and look.available
        for widget in (look.check,look.keep_check,look.choose,look.slider,look.save_button):
            x=widget.winfo_rootx()-win.winfo_rootx()
            y=widget.winfo_rooty()-win.winfo_rooty()
            assert 0<=x<x+widget.winfo_width()<=width and 0<=y<y+widget.winfo_height()<=height,(widget,x,y,width,height)
        look.check.toggle()
        look.set_strength(65)
        win.update()
        assert app.canvas.look.strength==65 and app.canvas.coords('handle')
        assert preview_geometry()==original
        look.key_press(SimpleNamespace(widget=app.canvas,keysym='c',state=0))
        look.key_press(SimpleNamespace(widget=app.canvas,keysym='Up',state=0))
        look.finish_release('c')
        assert look.armed().strength==70
        assert look.key_press(SimpleNamespace(widget=app.prompt,keysym='c',state=0)) is None
        snapshot(win,folder/f'Dreamhild-LUT-{width}x{height}.png')
        look.check.toggle()
        win.update()
        assert app.canvas.look is None and not app.canvas.coords('handle')
        for control in (app.prev_button,app.next_button,app.history,app.info_button,app.zoom_button,app.fit_button):
            assert control.winfo_ismapped() and control.winfo_width()>=control.winfo_reqwidth()
            assert control.winfo_rootx()+control.winfo_width()<=app.navigation.winfo_rootx()+app.navigation.winfo_width()
        for method in methods_for('illsemi'):
            app.method.set(method)
            win.update()
            assert preview_geometry()==original,(width,height,method,preview_geometry(),original)
            assert app.apply.winfo_ismapped() and app.apply.winfo_height()==app.apply.winfo_reqheight()
            assert panel_geometry()==empty_geometry[size]
        app.method.set(PROCEDURES[0])
        win.update()
        assert preview_geometry()==original
    app.method.set(PROCEDURES[2])
    win.update()
    assert app.scaling.winfo_ismapped() and app.apply.winfo_ismapped() and app.output_height()==2160
    def result_text(method,size,up=None,final=None):
        data=dict(recipe,method=method,width=1216,height=832,upscaler=up,final_upscaler=final)
        return app.result_label(app.base,(None,data,1.0),size)
    assert 'Lanczos' not in result_text(TURBO,(1824,1248))
    assert 'Lanczos' in result_text(LATENT,(1578,1080),final='lanczos')
    assert 'VOSR 2.0 → 4× UltraSharp' in result_text(SD15_PIXEL,(3157,2160),'vosr','ultra')
    first,second=ROOT/'first.png',ROOT/'second.png'
    first_image=Image.new('RGB',fixture.size,'red')
    first_image.save(first)
    app.accept_variant((first,dict(recipe,method=PROCEDURES[2],upscaler='ultra'),3.1),first_image)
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
    view=preview_geometry()
    other=Image.new('RGB',fixture.size,'orange')
    other.save(second)
    app.accept_variant((second,dict(recipe,method=LATENT,final_upscaler='ultra'),4.1),other)
    win.update()
    assert preview_geometry()==view
    check_navigation(True,False)
    app.next_button.invoke()
    assert app.history.current()==2
    for control,index,expected in ((app.prev_button,1,first_image),(app.next_button,2,other)):
        control.invoke()
        win.update()
        assert app.history.current()==index and app.canvas.left is fixture
        assert app.canvas.right.getpixel((0,0))==expected.getpixel((0,0))
        assert preview_geometry()==view and app.canvas.divider==0.6
        check_navigation(True,index==1)
    release = threading.Event()
    app.run(lambda _: release.wait(8))
    check_navigation(True,False)
    assert app.history.instate(['readonly'])
    app.prev_button.invoke()
    check_navigation(True,True)
    assert not app.follow_latest and app.look_controls.available
    app.look_controls.check.toggle()
    assert app.look_controls.save_button.instate(['disabled'])
    app.look_controls.check.toggle()
    app.events.put(('preview',(Image.new('RGB',(152,104)),fixture.size)))
    win.update()
    assert app.history.current()==1 and app.canvas.left is fixture
    app.browse(SimpleNamespace(widget=app.canvas),1)
    assert app.follow_latest and not app.look_controls.available
    release.set()
    finish_job()
    check_navigation(True,False)
    for step,expected in ((-1,first_image),(1,other)):
        app.browse(SimpleNamespace(widget=app.canvas),step)
        win.update()
        assert app.canvas.left is fixture
        assert app.canvas.right.getpixel((0,0))==expected.getpixel((0,0))
        assert preview_geometry()==view and app.canvas.divider==0.6
    app.fit_view();win.update()
    assert app.canvas.zoom==1 and not app.canvas.actual
    hx,hy = app.canvas.coords('handle')
    app.canvas.event_generate('<Motion>',x=int(hx),y=int(hy))
    assert str(app.canvas.cget('cursor'))=='sb_h_double_arrow'
    app.history.current(0)
    app.select_variant()
    win.update()
    assert not str(app.canvas.cget('cursor'))
    check_navigation(False,True)
    app.prev_button.invoke()
    assert app.history.current()==0 and app.variant is None and app.canvas.left is fixture
    app.method.set(PROCEDURES[0])
    win.update()
    assert app.apply.winfo_ismapped() and app.apply.instate(['disabled']) and app.output_height()==0
    # While parked on an older image, a new base and its variant stay paired.
    release = threading.Event()
    app.run(lambda _: release.wait(8))
    app.history.current(1)
    app.select_variant()
    new_base = (second,dict(recipe,variation=2,variation_count=2,seed=13),0.2)
    new_variant = (first,dict(new_base[1],method=LATENT,final_upscaler='ultra'),0.3)
    app.accept_base(new_base,other)
    app.accept_variant(new_variant,first_image)
    assert app.results[-1]==(new_base,new_variant)
    assert app.history.current()==1 and app.base_image is fixture
    release.set()
    finish_job()
    assert app.history.current()==1 and app.base_image is fixture
    app.history.current(4)
    app.select_variant()
    assert app.base==new_base and app.variant==new_variant
    assert app.canvas.left.getpixel((0,0))==other.getpixel((0,0))
    small=Image.new('RGB',(160,96),'gold')
    for actual in (False,True):
        app.canvas.set_zoom(actual)
        app.canvas.set_images(small)
        win.update()
        assert app.canvas.view[2]==small.size
        app.canvas.set_images(small.resize((20,12)),reference_size=small.size)
        win.update()
        assert app.canvas.view[2]==small.size
        app.canvas.wheel(center)
        win.update()
        assert app.canvas.view[2]==(200,120)
        app.canvas.wheel(SimpleNamespace(x=100,y=100,delta=-120))
        win.update()
        assert app.canvas.view[2]==small.size
    # Pure Upscale uses the displayed Hires result, not a resampled base.
    app.restore(dict(model=MODELS['dream'],method=PROCEDURES[1],size='768 × 512',height='2160 px Höhe'))
    base_recipe=dict(model='dream',width=768,height=512,seed=12,subject='sky',positive='sky',negative='')
    app.accept_base((Path('base.png'),base_recipe,1),Image.new('RGB',(768,512)))
    # SD 1.5: 100% -> generate again. Keep the viewport through the latent frame and the PNG.
    with TemporaryDirectory() as temp, ExitStack() as stack:
        app.restore(dict(model=MODELS['dream'],method=PROCEDURES[0],size='768 × 512',
                         variants=1,prompt='sky',negative=''))
        app.zoom_button.invoke()
        win.update()
        initial=preview_geometry()
        frame=Image.new('RGB',(96,64),'skyblue')
        release=threading.Event()
        dest=Path(temp)/'sd15.png'
        Image.new('RGB',(768,512),'steelblue').save(dest)
        def preview_render(graph, recipe, outdir, status, preview, event):
            preview(frame)
            assert release.wait(12)
            return dest, 0.1
        stack.enter_context(patch('app.runtime_ready',return_value=True))
        stack.enter_context(patch('app.available_path',return_value=True))
        stack.enter_context(patch.object(app,'prepare',return_value={'checkpoint':Path('dream.safetensors')}))
        stack.enter_context(patch.object(app.engine,'start'))
        stack.enter_context(patch.object(app.engine,'render',side_effect=preview_render))
        stack.enter_context(patch.object(app,'play_ready_sound'))
        try:
            app.submit(False)
            pump_until(lambda:app.canvas.left is frame)
            win.update()
            assert app.canvas.actual and preview_geometry()==initial, (initial,preview_geometry())
        finally:
            release.set()
        finish_job()
        win.update()
        assert app.base[0]==dest and app.canvas.actual and preview_geometry()==initial
        assert app.canvas.reference_size is None
        app.fit_view()
        app.method.set(PROCEDURES[1])
    hires=folder/'hires-test.png'
    hires_image=Image.new('RGB',(1536,1024),'green')
    hires_image.save(hires)
    try:
        app.accept_variant((hires,dict(base_recipe,method=SD15_PIXEL,upscaler='ultra'),1),hires_image)
        win.update()
        assert app.scale_variant() and '3240 × 2160' in app.apply.cget('text')
        assert (app.apply.winfo_width(), app.apply.winfo_height()) == variant_button_size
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
            portrait=dict(base_recipe,width=512,height=768)
            app.accept_base((Path('portrait.png'),portrait,1),Image.new('RGB',(512,768)))
            large=Image.new('RGB',(1024,1536),'green')
            large.save(hires)
            app.accept_variant((hires,dict(portrait,method=SD15_LATENT),1),large)
            assert app.apply.cget('text')=='Variante verkleinern · 720 × 1080'
            app.submit(True)
            graph,metadata=render.call_args.args[:2]
            assert metadata['source']==hires.name and metadata['upscaler'] is None
            assert graph['50']['inputs']['upscale_method']=='lanczos' and '20' not in graph
            assert graph['50']['inputs']['height']==1080 and 'ultra' not in app.job_keys
            for choice,expected in [('2×',(2048,3072)),('4×',(4096,6144)),('Lange Seite',(1667,2500))]:
                app.side_pixels.set('2500')
                app.height.set(choice)
                assert not app.apply.instate(['disabled'])
                app.submit(True)
                graph,metadata=render.call_args.args[:2]
                assert metadata['source']==hires.name and metadata['upscaler']=='ultra'
                assert tuple(graph['50']['inputs'][k] for k in ('width','height'))==expected
            app.height.set('1080 px Höhe')
            app.variant_image=Image.new('RGB',(720,1080))
            app.refresh()
            assert app.apply.winfo_ismapped() and app.apply.instate(['!disabled'])
            render.reset_mock()
            app.submit(True)
            assert render.call_args.args[1]['direct'] and '50' not in render.call_args.args[0]
            app.history.current(0)
            app.select_variant()
            assert not app.scale_variant() and 'Variante berechnen' in app.apply.cget('text')
    finally:
        hires.unlink(missing_ok=True)
    check_open_group(app,win)
    win.destroy()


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
            unchanged=app.state()
            with patch('app.filedialog.askopenfilename',return_value=str(final)), \
                    patch.object(app,'import_values',side_effect=AssertionError('Variant imported as settings')):
                app.open_base()
            win.update()
            assert app.single_upscale() and app.base[0]==final
            assert app.history.current()==0 and len(app.results)==1
            assert app.canvas.left is app.base_image and app.variant is None
            assert app.apply.instate(['disabled']) and app.seed_button.instate(['disabled'])
            assert app.start.cget('text')==tr('Skalieren')
            snapshot(win,Path('work/ui')/f'Dreamhild-no-base-{language}.png')


if __name__ == '__main__':
    main()
