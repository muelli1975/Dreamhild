"""Exercise the unpacked application's controls and native language-model server."""
from pathlib import Path
import sys
import tkinter as tk
from threading import Event
from time import monotonic

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root / '_internal'))
from app import App, preset_key
from assistant_backend import prepare_assistant
from builtin_presets import BUILTIN_PRESETS
from language import tr
from storage import DEFAULT_COMPUTE, ROOT, Store, check

assert ROOT == root and Path(sys.executable).is_relative_to(root / 'runtime/python')
win = tk.Tk()
errors = []
sys.unraisablehook = lambda event: errors.append(event.exc_value)
win.report_callback_exception = lambda kind, exc, tb: errors.append(exc)
app = App(win)

def until(done, seconds):
    deadline = monotonic() + seconds
    def poll():
        if errors or done() or monotonic() >= deadline:
            win.quit()
        else:
            win.after(25, poll)
    win.after(0, poll)
    win.mainloop()
    if errors:
        raise errors[0]
    assert done(), app.status.get()

try:
    assert app.active_compute == app.engine.compute == DEFAULT_COMPUTE
    for language in ('de', 'en'):
        app.change_language(language)
        for width, height in ((1280, 860), (win.minsize()[0], 555)):
            win.geometry(f'{width}x{height}')
            win.update()
            assert app.start.winfo_ismapped()
            for name, preset in BUILTIN_PRESETS.items():
                menu, index = app.profile_menu.choices[preset_key(name)]
                menu.invoke(index)
                assert app.state() == preset
    gate = Event()
    def cancellable(store):
        while not gate.wait(.03):
            check(store.event)
    app.run(cancellable)
    app.start.invoke()
    until(lambda: not app.busy, 15)
    assert app.cancel.is_set()
    for model in ('qwen', 'gemma'):
        assert app.set_assistant_model(model)
        prepare_assistant(Store(print, Event()), app.assistant_bundle())
        original = 'eine rote Blume'
        app.set_prompt_pair(original, 'watermark')
        before = app.state()
        app.prompts_menu.invoke(tr('Prompt übersetzen'))
        assert app.assistant.working
        until(lambda: not app.assistant.working, 360)
        assert not app.assistant.winfo_viewable()
        result = app.prompt.get('1.0', 'end-1c')
        assert 'red' in result.lower() and 'flower' in result.lower(), (result, app.status.get())
        assert app.state() == dict(before, prompt=result)
        print(model, 'translated via the portable GUI:', result, flush=True)
finally:
    if 'gate' in globals():
        gate.set()
    app.finish_close()
