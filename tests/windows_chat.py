"""Check the real Qwen stream in the compact Windows assistant window."""
from pathlib import Path
import sys
import tkinter as tk
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import App
from assistant_backend import prepare_assistant
from dreamhild_workflows import MODELS
from storage import Store


def check_stream(root, app, model):
    app.model.set(MODELS[model])
    app.change_model()
    chat = app.assistant
    assert chat.model_key == model
    chat.entry.insert('1.0', 'Schreibe einen ausführlichen Bildprompt für einen Nachtzug, '
                     'der im Morgennebel einen See auf einer hohen Brücke überquert. '
                     'Im Wasser spiegelt sich das erste Licht des Tages.')
    count = len(chat.drafts)
    chat.send()
    assert chat.working
    last = ''
    changes = scrolled = 0
    start = monotonic()
    while chat.working:
        root.after(40, root.quit)
        root.mainloop()
        if chat.live and chat.live != last:
            last = chat.live
            root.update_idletasks()
            changes += 1
            top, bottom = chat.chat.yview()
            scrolled += int(top > 0)
            assert bottom == 1 and chat.chat.dlineinfo('end-1c'), (model, top, bottom)
        assert monotonic() - start < 360, chat.status.get()
    root.update_idletasks()
    assert len(chat.drafts) > count, chat.status.get()
    assert chat.chat.yview()[1] == 1 and chat.chat.dlineinfo('end-1c')
    assert changes > 1, changes
    print(MODELS[model], changes, 'live updates,', scrolled, 'after scrolling.', flush=True)
    print(chat.drafts[-1][1], flush=True)
    return scrolled


def main():
    prepare_assistant(Store(lambda msg: None, Event()), 'assistant')
    with TemporaryDirectory() as temp, patch('app.ROOT', Path(temp)), \
            patch('tkinter.messagebox._show', side_effect=AssertionError('Unexpected dialog')):
        root = tk.Tk()
        app = App(root)
        app.assistant_device = 'CPU'
        with patch('prompt_assistant.ROOT', Path(temp)):
            app.open_assistant()
        app.assistant.geometry('480x420')
        root.update()
        try:
            assert sum(check_stream(root, app, key) for key in ('art', 'night', 'illsemi')) > 0
        finally:
            app.assistant.shutdown()
            app.assistant_runtime.stop()
            root.destroy()


if __name__ == '__main__':
    main()
