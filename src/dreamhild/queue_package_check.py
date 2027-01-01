"""Scripted interaction for the Windows test package, using the real ComfyUI backend."""
import json
import sys
from time import monotonic, sleep
import traceback
from tkinter import ttk, filedialog
from unittest.mock import patch
from PIL import Image, ImageGrab, PngImagePlugin

from dreamhild_workflows import PROCEDURES, SD15_SIZES
from language import tr
from seeds import png_values
from storage import ROOT, CPU


def check_start_surface(button, state):
    # The tiled element paints both the face and the outline. The old clam
    # border maps did not describe the pixels of the visible button.
    style = ttk.Style(button)
    name = str(button.cget("style"))
    assert style.layout(name)[0][0] == "Standard04.start", (name, style.layout(name))
    fill, line, ink = {
        "normal": ("#181818","#9c7c38","#c6a95e"),
        "focus": ("#181818","#c6a95e","#c6a95e"),
        "hot": ("#c6a95e","#c6a95e","#111111"),
        "disabled": ("#181818","#333333","#727272"),
    }[state]
    assert style.lookup(name,"foreground",button.state()) == ink
    button.update_idletasks()
    left, top = button.winfo_rootx(), button.winfo_rooty()
    width, height = button.winfo_width(),button.winfo_height()
    rgb = lambda color: tuple(bytes.fromhex(color[1:]))
    for _ in range(25):
        sleep(.025)
        frame = ImageGrab.grab((left,top,left+width,top+height)).convert("RGB")
        edge = [frame.getpixel((x,0)) for x in range(width)]
        if (edge.count(rgb(line)) >= width//3 and
                frame.getpixel((4,height//2)) == rgb(fill) and
                (state != "focus" or rgb(fill) in edge)):
            return fill,ink,line
    raise AssertionError((name, state, button.state(), set(edge), frame.getpixel((4,height//2))))


def check_table_pixels(queue):
    tree = queue.list
    # Tk layout can finish before DWM has composited the newly mapped/moved
    # dialog. Read the actual desktop and require two painted frames.
    import ctypes
    queue.window.lift()
    deadline = monotonic()+3
    consecutive = 0
    while consecutive < 2:
        tree.update()
        ctypes.windll.dwmapi.DwmFlush()
        left, top = tree.winfo_rootx(), tree.winfo_rooty()
        width, height = tree.winfo_width(), tree.winfo_height()
        pixels = ImageGrab.grab((left, top, left+width, top+height)).convert('RGB')
        field = pixels.getpixel((width//2,height-10))
        consecutive = consecutive + 1 if field == (32,32,32) else 0
        if monotonic() >= deadline:
            pixels.save(ROOT/'work/queue-check/queue-paint-failure.png')
            raise AssertionError(('Unpainted or wrong table background', field, left, top, width, height))
        sleep(.025)
    # Only the selected row changes colour when the table takes focus.
    if tree.focus_get() == tree:
        assert all(pixels.getpixel((x, height//2)) == (51,51,51) for x in (0,width-1))
    for x in (0,width-1):
        for y in (0,height-1):
            assert max(pixels.getpixel((x,y))) < 110, (x,y,pixels.getpixel((x,y)))
    assert pixels.getpixel((width//2,height-10)) == (32,32,32)
    for index, item in enumerate(tree.get_children()):
        x,y,w,h = tree.bbox(item,'state')
        colors = set(pixels.crop((x,y,x+w,y+h)).getdata())
        if item in tree.selection():
            assert (198,169,94) in colors and min(max(c) for c in colors) < 70
        else:
            shade = 40 if index % 2 else 24
            assert (shade,)*3 in colors and max(min(c) for c in colors) > 160, (index, shade)


def check_package(app, labels, count=20, *, backend="ComfyUI / Photon V1 / CPU"):
    win = app.win
    application = sys.modules[type(app).__module__]
    folder = ROOT / 'work/queue-check'
    # CI creates this empty directory in its disposable extracted package.
    if not folder.is_dir() or any(folder.iterdir()):
        raise RuntimeError('Queue check requires an empty work/queue-check directory')
    output = folder / 'output'
    output.mkdir()
    errors = []
    win.report_callback_exception = lambda typ, value, tb: errors.append(value)

    def wait(condition, seconds):
        deadline = monotonic() + seconds
        while not condition():
            assert not errors, errors
            assert monotonic() < deadline, app.status.get()
            win.update()
            sleep(.02)

    def buttons(parent):
        for widget in parent.winfo_children():
            if isinstance(widget, ttk.Button):
                yield widget
            yield from buttons(widget)

    try:
        assert app.active_compute == CPU
        # The catalogue's real Photon sampler runs all 20 diffusion steps.
        # Add a small canvas only in this test process to bound CPU runner time.
        SD15_SIZES.append((192,128))
        size = '192 × 128'
        labels[size] = size
        first, second = 'a red camera icon', 'a blue mountain icon'
        app.output = output
        app.destination.set(str(output))
        win.geometry('+5+30')
        app.queue_button.invoke()
        queue = app.queue_window
        win.update()
        assert not queue.list.get_children()
        # Keep the action area below the floating window visible on a compact desktop.
        queue.window.geometry(f'+{max(10,win.winfo_rootx()+win.winfo_width()-queue.window.winfo_width()-8)}+{win.winfo_rooty()+35}')
        win.update()
        check_table_pixels(queue)
        app.restore(dict(model='photon', method=PROCEDURES[0], size=size,
                         prompt=first, negative='letters', seed='1000', variants=count))
        app.refresh()
        meta = PngImagePlugin.PngInfo()
        meta.add_text('parameters', second + '\nNegative prompt: blur\nSteps: 20, Sampler: Euler, Seed: 2000')
        fixture = folder / 'second-icon.png'
        Image.new('RGB',(16,16),'blue').save(fixture,pnginfo=meta)
        actual_render = app.engine.render
        attempts = []
        def render_with_one_error(graph, recipe, *args):
            if recipe['seed'] == 2000 + count - 1:
                attempts.append((recipe['seed'], recipe['positive']))
                if len(attempts) == 1:
                    raise RuntimeError('Test: error before sampling')
            return actual_render(graph, recipe, *args)
        app.engine.render = render_with_one_error
        app.start.invoke()
        assert app.busy and app.series.total == count and app.series.completed == 0
        # Only the OS file picker's return value is supplied by the test.
        queue.close.invoke()
        with patch.object(filedialog,'askopenfilename',return_value=str(fixture)):
            app.png_settings_button.invoke()
        dialog = win.grab_current()
        next(b for b in buttons(dialog) if b.cget('text') == tr('Übernehmen')).invoke()
        assert app.state()['prompt'] == second and app.seed.get() == '2000'
        assert app.series.completed < count and app.append_button.instate(['!disabled'])
        app.queue_button.invoke()
        queue = app.queue_window
        win.update()
        assert len(queue.list.get_children()) == 1
        assert app.start.cget('text') == tr('Abbrechen')
        before = app.append_button.winfo_width()
        app.append_button.invoke()
        win.update_idletasks()
        assert app.append_button.cget('text') == tr('✓ Angehängt')
        assert app.append_button.instate(['!disabled']) and app.append_button.winfo_width() == before
        button = app.append_button
        button.event_generate('<Leave>')
        win.update_idletasks()
        assert button.instate(['selected', '!active'])
        check_start_surface(button, 'hot')
        assert len(app.waiting) == 1 and app.waiting[0].total == count
        assert app.start.cget('text') == tr('Alles abbrechen')
        when_appended = app.series.completed
        assert when_appended == 0 and f'Gesamt 0/{2*count} fertig' in app.footer_status.get()
        active, queued = queue.list.get_children()
        assert queue.list.set(active,'state') == 'Läuft' and queue.list.set(active,'prompt') == first
        assert queue.list.set(queued,'state') == 'Wartet' and queue.list.set(queued,'prompt') == second
        assert queue.list.set(queued,'count') == f'0/{count}'
        queue.window.geometry(f'+{max(10,win.winfo_rootx()+win.winfo_width()-queue.window.winfo_width()-8)}+{win.winfo_rooty()+35}')
        queue.window.lift()
        queue.list.selection_set(queued)
        for widget in (queue.remove,queue.list):
            widget.focus_force()
            win.update()
            sleep(.15)
            check_table_pixels(queue)
        left, top = win.winfo_rootx(), win.winfo_rooty()
        ImageGrab.grab((left,top,left+win.winfo_width(),top+win.winfo_height())).save(folder/'Dreamhild-1.2-Warteschlange.png')
        app.put_text(app.prompt,'unused third draft')
        app.seed.set('9000')
        app.soft_stop.invoke()
        wait(lambda: app.queue_paused, 300)
        wait(lambda: app.append_button.cget('text') == tr('Auftrag anhängen'), 4)
        assert button.instate(['!selected'])
        paused_at = sorted(output.glob('*.png'))
        assert 0 < len(paused_at) <= count
        assert len(app.waiting) == int(len(paused_at) < count)
        assert app.footer_status.get().startswith('Pausiert')
        elapsed = app.elapsed.get()
        wait_until = monotonic() + 1
        wait(lambda: monotonic() >= wait_until, 4)
        assert paused_at == sorted(output.glob('*.png')) and elapsed == app.elapsed.get()
        with patch.object(application.messagebox, 'showerror') as message:
            app.soft_stop.invoke()
            wait(lambda: app.queue_paused and app.series.failed, 7200)
            message.assert_called_once()
            assert app.start.cget('text') == tr('Abbrechen')
            assert len(list(output.glob('*.png'))) == 2*count-1
            assert 'Fehler' in app.footer_status.get() and queue.list.set(queued,'state') == 'Fehler'
            app.soft_stop.invoke()
            wait(lambda: not app.busy, 7200)
        assert attempts == [(2000+count-1, second)] * 2
        paths = sorted(output.glob('*.png'))
        assert len(paths) == 2*count, (len(paths), app.status.get())
        rows = []
        for path in paths:
            with Image.open(path) as im:
                values = png_values(im.info)
                assert im.size == (192,128) and im.convert('L').getextrema()[0] < im.convert('L').getextrema()[1]
                rows.append((values['seed'], values['positive'], values['negative']))
        assert rows == ([(n,first,'letters') for n in range(1000,1000+count)] +
                                [(n,second,'blur') for n in range(2000,2000+count)])
        assert app.state()['prompt'] == 'unused third draft'
        assert app.footer_status.get() == f'Fertig · {2*count} Bilder · 2 Aufträge' and not queue.list.get_children()
        # Exercise pending transfer consent and active cancellation without downloading
        # another model. The real queue worker waits at the preparation boundary.
        from storage import check
        def wait_for_cancel(store, keys):
            assert store.event.wait(20)
            check(store.event)
        with (patch.object(app, 'prepare', wait_for_cancel),
              patch.object(application, 'available_path', return_value=None),
              patch.object(application, 'inspect_files', return_value={'models/checkpoints/test': 1000}),
              patch.object(application.download_view, 'confirm', return_value=True) as consent):
            app.start.invoke()
            app.append_button.invoke()
            assert consent.call_count == 1 and len(app.waiting) == 1
            with patch.object(application, 'inspect_files', return_value={'models/checkpoints/test': 1000, 'models/extra': 500}):
                app.append_button.invoke()
            assert consent.call_count == 2 and len(app.waiting) == 2
            assert len(consent.call_args.args[1]) == 1
            assert app.append_button.cget('text') == tr('✓ Angehängt')
            with (patch.object(application, 'inspect_files', return_value={'new/model': 750}),
                  patch.object(application.download_view, 'confirm', return_value=False)):
                app.append_button.invoke()
            assert len(app.waiting) == 2 and app.append_button.cget('text') == tr('Auftrag anhängen')
            assert app.append_button.instate(['!selected'])
            app.remove_jobs(list(app.waiting))
            assert app.start.cget('text') == tr('Abbrechen')
            app.append_button.invoke()
            assert len(app.waiting) == 1 and app.start.cget('text') == tr('Alles abbrechen')
            app.append_button.invoke()
            assert len(app.waiting) == 2
            app.start.invoke()
            assert not app.waiting and queue.list.set(str(id(app.series)), 'state') == 'Abbruch läuft …'
            wait(lambda: not app.busy, 20)
        assert not queue.list.get_children() and len(list(output.glob('*.png'))) == 2*count
        report = dict(backend=backend,size=[192,128],steps=20,
                      first_series_completed_at_append=when_appended,paused_after=len(paused_at),
                      outputs=sorted(rows))
        (folder/'result.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    except Exception:
        (folder/'error.txt').write_text(traceback.format_exc(),encoding='utf-8')
    finally:
        app.cancel.set()
        app.engine.stop()
        win.destroy()


def check_queue_display(app):
    """Native paint and pointer test in a disposable copy of the exact built EXE."""
    import ctypes
    from ctypes import wintypes
    import sys
    from collections import Counter
    from download_view import DownloadDialog, confirm
    from generation_queue import Series
    from model_hints import pointer_work_area

    win = app.win
    folder = ROOT/'work/queue-display'
    if not folder.is_dir() or any(folder.iterdir()):
        raise RuntimeError('Expected empty work/queue-display directory')
    user = ctypes.windll.user32

    def settle(delay=.2):
        end = monotonic()+delay
        while monotonic()<end:
            win.update()
            sleep(.015)

    def capture_caption(window,name):
        window.lift()
        window.focus_force()
        settle(.45)
        frame = wintypes.HWND(int(str(window.tk.call('wm','frame',window)),0))
        rect = wintypes.RECT()
        assert user.GetWindowRect(frame,ctypes.byref(rect))
        y = (rect.top+window.winfo_rooty())//2
        x = window.winfo_rootx()+window.winfo_width()//2
        image = ImageGrab.grab((x-10,y,x+10,y+1)).convert('RGB')
        color = Counter(image.getdata()).most_common(1)[0][0]
        ImageGrab.grab((rect.left,rect.top,rect.right,window.winfo_rooty()+2)).save(folder/name)
        return color

    def check_tab_navigation(field):
        field.focus_force()
        settle()
        before = field.get('1.0', 'end-1c')
        field.tag_add('sel', '1.0', 'end-1c')
        for sequence, target in (('<Tab>', field.tk_focusNext()),
                                 ('<Shift-Tab>', field.tk_focusPrev())):
            field.focus_force()
            settle(.05)
            field.event_generate(sequence)
            settle(.1)
            assert target is not field and win.focus_get() is target, (sequence, win.focus_get(), target)
            assert field.get('1.0', 'end-1c') == before
        field.tag_remove('sel', '1.0', 'end')

    def check_dialog_button(dialog, button, name):
        from dialog_buttons import DialogButton
        assert isinstance(button, DialogButton)
        dialog.lift()
        dialog.focus_force()
        settle()
        x, y = button.winfo_rootx(), button.winfo_rooty()
        w, h = button.winfo_width(), button.winfo_height()
        def border(state, rgb):
            settle(.3)
            ctypes.windll.dwmapi.DwmFlush()
            shot = ImageGrab.grab((x, y, x+w, y+h)).convert('RGB')
            shot.save(folder/f'{name}-{state}.png')
            # Standard buttons have a continuous 2 px hover and a tiled
            # 3-on/2-off, 1 px keyboard stroke. Exclude the two corners.
            xs = range(2, w-2)
            assert w > 20 and h > 10
            if state == 'Hover':
                assert all(shot.getpixel((i,j)) == rgb for i in xs for j in (0,1)), (name, state)
                assert all(shot.getpixel((i,2)) == (40,40,40) for i in xs), (name, state)
            else:
                assert dialog.focus_get() is button, (name, dialog.focus_get())
                expected = [rgb if i%5<3 else (24,24,24) for i in xs]
                actual = [shot.getpixel((i,0)) for i in xs]
                assert actual == expected, (name, state, actual[:15])
                assert all(shot.getpixel((i,1)) == (24,24,24) for i in xs), (name, state)
        user.SetCursorPos(x+w//2, y+h//2)
        border('Hover', (156, 124, 56))
        user.SetCursorPos(dialog.winfo_rootx()+4, dialog.winfo_rooty()+4)
        button.focus_force()
        border('Fokus', (198, 169, 94))

    def check_prompt_mark(assistant):
        # Record both native Windows menus while Tk's post() is in its modal loop.
        from threading import Thread
        prompt = folder/'Test.txt'
        prompt.write_text('Describe a landscape.', encoding='utf-8')
        menu = assistant.system_menu
        assistant.choose_system_prompt(prompt, False)
        assistant.build_system_menu()
        for index in (0, 1):
            menu.invoke(index)
            assistant.build_system_menu()
            assert app.use_system_prompt == assistant.system_choice.get() == bool(index)
            assert all(str(menu.entrycget(i, 'selectcolor')).lower() == '#c6a95e' for i in (0, 1))
            def capture():
                try:
                    sleep(.65)
                    ImageGrab.grab().save(folder/f'Systemprompt-{index}.png')
                finally:
                    user.keybd_event(0x1b,0,0,0)
                    user.keybd_event(0x1b,0,2,0)
            user.SetCursorPos(4,4)
            assistant.lift()
            assistant.focus_force()
            settle()
            worker = Thread(target=capture, daemon=True)
            worker.start()
            menu.post(120, 110)
            worker.join()
            menu.unpost()
            settle()
            assert (folder/f'Systemprompt-{index}.png').is_file()
        assistant.choose_system_prompt(None, False)


    try:
        win.geometry('+5+30')
        app.change_language('de')
        settle()
        user.SetCursorPos(4,4)
        settle(.05)
        for button in (app.start, app.append_button):
            disabled = button.instate(['disabled'])
            try:
                button.state(['disabled'])
                check_start_surface(button, 'disabled')
                button.state(['!disabled','!active','!focus'])
                check_start_surface(button, 'normal')
                button.state(['focus','!user1'])
                check_start_surface(button, 'focus')
                button.event_generate('<Enter>', x=8, y=8)
                assert button.instate(['active'])
                active = check_start_surface(button, 'hot')
                button.event_generate('<Leave>')
                assert button.instate(['!active'])
            finally:
                button.state(['!focus','disabled' if disabled else '!disabled'])
        def find_paths(parent):
            for control in parent.winfo_children():
                if isinstance(control, ttk.Entry) and control.cget('style') == 'Path.TEntry':
                    yield control
                yield from find_paths(control)
        path, = list(find_paths(win))
        assert path.instate(['readonly']) and not path.tk.getboolean(path.cget('takefocus'))
        previous, following = path.tk_focusPrev(), path.tk_focusNext()
        assert previous.tk_focusNext() is following and following.tk_focusPrev() is previous
        for start, key, target in ((previous, '<Tab>', following), (following, '<Shift-Tab>', previous)):
            start.focus_force()
            settle(.05)
            start.event_generate(key)
            settle(.1)
            assert win.focus_get() is target, (key, win.focus_get(), target)
        assert path.get()
        path.event_generate('<Button-1>', x=5, y=7)
        path.event_generate('<ButtonRelease-1>', x=5, y=7)
        path.selection_range(0, 'end')
        path.event_generate('<<Copy>>')
        settle(.05)
        assert win.clipboard_get() == path.get()
        path.selection_clear()
        win.focus_set()
        print('Read-only output path: Tab, Shift-Tab and copy passed', flush=True)
        # Catch a visible placeholder from construction onward, even before the
        # title or the icon has been assigned to the newly created toplevel.
        import tkinter as tk
        frames = {}
        def observe(event):
            d = event.widget
            if isinstance(d, tk.Toplevel) and d.winfo_ismapped():
                frames.setdefault(d, []).append((d.winfo_width(), d.winfo_height()))
        for event in ('<Map>', '<Configure>'):
            win.bind_all(event, observe, add='+')
        def verify_first_frame(d):
            settle()
            final = d.winfo_width(), d.winfo_height()
            assert final[0] > 200 and frames.get(d) and set(frames[d]) == {final}, (final, frames.get(d))
        initial_state = win.state()
        for state in ('normal', 'zoomed'):
            win.state(state)
            settle()
            d = app.import_values({'positive':'A red camera', 'seed':123}, folder/'camera.png')
            verify_first_frame(d)
            assert win.grab_current() is d
            if state == 'normal':
                def children(parent):
                    for child in parent.winfo_children():
                        yield child
                        yield from children(child)
                cancel = next(b for b in children(d) if isinstance(b, ttk.Button) and b.cget('text') == 'Abbrechen')
                check_dialog_button(d, cancel, 'PNG')
            d.destroy()
            with patch('preload_models.Thread'):
                app.preloader.begin(('photon',))
            d = app.preloader.window
            verify_first_frame(d)
            if state == 'normal':
                check_dialog_button(d, app.preloader.stop, 'Modelldownloads')
            app.preloader.dismiss()
            app.preloader.open()
            verify_first_frame(d)
            app.preloader.active = False
            app.preloader.dismiss()
        win.state(initial_state)
        settle()
        styles = app.open_styles()
        settle()
        assert styles.cancel_button.cget('text') == 'Abbrechen'
        assert styles.apply_button.cget('text') == 'Stil übernehmen'
        assert styles.cancel_button.winfo_rootx()+styles.cancel_button.winfo_width() <= styles.apply_button.winfo_rootx()
        check_dialog_button(styles, styles.cancel_button, 'Fooocus')
        styles.cancel_button.invoke()
        colors = {}
        def reference(dialog, _):
            colors['download'] = capture_caption(dialog,'Download-Titelleiste.png')
            cancel = dialog.initial_focus
            action = cancel.tk_focusNext()
            assert cancel.cget('text') == 'Abbrechen'
            assert action.cget('text') == 'Herunterladen und starten'
            assert action.tk_focusPrev() is cancel
            assert action.tk_focusNext().winfo_class() == 'Canvas'
            dialog.cancel()
        with patch.object(DownloadDialog,'wait_window',reference):
            confirm(win,[('Photon V1',2000)],'de')
        prompt = ('A small red camera on the summit of a mountain, with distant blue hills. '
                  'Soft evening light falls on the lens.\n\nKeep the icon clearly readable at small sizes.')
        # More than 100 narrow glyphs also fit in a sufficiently wide cell.
        narrow = 'i' * 105
        model = 'Z-Image Turbo · FP8'
        app.series = Series(model,'Red camera',2,(),(),None,1)
        app.waiting.extend([Series(model,prompt,2,(),(),None), Series(model,narrow,2,(),(),None)])
        app.update_queue()

        queue_times = {}
        def open_and_check_first_paint(label):
            mapping = []
            original = tk.Toplevel.deiconify
            def record(window, *args, **kwargs):
                if window.title() == tr('Warteschlange'):
                    mapping.append(float(window.attributes('-alpha')))
                return original(window, *args, **kwargs)
            started = monotonic()
            with patch.object(tk.Toplevel, 'deiconify', record):
                app.queue_button.invoke()
            elapsed = (monotonic() - started) * 1000
            dialog = app.queue_window.window
            table = app.queue_window.list
            assert mapping == [0.0], (label, 'mapped before layout', mapping)
            assert dialog.winfo_viewable() and float(dialog.attributes('-alpha')) == 1
            assert table.winfo_viewable() and table.winfo_width() > 200
            # Before any settle() or further GUI event: sample the first composed
            # table and the following frames, excluding the native caption.
            x,y = table.winfo_rootx(), table.winfo_rooty()
            box = (x+2, y+2, x+table.winfo_width()-2, y+table.winfo_height()-2)
            for index in range(3):
                ctypes.windll.dwmapi.DwmFlush()
                frame = ImageGrab.grab(box).convert('RGB')
                bright = sum(frame.convert('L').histogram()[225:])
                if not index:
                    frame.save(folder/('Queue-'+label+'-first.png'))
                assert bright < frame.width*frame.height//8, (label, index, bright)
            queue_times[label] = round(elapsed, 1)
            print('QUEUE FIRST PAINT', label, mapping, box, 'open ms', round(elapsed, 1), flush=True)

        open_and_check_first_paint('open')
        queue = app.queue_window
        tree = queue.list
        win.update()
        # First placement is centred on the owner, subject to its monitor work area.
        cx = win.winfo_rootx() + win.winfo_width()//2
        cy = win.winfo_rooty() + win.winfo_height()//2
        l,t,r,b = pointer_work_area(win,cx,cy)
        def verify_centered(dialog):
            w,h = dialog.winfo_width(),dialog.winfo_height()
            target_x = max(l,min(cx-w//2,r-w-16))
            target_y = max(t,min(cy-h//2,b-h-48))
            x,y = dialog.winfo_rootx(),dialog.winfo_rooty()
            assert abs(x-target_x)<24 and abs(y-target_y)<56, (
                dialog.title(), (x,y), (target_x,target_y), (w,h), (cx,cy))
            return w,h
        w,h = verify_centered(queue.window)
        queue.window.geometry('700x310+25+65')
        settle()
        remembered = queue.window.geometry()
        queue.close.invoke()
        open_and_check_first_paint('reopen')
        queue.close.invoke()
        started = monotonic()
        app.queue_button.invoke()
        assert queue.window.winfo_viewable()
        for event in ('<Enter>', '<ButtonPress-1>', '<ButtonRelease-1>'):
            queue.close.event_generate(event, x=9, y=7)
        win.update()
        assert not queue.window.winfo_viewable(), 'First click on Close lost'
        queue_times['reopen_and_close'] = round((monotonic()-started)*1000, 1)
        app.queue_button.invoke()
        settle()
        assert queue.window.geometry() == remembered, (remembered, queue.window.geometry())
        queue.window.geometry(f'{w}x{h}')
        settle()
        queue.window.geometry(f'+{max(10,win.winfo_rootx()+win.winfo_width()-queue.window.winfo_width()-8)}+{win.winfo_rooty()+35}')
        # Measure the occupied content area relative to each visible client window.
        def content_margins(body):
            x, y, width, height = body.grid_bbox()
            return (x, y, body.winfo_width() - x - width, body.winfo_height() - y - height)

        app.open_assistant()
        settle()
        verify_centered(app.assistant)
        reference_margins = content_margins(app.assistant.chat.master.master)
        queue_margins = content_margins(tree.master.master)
        assert reference_margins == queue_margins == (10, 10, 10, 10), (reference_margins, queue_margins)
        check_tab_navigation(app.assistant.entry)
        check_prompt_mark(app.assistant)
        app.assistant.geometry('720x530+45+85')
        settle()
        previous = app.assistant.geometry()
        app.assistant.close()
        app.open_assistant()
        settle()
        assert app.assistant.geometry() == previous, (previous, app.assistant.geometry())
        app.assistant.close()
        check_tab_navigation(app.prompt)
        colors['queue'] = capture_caption(queue.window,'Warteschlange-Titelleiste.png')
        assert colors['queue'] == colors['download'] and max(colors['queue']) <= 64, colors
        if sys.getwindowsversion().build >= 22000:
            assert colors['queue'] == (32,32,32), colors

        first, second, third = tree.get_children()
        tree.selection_set(second)
        tree.focus(second)
        queue.window.lift()
        settle()
        frame = wintypes.HWND(int(str(win.tk.call('wm','frame',queue.window)),0))
        rect = wintypes.RECT()
        assert user.GetWindowRect(frame,ctypes.byref(rect))
        extra = [Series(model, text, 2, (), (), None) for text in
                 ('Blue hour by the river', 'Light in a forest clearing', 'An empty railway station')]
        app.waiting[1].prompt = 'Morning mist above a lake'
        app.waiting.extend(extra)
        app.update_queue()
        settle()
        check_table_pixels(queue)
        ImageGrab.grab((rect.left,rect.top,rect.right,rect.bottom)).save(folder/'Dreamhild-Queue.png')
        app.remove_jobs([extra[0]])
        tree.selection_remove(second)
        settle()
        check_table_pixels(queue)
        app.waiting[1].prompt = narrow
        app.remove_jobs(extra[1:])
        tree.selection_set(second)
        settle()
        # The queue headings stay passive and share a single separator.
        x0, y0 = tree.winfo_rootx(), tree.winfo_rooty()
        columns = tree['columns']
        assert all(not tree.heading(col, 'command') for col in columns)
        x, y, width, _ = tree.bbox(first, columns[0])
        user.SetCursorPos(x0 + x + width//2, y0 + y//2)
        settle()
        ctypes.windll.dwmapi.DwmFlush()
        head = ImageGrab.grab((x0, y0, x0 + tree.winfo_width(), y0 + y)).convert('RGB')
        bg, rule = (32, 32, 32), (51, 51, 51)
        assert head.getpixel((x+4, 2)) == bg
        assert head.getpixel((x+4, y-1)) == rule and head.getpixel((x+4, y-2)) == rule
        assert head.getpixel((x+4, y-3)) == bg
        for col in columns:
            x, _, width, _ = tree.bbox(first, col)
            edge = x + width - 1
            assert head.getpixel((edge-2, y//2)) == bg
            assert head.getpixel((edge-1, y//2)) == (bg if col == columns[-1] else rule)
            assert head.getpixel((edge, y//2)) == (bg if col == columns[-1] else rule)
            assert head.getpixel((x, y//2)) == bg
        check_dialog_button(queue.window, queue.remove, 'Queue-remove')
        check_dialog_button(queue.window, queue.close, 'Queue-close')
        tree.focus_force()
        assert tree.set(first,'prompt') == 'Red camera'
        assert tree.set(second,'prompt').endswith('…')
        def hover(item, column, edge=False):
            x,y,w,h = tree.bbox(item,column)
            user.SetCursorPos(tree.winfo_rootx()+x+(w-8 if edge else 12),tree.winfo_rooty()+y+h//2)
            settle(.65)
        hover(first,'prompt')
        assert queue.prompt_hint.popup is None
        hover(second,'prompt',True)
        tip = queue.prompt_hint
        assert tip.popup and tip.popup.winfo_ismapped()
        label, = tip.viewport.winfo_children()
        assert label.cget('text') == prompt
        assert label.winfo_height() > 3*queue.cell_font.metrics('linespace')
        x,y = tip.popup.winfo_rootx(),tip.popup.winfo_rooty()
        l,t,r,b = pointer_work_area(tree,*tree.winfo_pointerxy())
        assert l<=x and t<=y and x+tip.popup.winfo_width()<=r and y+tip.popup.winfo_height()<=b
        left,top = win.winfo_rootx(),win.winfo_rooty()
        ImageGrab.grab((min(left,x),min(top,y),max(left+win.winfo_width(),x+tip.popup.winfo_width()),
                        max(top+win.winfo_height(),y+tip.popup.winfo_height()))).save(folder/'Dreamhild-1.2-Prompt-Tooltip.png')
        hover(second,'model')
        assert tip.popup is None

        # Use the actual Tk heading separator drag, keeping the outer frame unchanged.
        def drag_model_to(width):
            x,y,w,_ = tree.bbox(first,'model')
            edge = x+w-1
            header = y//2
            assert tree.identify_region(edge,header) == 'separator'
            tree.event_generate('<ButtonPress-1>',x=edge,y=header)
            tree.event_generate('<B1-Motion>',x=edge+width-w,y=header)
            tree.event_generate('<ButtonRelease-1>',x=edge+width-w,y=header)
            settle()
        drag_model_to(62)
        assert tree.set(first,'model').endswith('…')
        # More space is available to the stretchable last column after the drag.
        queue.window.geometry(f'{min(r-l-16,900)}x{queue.window.winfo_height()}+8+55')
        settle()
        assert tree.set(third,'prompt') == narrow
        hover(third,'prompt')
        assert tip.popup is None
        drag_model_to(170)
        assert tree.set(first,'model') == model
        tree.selection_set(second)
        def click(widget, x, y):
            widget.event_generate('<ButtonPress-1>', x=x, y=y)
            widget.event_generate('<ButtonRelease-1>', x=x, y=y)
            win.update()
        click(tree, 8, tree.winfo_height()-5)
        assert not tree.selection() and queue.remove.instate(['disabled'])
        tree.selection_set(second)
        click(app.prompt, 4, 4)
        assert not tree.selection() and queue.remove.instate(['disabled'])
        tree.selection_set(second)
        queue.close.invoke()
        app.queue_button.invoke()
        settle()
        assert not tree.selection()
        tree.selection_set((first,second,third))
        tree.focus(second)
        tree.focus_force()
        settle()
        tree.event_generate('<Delete>')
        settle()
        assert tree.get_children() == (first,) and tree.focus() == first
        app.abort_queue()
        assert tree.set(first,'state').startswith('Abbruch')
        (folder/'result.json').write_text(json.dumps(dict(captions=colors,queue_ms=queue_times,append_hover=active,measured_font=str(queue.cell_font),
            windows_build=sys.getwindowsversion().build,full_prompt=prompt,wide_cell_characters=len(narrow))),encoding='utf-8')
    except Exception:
        (folder/'error.txt').write_text(traceback.format_exc(),encoding='utf-8')
    finally:
        win.destroy()
