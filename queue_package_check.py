"""Scripted interaction for the Windows test package, using the real ComfyUI backend."""
import json
from time import monotonic, sleep
import traceback
from tkinter import ttk, filedialog
from unittest.mock import patch
from PIL import Image, ImageGrab, PngImagePlugin

from dreamhild_workflows import MODELS, PROCEDURES, SD15_SIZES
from language import tr
from seeds import png_values
from storage import ROOT, CPU


def check_table_pixels(queue):
    tree = queue.list
    tree.update_idletasks()
    left, top = tree.winfo_rootx(), tree.winfo_rooty()
    width, height = tree.winfo_width(), tree.winfo_height()
    pixels = ImageGrab.grab((left, top, left+width, top+height)).convert('RGB')
    for x in (0,width-1):
        for y in (0,height-1):
            assert max(pixels.getpixel((x,y))) < 110, (x,y,pixels.getpixel((x,y)))
    assert pixels.getpixel((width//2,height-10)) == (32,32,32)
    for item in tree.get_children():
        x,y,w,h = tree.bbox(item,'state')
        colors = set(pixels.crop((x,y,x+w,y+h)).getdata())
        if item in tree.selection():
            assert (198,169,94) in colors and min(max(c) for c in colors) < 70
        else:
            assert (32,32,32) in colors and max(min(c) for c in colors) > 160


def check_package(app, labels, count=20):
    win = app.win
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
        assert not queue.list.get_children() and app.queue_summary.get() == 'Warteschlange leer'
        # Keep the action area below the floating window visible on a compact desktop.
        queue.window.geometry(f'+{max(10,win.winfo_rootx()+win.winfo_width()-queue.window.winfo_width()-8)}+{win.winfo_rooty()+35}')
        win.update()
        check_table_pixels(queue)
        app.restore(dict(model=MODELS['photon'], method=PROCEDURES[0], size=size,
                         prompt=first, negative='letters', seed='1000', variants=count))
        app.refresh()
        meta = PngImagePlugin.PngInfo()
        meta.add_text('parameters', second + '\nNegative prompt: blur\nSteps: 20, Sampler: Euler, Seed: 2000')
        fixture = folder / 'second-icon.png'
        Image.new('RGB',(16,16),'blue').save(fixture,pnginfo=meta)
        app.start.invoke()
        wait(lambda: len(list(output.glob('*.png'))) >= 1, 1200)
        assert app.busy and app.series.total == count and app.queue_summary.get() == '1 läuft · 0 warten'
        # Only the OS file picker's return value is supplied by the test.
        queue.window.destroy()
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
        app.append_button.invoke()
        assert len(app.waiting) == 1 and app.waiting[0].total == count
        when_appended = app.series.completed
        assert app.queue_summary.get() == '1 läuft · 1 wartet'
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
        paused_at = sorted(output.glob('*.png'))
        assert 0 < len(paused_at) <= count
        assert len(app.waiting) == int(len(paused_at) < count)
        assert app.queue_summary.get().startswith('1 pausiert')
        wait_until = monotonic() + 1
        wait(lambda: monotonic() >= wait_until, 4)
        assert paused_at == sorted(output.glob('*.png'))
        app.soft_stop.invoke()
        wait(lambda: not app.busy, 7200)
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
        assert app.queue_summary.get() == 'Warteschlange leer' and not queue.list.get_children()
        report = dict(backend='ComfyUI / Photon V1 / CPU',size=[192,128],steps=20,
                      first_series_completed_at_append=when_appended,paused_after=len(paused_at),
                      outputs=sorted(rows))
        (folder/'result.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    except Exception:
        (folder/'error.txt').write_text(traceback.format_exc(),encoding='utf-8')
    finally:
        app.cancel.set()
        app.engine.stop()
        win.destroy()
