"""Scripted interaction for the Windows test package, using the real ComfyUI backend."""
import json
from time import monotonic, sleep
import traceback
from tkinter import ttk, filedialog
from unittest.mock import patch
from PIL import Image, PngImagePlugin

from dreamhild_workflows import MODELS, PROCEDURES, SD15_SIZES
from language import tr
from seeds import png_values
from storage import ROOT, CPU


def check_package(app, labels):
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
        app.restore(dict(model=MODELS['photon'], method=PROCEDURES[0], size=size,
                         prompt=first, negative='letters', seed='1000', variants=20))
        app.refresh()
        meta = PngImagePlugin.PngInfo()
        meta.add_text('parameters', second + '\nNegative prompt: blur\nSteps: 20, Sampler: Euler, Seed: 2000')
        fixture = folder / 'second-icon.png'
        Image.new('RGB',(16,16),'blue').save(fixture,pnginfo=meta)
        app.start.invoke()
        wait(lambda: len(list(output.glob('*.png'))) >= 1, 1200)
        assert app.busy and app.series.total == 20
        # Only the OS file picker's return value is supplied by the test.
        with patch.object(filedialog,'askopenfilename',return_value=str(fixture)):
            app.png_settings_button.invoke()
        dialog = win.grab_current()
        next(b for b in buttons(dialog) if b.cget('text') == tr('Übernehmen')).invoke()
        assert app.state()['prompt'] == second and app.seed.get() == '2000'
        assert app.series.completed < 20 and app.append_button.instate(['!disabled'])
        app.append_button.invoke()
        assert len(app.waiting) == 1 and app.waiting[0].total == 20
        when_appended = app.series.completed
        app.put_text(app.prompt,'unused third draft')
        app.seed.set('9000')
        app.soft_stop.invoke()
        wait(lambda: app.queue_paused, 300)
        paused_at = sorted(output.glob('*.png'))
        assert 0 < len(paused_at) < 20 and len(app.waiting) == 1
        wait_until = monotonic() + 1
        wait(lambda: monotonic() >= wait_until, 4)
        assert paused_at == sorted(output.glob('*.png'))
        app.soft_stop.invoke()
        wait(lambda: not app.busy, 7200)
        paths = sorted(output.glob('*.png'))
        assert len(paths) == 40, (len(paths), app.status.get())
        rows = []
        for path in paths:
            with Image.open(path) as im:
                values = png_values(im.info)
                assert im.size == (192,128) and im.convert('L').getextrema()[0] < im.convert('L').getextrema()[1]
                rows.append((values['seed'], values['positive'], values['negative']))
        assert rows == ([(n,first,'letters') for n in range(1000,1020)] +
                                [(n,second,'blur') for n in range(2000,2020)])
        assert app.state()['prompt'] == 'unused third draft'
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
