"""Generate a standard-size image using the installed application's Start button."""
import json
from pathlib import Path
import sys
import tkinter as tk

from PIL import Image, ImageStat

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root / '_internal'))
from app import App, preset_key
from builtin_presets import BUILTIN_PRESETS, CPU_PRESETS

win = tk.Tk()
app = App(win)
preset = CPU_PRESETS[0] if sys.argv[2] == 'lcm' else 'Standard'
menu, index = app.profile_menu.choices[preset_key(preset)]
menu.invoke(index)
assert app.state() == BUILTIN_PRESETS[preset]
app.seed.set('42')
errors = []
def exception(kind, error, traceback):
    errors.append(error)
    win.quit()
win.report_callback_exception = exception
def progress():
    print(app.status.get(), flush=True)
    if not app.busy:
        win.quit()
    else:
        win.after(15000, progress)
try:
    app.start.invoke()
    assert app.busy
    win.after(100, progress)
    win.mainloop()
    if errors:
        raise errors[0]
    assert app.base is not None, app.status.get()
    path = app.base[0]
    with Image.open(path) as image:
        expected = tuple(map(int, BUILTIN_PRESETS[preset]['size'].split(' × ')))
        assert image.size == expected and ImageStat.Stat(image.convert('L')).stddev[0] > 4
        assert 'nodes' in json.loads(image.text['workflow']) and json.loads(image.text['prompt'])
    print('Preset verified:', app.active_compute, preset, expected, flush=True)
finally:
    app.finish_close()
